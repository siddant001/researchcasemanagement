"""Views for the three-pane case workspace, workflow actions, taxonomy and exports.

Permission notes: every view enforces its rules server-side (decorators or
explicit checks), including HTMX partials — hiding buttons in templates is
never the only barrier.
"""
from __future__ import annotations

import json
from urllib.parse import parse_qsl

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import IntegrityError
from django.db.models import Count, ProtectedError, Q
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from core.access import admin_required, researcher_required
from core.audit import log_action

from .forms import (
    BulkTagForm,
    CaseForm,
    CollectionForm,
    ConstructForm,
    NoteForm,
    SavedSearchForm,
    ThemeForm,
    VariableForm,
)
from .models import (
    Collection,
    Construct,
    ResearchCase,
    SavedSearch,
    Tag,
    Theme,
    VariableDefinition,
)
from .services import (
    _safe_int,
    build_case_queryset,
    build_csv_response,
    build_json_response,
)

PER_PAGE = 25


# ----------------------------------------------------------------------
# Shared helpers
# ----------------------------------------------------------------------
def _paginate(request, queryset, per_page: int = PER_PAGE):
    return Paginator(queryset, per_page).get_page(request.GET.get("page") or 1)


def _collection_tree() -> list[dict]:
    collections = list(Collection.objects.all())
    nodes = {c.pk: {"obj": c, "children": []} for c in collections}
    roots = []
    for c in collections:
        if c.parent_id and c.parent_id in nodes:
            nodes[c.parent_id]["children"].append(nodes[c.pk])
        else:
            roots.append(nodes[c.pk])
    return roots


def _left_pane_context(user) -> dict:
    visible_ids = ResearchCase.visible_to(user).values("pk")
    themes = Theme.objects.annotate(n=Count("cases", filter=Q(cases__in=visible_ids), distinct=True))
    constructs = Construct.objects.annotate(n=Count("cases", filter=Q(cases__in=visible_ids), distinct=True))
    tags = Tag.objects.annotate(n=Count("cases", filter=Q(cases__in=visible_ids), distinct=True))
    searches = SavedSearch.objects.filter(owner=user) if user.is_authenticated else SavedSearch.objects.none()
    return {
        "collection_tree": _collection_tree(),
        "collections_flat": list(Collection.objects.order_by("parent__name", "name")),
        "themes": themes,
        "constructs": constructs,
        "tags": tags,
        "saved_searches": searches,
        "status_choices": ResearchCase.Status.choices,
        "age_choices": ResearchCase.AgeGroup.choices,
        "variable_definitions": VariableDefinition.objects.filter(is_active=True).order_by("name"),
    }


def _get_visible_case(user, pk) -> ResearchCase:
    pk = _safe_int(pk)  # oversized/garbage ids from the URL must 404, not raise DataError
    if pk is None:
        raise Http404("No such case.")
    case = ResearchCase.visible_to(user).filter(pk=pk).select_related("created_by", "validated_by").first()
    if case is None:
        raise Http404("No such case.")
    return case


def _case_detail_context(request, case: ResearchCase) -> dict:
    user = request.user
    return {
        "case": case,
        "notes": case.notes.select_related("author"),
        "note_form": NoteForm(),
        "validation_records": case.validation_records.select_related("validator"),
        "history_entries": case.history.select_related("history_user")[:15],
        "variable_values": case.variable_values.select_related("definition"),
        "can_edit": user.can_edit_case(case),
        "can_validate": user.can_validate,
        "can_delete": user.can_soft_delete,
        "is_owner": case.created_by_id == user.id,
    }


# ----------------------------------------------------------------------
# Three-pane workspace
# ----------------------------------------------------------------------
def _middle_partial(request) -> bool:
    """HTMX requests targeting the middle pane get only the table partial."""
    return (
        request.headers.get("HX-Request") == "true"
        and request.headers.get("HX-Target") == "middle-pane-content"
    )


def _middle_context(request) -> dict:
    qs, applied = build_case_queryset(request.user, request.GET)
    return {
        "page_obj": _paginate(request, qs),
        "current_query": request.GET.urlencode(),
        "applied_filters": applied,
        **_left_pane_context(request.user),
    }


@login_required
def case_list(request):
    """The full workspace shell: left pane, case table and detail pane."""
    if _middle_partial(request):
        return render(request, "cases/_case_table.html", _middle_context(request))
    qs, applied = build_case_queryset(request.user, request.GET)
    context = {
        "page_obj": _paginate(request, qs),
        "selected_case": None,
        "current_query": request.GET.urlencode(),
        "applied_filters": applied,
        **_left_pane_context(request.user),
    }
    case_pk = _safe_int(request.GET.get("case"))
    if case_pk is not None:
        case = ResearchCase.visible_to(request.user).filter(pk=case_pk).first()
        if case:
            context["selected_case"] = case
            context.update(_case_detail_context(request, case))
    return render(request, "cases/case_list.html", context)


@login_required
def case_table(request):
    """HTMX partial: the middle pane (search bar, filters, table, pagination)."""
    if not request.headers.get("HX-Request"):
        return redirect("cases:list")
    qs, applied = build_case_queryset(request.user, request.GET)
    return render(request, "cases/_case_table.html", {
        "page_obj": _paginate(request, qs),
        "current_query": request.GET.urlencode(),
        "applied_filters": applied,
        **_left_pane_context(request.user),
    })


@login_required
def case_detail(request, pk):
    """HTMX partial: the right pane with the selected case's details."""
    case = _get_visible_case(request.user, pk)
    if not request.headers.get("HX-Request"):
        return redirect(f"/?case={case.pk}")
    return render(request, "cases/_case_detail.html", _case_detail_context(request, case))


# ----------------------------------------------------------------------
# Case registration and editing
# ----------------------------------------------------------------------
def _definitions():
    return list(VariableDefinition.objects.filter(is_active=True).order_by("name"))


@login_required
def case_create(request):
    definitions = _definitions()
    if request.method == "POST":
        form = CaseForm(request.POST, definitions=definitions)
        if form.is_valid():
            case = form.create(request.user)
            log_action(request, action="CASE_CREATE", target_type="case", target_id=case.pk,
                       detail=f"Created {case.case_id}")
            messages.success(request, f"Case {case.case_id} registered as Draft.")
            return redirect(f"/?case={case.pk}")
    else:
        form = CaseForm(definitions=definitions)
    return render(request, "cases/case_form.html", {"form": form, "definitions": definitions, "case": None})


@login_required
def case_edit(request, pk):
    case = _get_visible_case(request.user, pk)
    if not request.user.can_edit_case(case):
        raise PermissionDenied("You can only edit your own cases.")
    definitions = _definitions()

    initial: dict = {}
    for value in case.variable_values.all():
        if value.definition.variable_type == VariableDefinition.VariableType.CATEGORY:
            initial[f"var_{value.definition_id}"] = value.value_category
        elif value.definition.variable_type == VariableDefinition.VariableType.NUMBER:
            initial[f"var_{value.definition_id}"] = value.value_number
        elif value.value_boolean is not None:
            initial[f"var_{value.definition_id}"] = "yes" if value.value_boolean else "no"

    if request.method == "POST":
        form = CaseForm(request.POST, definitions=definitions)
        if form.is_valid():
            was_validated = case.status == ResearchCase.Status.VALIDATED
            form.save(case=case, user=request.user)
            log_action(request, action="CASE_EDIT", target_type="case", target_id=case.pk,
                       detail=f"Edited {case.case_id}" + (" — reopened as Submitted" if was_validated else ""))
            messages.success(request, f"Case {case.case_id} saved."
                                      + (" It was reopened as Submitted because it was already validated." if was_validated else ""))
            return redirect(f"/?case={case.pk}")
    else:
        form = CaseForm(
            definitions=definitions,
            initial={
                "title": case.title,
                "summary": case.summary,
                "age_group": case.age_group,
                "record_month": case.record_month,
                "record_year": case.record_year,
                "source_type": case.source_type,
                "setting": case.setting,
                "consent_status": case.consent_status,
                "documentation_notes": case.documentation_notes,
                "themes": case.themes.all(),
                "constructs": case.constructs.all(),
                "collections": case.collections.all(),
                "tags_text": ", ".join(case.tags.values_list("name", flat=True)),
                **initial,
            },
        )
    return render(request, "cases/case_form.html", {"form": form, "definitions": definitions, "case": case})


# ----------------------------------------------------------------------
# Validation workflow
# ----------------------------------------------------------------------
def _hx_or_redirect(request, case, action: str):
    """HTMX workflow actions re-render the detail pane; plain posts redirect."""
    if request.headers.get("HX-Request") == "true":
        return render(request, "cases/_case_detail.html", _case_detail_context(request, case))
    return redirect(f"/?case={case.pk}")


@login_required
@require_POST
def case_submit(request, pk):
    case = _get_visible_case(request.user, pk)
    try:
        case.submit(request.user)
        log_action(request, action="CASE_SUBMIT", target_type="case", target_id=case.pk,
                   detail=f"{case.case_id} submitted by {request.user}")
        messages.success(request, f"Case {case.case_id} submitted for validation.")
    except (ValueError, PermissionError) as exc:
        messages.error(request, str(exc))
    return _hx_or_redirect(request, case, "submit")


@researcher_required
@require_POST
def case_validate(request, pk):
    case = _get_visible_case(request.user, pk)
    try:
        case.validate(request.user)
        log_action(request, action="CASE_VALIDATE", target_type="case", target_id=case.pk,
                   detail=f"{case.case_id} validated by {request.user}")
        messages.success(request, f"Case {case.case_id} validated.")
    except (ValueError, PermissionError) as exc:
        messages.error(request, str(exc))
    return _hx_or_redirect(request, case, "validate")


@researcher_required
@require_POST
def case_return(request, pk):
    case = _get_visible_case(request.user, pk)
    comment = request.POST.get("comment", "")
    try:
        case.return_for_revision(request.user, comment)
        log_action(request, action="CASE_RETURN", target_type="case", target_id=case.pk,
                   detail=f"{case.case_id} returned with comment")
        messages.success(request, f"Case {case.case_id} returned for revision.")
    except (ValueError, PermissionError) as exc:
        messages.error(request, str(exc))
    return _hx_or_redirect(request, case, "return")


@admin_required
@require_POST
def case_delete(request, pk):
    """Soft delete only — records are never physically removed from the prototype."""
    case = _get_visible_case(request.user, pk)
    case.is_deleted = True
    case.deleted_by = request.user
    case.deleted_at = timezone.now()
    case.save(update_fields=["is_deleted", "deleted_by", "deleted_at", "updated_at"])
    log_action(request, action="CASE_DELETE", target_type="case", target_id=case.pk,
               detail=f"{case.case_id} soft-deleted by {request.user}")
    messages.success(request, f"Case {case.case_id} deleted (soft delete; recoverable in the database).")
    if request.headers.get("HX-Request") == "true":
        response = HttpResponse(status=204)
        response["HX-Redirect"] = reverse("cases:list")
        return response
    return redirect("cases:list")


# ----------------------------------------------------------------------
# Notes
# ----------------------------------------------------------------------
@login_required
@require_POST
def note_add(request, pk):
    case = _get_visible_case(request.user, pk)
    form = NoteForm(request.POST)
    if form.is_valid():
        note = form.save(commit=False)
        note.case = case
        note.author = request.user
        note.save()
        log_action(request, action="NOTE_ADD", target_type="note", target_id=note.pk,
                   detail=f"Note on {case.case_id}")
    else:
        messages.error(request, "Note could not be saved (empty text?).")
    context = _case_detail_context(request, case)
    context["note_form"] = NoteForm()
    return render(request, "cases/_notes_section.html", context)


@login_required
@require_POST
def note_delete(request, pk, note_pk):
    case = _get_visible_case(request.user, pk)
    note_pk = _safe_int(note_pk)
    note = case.notes.filter(pk=note_pk).first() if note_pk is not None else None
    if note and (request.user.can_soft_delete or note.author_id == request.user.id):
        note.delete()
        log_action(request, action="NOTE_DELETE", target_type="note", target_id=note_pk,
                   detail=f"Note on {case.case_id} deleted")
    else:
        raise PermissionDenied("Only the note author or an admin can delete a note.")
    return render(request, "cases/_notes_section.html", _case_detail_context(request, case))


# ----------------------------------------------------------------------
# Bulk tagging
# ----------------------------------------------------------------------
@researcher_required
@require_POST
def bulk_tag(request):
    form = BulkTagForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Bulk tagging failed: invalid input.")
        return redirect("cases:list")

    ids = []
    for v in form.cleaned_data["selected"].split(","):
        pk = _safe_int(v)
        if pk is not None and pk > 0:
            ids.append(pk)
    names = [t.strip().lower() for t in form.cleaned_data["tags_text"].split(",") if t.strip()]
    if not ids or not names:
        messages.error(request, "Select at least one case and one tag.")
        return redirect("cases:list")

    cases = ResearchCase.objects.filter(pk__in=ids, is_deleted=False)
    from .models import Tag as TagModel

    tags = [TagModel.objects.get_or_create(name=n)[0] for n in dict.fromkeys(names)]
    count = 0
    for case in cases:
        case.tags.add(*tags)
        count += 1
    log_action(request, action="TAG_BULK", target_type="cases", target_id=",".join(map(str, ids)),
               detail=f"Added tags {names} to {count} case(s)")
    messages.success(request, f"Tagged {count} case(s) with: {', '.join(t.name for t in tags)}.")
    return redirect("cases:list")


# ----------------------------------------------------------------------
# Collections and saved searches
# ----------------------------------------------------------------------
@login_required
@require_POST
def collection_create(request):
    form = CollectionForm(request.POST)
    if form.is_valid():
        collection = form.save(commit=False)
        collection.created_by = request.user
        collection.save()
        log_action(request, action="TAXONOMY_CHANGE", target_type="collection", target_id=collection.pk,
                   detail=f"Collection '{collection}' created")
        messages.success(request, f"Collection '{collection.name}' created.")
    else:
        messages.error(request, "Collection name is required and must be unique in its parent.")
    return redirect(request.POST.get("next") or "cases:list")


@login_required
@require_POST
def saved_search_create(request):
    form = SavedSearchForm(request.POST)
    if form.is_valid():
        # Everything except pagination is stored as the filter set.
        filters = dict(parse_qsl(request.POST.get("filters", "")))
        filters.pop("page", None)
        if not filters:
            messages.error(request, "There is nothing to save — apply some filters first.")
        else:
            search, created = SavedSearch.objects.get_or_create(
                owner=request.user, name=form.cleaned_data["name"], defaults={"filters": filters}
            )
            if not created:
                search.filters = filters
                search.save(update_fields=["filters"])
            log_action(request, action="SAVED_SEARCH", target_type="saved_search", target_id=search.pk,
                       detail=f"Saved search '{search.name}': {json.dumps(filters)[:200]}")
            messages.success(request, f"Saved search '{search.name}' stored.")
    else:
        messages.error(request, "A name is required to save a search.")
    return redirect("cases:list")


@login_required
@require_POST
def saved_search_delete(request, pk):
    pk = _safe_int(pk)
    if pk is not None:
        search = SavedSearch.objects.filter(pk=pk, owner=request.user).first()
        if search:
            search.delete()
    return redirect("cases:list")


# ----------------------------------------------------------------------
# Taxonomy management (researcher/admin)
# ----------------------------------------------------------------------
TAXONOMY_KINDS = {
    "theme": (Theme, ThemeForm, "Theme"),
    "construct": (Construct, ConstructForm, "Construct"),
    "variable": (VariableDefinition, VariableForm, "Variable"),
}


def _taxonomy_context(user):
    return {
        "themes": Theme.objects.all().annotate(n_cases=Count("cases", distinct=True)),
        "constructs": Construct.objects.all().annotate(n_cases=Count("cases", distinct=True)),
        "tags": Tag.objects.all().annotate(n_cases=Count("cases", distinct=True)),
        "variables": VariableDefinition.objects.all().annotate(n_cases=Count("values", distinct=True)),
        "collections": _collection_tree(),
        "collection_form": CollectionForm(),
    }


@researcher_required
def taxonomy_home(request):
    return render(request, "cases/taxonomy_home.html", _taxonomy_context(request.user))


@researcher_required
def taxonomy_add(request, kind):
    if kind not in TAXONOMY_KINDS:
        raise Http404("Unknown taxonomy type.")
    _model, form_class, label = TAXONOMY_KINDS[kind]
    if request.method == "POST":
        form = form_class(request.POST)
        if form.is_valid():
            obj = form.save(commit=False)
            if hasattr(obj, "created_by"):
                obj.created_by = request.user
            obj.save()
            log_action(request, action="TAXONOMY_CHANGE", target_type=kind, target_id=obj.pk,
                       detail=f"{label} '{obj}' created")
            messages.success(request, f"{label} created.")
            return redirect("cases:taxonomy_home")
    else:
        form = form_class()
    return render(request, "cases/taxonomy_form.html", {"form": form, "kind": kind, "label": label, "obj": None})


@researcher_required
def taxonomy_edit(request, kind, pk):
    if kind not in TAXONOMY_KINDS:
        raise Http404("Unknown taxonomy type.")
    pk = _safe_int(pk)
    if pk is None:
        raise Http404("Unknown taxonomy type.")
    _model, form_class, label = TAXONOMY_KINDS[kind]
    obj = get_object_or_404(_model, pk=pk)
    if request.method == "POST":
        form = form_class(request.POST, instance=obj)
        if form.is_valid():
            obj = form.save()
            log_action(request, action="TAXONOMY_CHANGE", target_type=kind, target_id=obj.pk,
                       detail=f"{label} '{obj}' edited")
            messages.success(request, f"{label} updated.")
            return redirect("cases:taxonomy_home")
    else:
        form = form_class(instance=obj)
    return render(request, "cases/taxonomy_form.html", {"form": form, "kind": kind, "label": label, "obj": obj})


@researcher_required
@require_POST
def taxonomy_delete(request, kind, pk):
    if kind not in TAXONOMY_KINDS:
        raise Http404("Unknown taxonomy type.")
    pk = _safe_int(pk)
    if pk is None:
        raise Http404("Unknown taxonomy type.")
    model, _form_class, label = TAXONOMY_KINDS[kind]
    obj = get_object_or_404(model, pk=pk)
    try:
        name = str(obj)
        obj.delete()
        log_action(request, action="TAXONOMY_CHANGE", target_type=kind, target_id=pk, detail=f"{label} '{name}' deleted")
        messages.success(request, f"{label} '{name}' deleted.")
    except (ProtectedError, IntegrityError, ValueError):
        messages.error(
            request,
            f"This {label.lower()} is referenced by existing case values and cannot be deleted. "
            "Deactivate it instead.",
        )
    return redirect("cases:taxonomy_home")


# ----------------------------------------------------------------------
# Exports (CSV / JSON) — researcher and admin only, always audited
# ----------------------------------------------------------------------
def _case_rows(qs):
    """Yield one flat row per case for CSV/JSON export."""
    for case in qs.select_related("created_by", "validated_by").prefetch_related(
        "themes", "constructs", "tags", "collections", "variable_values__definition"
    ):
        variables = "; ".join(f"{v.definition.name}={v.display_value}" for v in case.variable_values.all() if v.display_value)
        yield [
            case.case_id,
            case.title,
            case.summary,
            case.get_status_display(),
            case.get_age_group_display(),
            f"{case.record_year}-{case.record_month:02d}",
            case.get_source_type_display(),
            case.get_setting_display(),
            case.get_consent_status_display(),
            case.documentation_notes,
            "; ".join(t.name for t in case.themes.all()),
            "; ".join(c.name for c in case.constructs.all()),
            "; ".join(t.name for t in case.tags.all()),
            "; ".join(str(c) for c in case.collections.all()),
            variables,
            case.created_by.username if case.created_by else "",
            case.created_at.strftime("%Y-%m-%d %H:%M"),
            case.updated_at.strftime("%Y-%m-%d %H:%M"),
            case.validated_by.username if case.validated_by else "",
            case.validated_at.strftime("%Y-%m-%d %H:%M") if case.validated_at else "",
        ]


EXPORT_HEADER = [
    "Case ID", "Title", "Summary", "Status", "Age group", "Record date",
    "Source type", "Setting", "Consent status", "Documentation notes",
    "Themes", "Constructs", "Tags", "Collections", "Variables",
    "Created by", "Created at", "Updated at", "Validated by", "Validated at",
]


@researcher_required
def export_cases_csv(request):
    qs, applied = build_case_queryset(request.user, request.GET)
    log_action(request, action="EXPORT_CSV", target_type="cases", target_id="list",
               detail=f"Exported {qs.count()} cases with filters {json.dumps(applied)[:200]}")
    return build_csv_response("research_cases.csv", EXPORT_HEADER, _case_rows(qs))


@researcher_required
def export_cases_json(request):
    qs, applied = build_case_queryset(request.user, request.GET)
    log_action(request, action="EXPORT_JSON", target_type="cases", target_id="list",
               detail=f"Exported {qs.count()} cases with filters {json.dumps(applied)[:200]}")
    payload = {
        "generated_at": timezone.now().isoformat(),
        "filters": applied,
        "total": qs.count(),
        "cases": [
            dict(zip([h.lower().replace(" ", "_") for h in EXPORT_HEADER], row, strict=False))
            for row in _case_rows(qs)
        ],
    }
    return build_json_response(payload, "research_cases.json")


# ----------------------------------------------------------------------
# HTMX partial: notes section refresh
# ----------------------------------------------------------------------
def _notes_partial(request, case):
    return render(request, "cases/_notes_section.html", _case_detail_context(request, case))


@login_required
def dashboard_redirect(request):  # pragma: no cover — convenience link
    return redirect("dashboard:home")

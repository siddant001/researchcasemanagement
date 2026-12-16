"""Domain services: Case ID allocation, anonymity checks, search/filters.

Everything here is deliberately framework-adjacent so views stay thin and
tests can exercise the business rules directly.
"""
from __future__ import annotations

import csv
import re
from io import StringIO
from typing import Iterable

from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector, TrigramSimilarity
from django.db import connection, IntegrityError, models, transaction
from django.db.models import Q
from django.http import HttpResponse

from .models import CaseIDCounter, Collection, ResearchCase, VariableDefinition

# ----------------------------------------------------------------------
# 1. Research Case ID allocation: TRC-YYYY-000001
# ----------------------------------------------------------------------
_CASE_ID_RE = re.compile(r"^TRC-(\d{4})-(\d{6})$")


@transaction.atomic
def allocate_case_id(year: int) -> str:
    """Allocate the next sequential case ID for ``year``.

    Safe under concurrent saves: the counter row is locked with
    ``SELECT ... FOR UPDATE`` inside a transaction and the increment uses
    an atomic ``F()`` update, so two simultaneous saves can never receive
    the same number. A unique constraint on ``ResearchCase.case_id`` is the
    final backstop.
    """
    try:
        counter = CaseIDCounter.objects.select_for_update().get(year=year)
    except CaseIDCounter.DoesNotExist:
        try:
            counter = CaseIDCounter.objects.create(year=year, last_number=0)
        except IntegrityError:  # another request created it first — take the lock
            counter = CaseIDCounter.objects.select_for_update().get(year=year)

    CaseIDCounter.objects.filter(pk=counter.pk).update(last_number=models.F("last_number") + 1)
    counter.refresh_from_db(fields=["last_number"])
    return f"TRC-{year}-{counter.last_number:06d}"


# ----------------------------------------------------------------------
# 2. Anonymity screening (warning only — cannot guarantee anonymity)
# ----------------------------------------------------------------------
_EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.\-]+")
_PHONE_RE = re.compile(r"(?:\+?\d[\d\s().\-]{7,}\d)")


def _looks_like_phone(text: str) -> bool:
    for candidate in _PHONE_RE.findall(text):
        digits = re.sub(r"\D", "", candidate)
        # 9+ digits with separators looks like a phone number (allows 10-digit years-like strings
        # inside prose to slip through deliberately: warnings, not guarantees).
        if len(digits) >= 9 and not re.fullmatch(r"(19|20)\d{2}[01]\d[0-3]\d", digits):
            return True
    return False


def detect_identifier_risks(*labelled_texts: tuple[str, str]) -> list[str]:
    """Return a list of human-readable warnings for free-text fields.

    Examples: "an email address", "a phone number". This heuristic CANNOT
    guarantee anonymity — it is a reminder for the human author, not a filter.
    """
    risks: list[str] = []
    for _label, text in labelled_texts:
        if not text:
            continue
        if _EMAIL_RE.search(text):
            risks.append("an email address")
        if _looks_like_phone(text):
            risks.append("a phone number")
    return sorted(set(risks))


# ----------------------------------------------------------------------
# 3. Search and filter construction
# ----------------------------------------------------------------------
VALID_SORTS = {
    "case_id": "case_id",
    "title": "title",
    "status": "status",
    "age_group": "age_group",
    "record_year": "record_year",
    "created_at": "created_at",
}
VALID_SORT_FIELDS = set(VALID_SORTS) | {f"-{k}" for k in VALID_SORTS}
DEFAULT_SORT = "-created_at"


def is_case_id_query(q: str) -> bool:
    return bool(_CASE_ID_RE.fullmatch(q.strip().upper())) or q.strip().upper().startswith("TRC-")


def _postgres_keyword_search(qs, q: str):
    """Full-text search (websearch syntax) with trigram fallback for typos."""
    vector = (
        SearchVector("title", weight="A")
        + SearchVector("summary", weight="B")
        + SearchVector("documentation_notes", weight="C")
    )
    query = SearchQuery(q, search_type="websearch")
    ranked = qs.annotate(search_rank=SearchRank(vector, query)).filter(
        Q(search_rank__gte=0.01) | Q(case_id__icontains=q.upper())
    )
    if ranked.exists():
        return ranked.order_by("-search_rank", "-created_at")
    # Typo tolerance: trigram similarity on the title.
    return qs.annotate(similarity=TrigramSimilarity("title", q)).filter(similarity__gt=0.25).order_by("-similarity")


def _generic_keyword_search(qs, q: str):
    """Fallback used on non-PostgreSQL backends (e.g. disposable sqlite runs)."""
    return qs.filter(
        Q(title__icontains=q) | Q(summary__icontains=q) | Q(documentation_notes__icontains=q) | Q(case_id__icontains=q.upper())
    )


def _collection_with_descendants_ids(collection: Collection) -> list[int]:
    """Include the selected collection's whole subtree when filtering."""
    ids: list[int] = [collection.pk]
    frontier = [collection.pk]
    while frontier:
        children = list(Collection.objects.filter(parent_id__in=frontier).values_list("pk", flat=True))
        ids.extend(children)
        frontier = children
    return ids


def build_case_queryset(user, params) -> tuple[models.QuerySet, dict]:
    """Combine visibility rules, keyword search and every filter.

    Returns ``(queryset, applied_filters)`` where ``applied_filters`` is a
    plain dict of the raw GET parameters that had an effect (used for
    saved-search capture and for showing active filter chips).
    """
    qs = ResearchCase.visible_to(user)
    applied: dict = {}

    # --- keyword search (Case ID + keywords) ---
    q = (params.get("q") or "").strip()
    if q:
        applied["q"] = q
        if is_case_id_query(q):
            qs = qs.filter(case_id__icontains=q.upper())
        elif connection.vendor == "postgresql":
            qs = _postgres_keyword_search(qs, q)
        else:
            qs = _generic_keyword_search(qs, q)

    # --- simple exact filters ---
    if params.get("status"):
        applied["status"] = params["status"]
        qs = qs.filter(status=params["status"])
    if params.get("age_group"):
        applied["age_group"] = params["age_group"]
        qs = qs.filter(age_group=params["age_group"])
    if params.get("source_type"):
        applied["source_type"] = params["source_type"]
        qs = qs.filter(source_type=params["source_type"])

    for field in ("theme", "construct", "tag"):
        value = params.get(field)
        if value:
            applied[field] = value
            qs = qs.filter(**{f"{'themes' if field == 'theme' else 'constructs' if field == 'construct' else 'tags'}__pk": value})

    if params.get("collection"):
        applied["collection"] = params["collection"]
        collection = Collection.objects.filter(pk=params["collection"]).first()
        if collection:
            qs = qs.filter(collections__pk__in=_collection_with_descendants_ids(collection))

    # --- record-date range ---
    year_from = params.get("year_from")
    year_to = params.get("year_to")
    if year_from:
        applied["year_from"] = year_from
        qs = qs.filter(record_year__gte=year_from)
    if year_to:
        applied["year_to"] = year_to
        qs = qs.filter(record_year__lte=year_to)

    # --- variable value filter ---
    var = params.get("var")
    if var:
        applied["var"] = var
        definition = VariableDefinition.objects.filter(pk=var).first()
        if definition:
            value_qs = ResearchCase.objects.none()
            if definition.variable_type == VariableDefinition.VariableType.CATEGORY and params.get("var_value"):
                applied["var_value"] = params["var_value"]
                value_qs = ResearchCase.objects.filter(
                    variable_values__definition=definition,
                    variable_values__value_category=params["var_value"],
                )
            elif definition.variable_type == VariableDefinition.VariableType.BOOLEAN and params.get("var_value") in ("yes", "no"):
                applied["var_value"] = params["var_value"]
                value_qs = ResearchCase.objects.filter(
                    variable_values__definition=definition,
                    variable_values__value_boolean=(params["var_value"] == "yes"),
                )
            elif definition.variable_type == VariableDefinition.VariableType.NUMBER:
                kwargs = {"variable_values__definition": definition}
                if params.get("var_min"):
                    applied["var_min"] = params["var_min"]
                    kwargs["variable_values__value_number__gte"] = params["var_min"]
                if params.get("var_max"):
                    applied["var_max"] = params["var_max"]
                    kwargs["variable_values__value_number__lte"] = params["var_max"]
                if len(kwargs) > 1:
                    value_qs = ResearchCase.objects.filter(**kwargs)
            qs = qs.filter(pk__in=value_qs.values("pk"))

    # --- ordering (whitelisted) ---
    sort = params.get("sort") or ""
    if sort and sort not in VALID_SORT_FIELDS:
        sort = ""
    if sort:
        applied["sort"] = sort
        qs = qs.order_by(sort)
    elif not q:
        qs = qs.order_by(DEFAULT_SORT)
    # (with a keyword search on PostgreSQL the rank ordering set above wins)

    return qs.distinct(), applied


# ----------------------------------------------------------------------
# 4. CSV/JSON export helpers (formula-injection safe)
# ----------------------------------------------------------------------
_DANGEROUS_PREFIXES = ("=", "+", "@", "\t", "\r")


def guard_csv_cell(value) -> str:
    """Neutralise spreadsheet formula injection (=, +, @, tab, CR prefixes).

    Numeric-looking values (e.g. -2.5) are kept intact; every other value
    that could be interpreted as a formula is prefixed with an apostrophe.
    """
    text = "" if value is None else str(value)
    if text.startswith(_DANGEROUS_PREFIXES):
        try:
            float(text)
            return text  # a real number like "-2.5"
        except (TypeError, ValueError):
            return "'" + text
    return text


def build_csv_response(filename: str, header: Iterable[str], rows: Iterable[Iterable]) -> HttpResponse:
    buffer = StringIO()
    writer = csv.writer(buffer)
    writer.writerow([guard_csv_cell(h) for h in header])
    for row in rows:
        writer.writerow([guard_csv_cell(cell) for cell in row])
    response = HttpResponse(buffer.getvalue(), content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


def build_json_response(payload: dict, filename: str) -> HttpResponse:
    import json

    response = HttpResponse(
        json.dumps(payload, indent=2, default=str), content_type="application/json; charset=utf-8"
    )
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response

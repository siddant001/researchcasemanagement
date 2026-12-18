"""Forms for cases, notes, taxonomy objects, collections and saved searches."""
from __future__ import annotations

from django import forms
from django.core.exceptions import ValidationError

from .models import (
    Collection,
    Construct,
    Note,
    ResearchCase,
    Tag,
    Theme,
    VariableDefinition,
)
from .services import detect_identifier_risks

MONTH_CHOICES = [(m, f"{m:02d}") for m in range(1, 13)]


class CaseForm(forms.Form):
    """Registration / edit form with dynamic variable fields and anonymity warnings."""

    title = forms.CharField(max_length=200, widget=forms.TextInput(attrs={"class": "form-control"}))
    summary = forms.CharField(
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 5}),
        help_text="Describe the case without any personal identifiers.",
    )
    age_group = forms.ChoiceField(
        label="Age band",
        choices=[("", "— Select age band —")] + ResearchCase.AgeGroup.choices,
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    record_month = forms.TypedChoiceField(
        label="Record month", choices=MONTH_CHOICES, coerce=int,
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    record_year = forms.IntegerField(
        label="Record year", min_value=1990, max_value=2100,
        widget=forms.NumberInput(attrs={"class": "form-control"}),
    )
    source_type = forms.ChoiceField(
        label="Source type",
        choices=[("", "— Select source type —")] + ResearchCase.SourceType.choices,
        widget=forms.Select(attrs={"class": "form-select"}),
    )

    setting = forms.ChoiceField(
        label="Documentation setting",
        choices=[("", "— Select setting —")] + ResearchCase.Setting.choices,
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    consent_status = forms.ChoiceField(
        label="Consent status",
        choices=[("", "— Select consent status —")] + ResearchCase.ConsentStatus.choices,
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    documentation_notes = forms.CharField(
        label="Documentation notes",
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 3}), required=False
    )

    themes = forms.ModelMultipleChoiceField(
        queryset=Theme.objects.all(), required=False, widget=forms.CheckboxSelectMultiple
    )
    constructs = forms.ModelMultipleChoiceField(
        queryset=Construct.objects.all(), required=False, widget=forms.SelectMultiple(attrs={"size": 6, "class": "form-select"})
    )
    collections = forms.ModelMultipleChoiceField(
        queryset=Collection.objects.all(), required=False, widget=forms.SelectMultiple(attrs={"size": 6, "class": "form-select"})
    )
    tags_text = forms.CharField(
        label="Free tags",
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "pilot, follow-up, school-sample"}),
        help_text="Comma-separated free tags; missing tags are created automatically (max 20).",
    )
    confirm_anonymity = forms.BooleanField(
        required=False,
        label="I confirm this record contains no personal identifiers",
    )

    def __init__(self, *args, definitions: list[VariableDefinition] | None = None, **kwargs):
        super().__init__(*args, **kwargs)
        self._definitions = definitions or []
        for definition in self._definitions:
            name = f"var_{definition.pk}"
            # Front-end note: every dynamic field gets a Bootstrap class so it
            # fills its grid column — bare <input>/<select> keep their intrinsic
            # width (~200px) and overflow the page on phones (audit finding #6).
            if definition.variable_type == VariableDefinition.VariableType.CATEGORY:
                self.fields[name] = forms.ChoiceField(
                    required=False,
                    label=definition.name,
                    choices=[("", "—")] + [(c, c) for c in definition.choices_list],
                    widget=forms.Select(attrs={"class": "form-select"}),
                )
            elif definition.variable_type == VariableDefinition.VariableType.NUMBER:
                self.fields[name] = forms.FloatField(
                    required=False,
                    label=definition.name,
                    widget=forms.NumberInput(attrs={"step": "any", "class": "form-control"}),
                )
            else:  # BOOLEAN
                self.fields[name] = forms.ChoiceField(
                    required=False,
                    label=definition.name,
                    choices=[("", "—"), ("yes", "Yes"), ("no", "No")],
                    widget=forms.Select(attrs={"class": "form-select"}),
                )

    # ---- anonymity screening -------------------------------------------
    @property
    def anonymity_risks(self) -> list[str]:
        return getattr(self, "_anonymity_risks", [])

    def clean(self):
        cleaned = super().clean()
        risks = detect_identifier_risks(
            ("title", cleaned.get("title", "")),
            ("summary", cleaned.get("summary", "")),
            ("documentation notes", cleaned.get("documentation_notes", "")),
            ("tags", cleaned.get("tags_text", "")),
        )
        self._anonymity_risks = risks
        if risks and not cleaned.get("confirm_anonymity"):
            raise ValidationError(
                "This text looks like it may contain %(risks)s. Please remove any identifiers, "
                "or confirm the text is already anonymised below. "
                "(This automated check is a reminder only — it cannot guarantee anonymity.)",
                code="anonymity",
                params={"risks": ", ".join(risks)},
            )
        tags_text = cleaned.get("tags_text") or ""
        tags = [t.strip().lower() for t in tags_text.split(",") if t.strip()]
        if len(tags) > 20:
            self.add_error("tags_text", "Maximum 20 tags per case.")
        if any(len(t) > 60 for t in tags):
            self.add_error("tags_text", "Each tag must be 60 characters or fewer.")
        cleaned["tag_names"] = list(dict.fromkeys(tags))
        return cleaned

    # ---- variable values -------------------------------------------------
    def variable_values(self) -> list[tuple[VariableDefinition, dict]]:
        """Return [(definition, value_dict)] for the submitted variable fields."""
        values = []
        for definition in self._definitions:
            raw = self.cleaned_data.get(f"var_{definition.pk}")
            if definition.variable_type == VariableDefinition.VariableType.CATEGORY:
                value = {"value_category": raw or ""}
            elif definition.variable_type == VariableDefinition.VariableType.NUMBER:
                value = {"value_number": raw}
            else:
                value = {"value_boolean": None if raw in (None, "") else (raw == "yes")}
            values.append((definition, value))
        return values

    # ---- persistence ------------------------------------------------------
    def _apply_classification(self, case: ResearchCase, user):
        case.themes.set(self.cleaned_data["themes"])
        case.constructs.set(self.cleaned_data["constructs"])
        case.collections.set(self.cleaned_data["collections"])
        case.tags.set(_get_or_create_tags(self.cleaned_data["tag_names"]))
        case.variable_values.all().delete()
        for definition, value in self.variable_values():
            if any(v is not None and v != "" for v in value.values()):
                case.variable_values.create(case=case, definition=definition, **value)

    def create(self, user) -> ResearchCase:
        """Build and persist a NEW case, allocating its unique Case ID."""
        from django.utils import timezone

        from .services import allocate_case_id

        data = self.cleaned_data
        case = ResearchCase(
            case_id=allocate_case_id(timezone.localdate().year),
            title=data["title"],
            summary=data["summary"],
            age_group=data["age_group"],
            record_month=data["record_month"],
            record_year=data["record_year"],
            source_type=data["source_type"],
            setting=data["setting"],
            consent_status=data["consent_status"],
            documentation_notes=data["documentation_notes"],
            status=ResearchCase.Status.DRAFT,
            created_by=user,
        )
        case.save()
        self._apply_classification(case, user)
        return case

    def save(self, *, case: ResearchCase, user) -> ResearchCase:
        """Persist edited fields onto an existing (saved) case."""
        data = self.cleaned_data
        case.title = data["title"]
        case.summary = data["summary"]
        case.age_group = data["age_group"]
        case.record_month = data["record_month"]
        case.record_year = data["record_year"]
        case.source_type = data["source_type"]
        case.setting = data["setting"]
        case.consent_status = data["consent_status"]
        case.documentation_notes = data["documentation_notes"]
        case.updated_by = user
        case.apply_edit_reopens()  # a validated case goes back to Submitted when edited
        case.save()
        self._apply_classification(case, user)
        return case


def _get_or_create_tags(names: list[str]) -> list[Tag]:
    tags = []
    for name in names:
        tag, _created = Tag.objects.get_or_create(name=name)
        tags.append(tag)
    return tags


class NoteForm(forms.ModelForm):
    class Meta:
        model = Note
        fields = ["body"]
        widgets = {
            "body": forms.Textarea(attrs={"class": "form-control", "rows": 3, "placeholder": "Add a note…"}),
        }

    def clean_body(self):
        body = self.cleaned_data["body"].strip()
        risks = detect_identifier_risks(("note", body))
        if risks:
            self._risks = risks  # warning surfaced in the UI, but notes are still saved
        if not body:
            raise ValidationError("Note cannot be empty.")
        return body

    @property
    def risks(self) -> list[str]:
        return getattr(self, "_risks", [])


class CollectionForm(forms.ModelForm):
    class Meta:
        model = Collection
        fields = ["name", "parent"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control", "placeholder": "Collection name"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["parent"].widget.attrs.update({"class": "form-select"})

    def clean(self):
        """SA-009: a collection must not become its own ancestor.

        The app only ever creates collections (no edit view), but this form
        may be reused elsewhere; a self/descendant parent would create a
        parent/child cycle and hang every collection-tree walk.
        """
        cleaned = super().clean()
        parent = cleaned.get("parent")
        instance = self.instance
        if parent and instance and instance.pk:
            if parent.pk == instance.pk:
                raise ValidationError("A collection cannot be its own parent.")
            ancestor = parent
            seen = set()
            while ancestor is not None and ancestor.pk not in seen:
                if ancestor.pk == instance.pk:
                    raise ValidationError("A collection cannot be nested under one of its own children.")
                seen.add(ancestor.pk)
                ancestor = ancestor.parent
        return cleaned


class ThemeForm(forms.ModelForm):
    class Meta:
        model = Theme
        fields = ["name", "description"]
        widgets = {"name": forms.TextInput(attrs={"class": "form-control"}),
                   "description": forms.Textarea(attrs={"class": "form-control", "rows": 2})}


class ConstructForm(forms.ModelForm):
    class Meta:
        model = Construct
        fields = ["name", "description"]
        widgets = {"name": forms.TextInput(attrs={"class": "form-control"}),
                   "description": forms.Textarea(attrs={"class": "form-control", "rows": 2})}


class VariableForm(forms.ModelForm):
    category_choices = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 4}),
        help_text="One option per line — used only for Category variables.",
    )

    class Meta:
        model = VariableDefinition
        fields = ["name", "variable_type", "category_choices", "description", "is_active"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control"}),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 2}),
        }

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("variable_type") == VariableDefinition.VariableType.CATEGORY:
            choices = [line.strip() for line in (cleaned.get("category_choices") or "").splitlines() if line.strip()]
            if len(choices) < 2:
                self.add_error("category_choices", "Provide at least two options, one per line.")
            if len({c.lower() for c in choices}) != len(choices):
                self.add_error("category_choices", "Options must be unique.")
        return cleaned

    def save(self, commit: bool = True):
        instance = super().save(commit=False)
        choices = [line.strip() for line in (self.cleaned_data.get("category_choices") or "").splitlines() if line.strip()]
        instance.category_choices = "\n".join(choices)
        if commit:
            instance.save()
        return instance


class SavedSearchForm(forms.Form):
    name = forms.CharField(max_length=120, widget=forms.TextInput(attrs={"class": "form-control"}))


class BulkTagForm(forms.Form):
    selected = forms.CharField(widget=forms.HiddenInput)
    tags_text = forms.CharField(help_text="Comma-separated tags to add to the selected cases.")

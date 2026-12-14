"""Data model for research cases and their classification system.

Model list follows the approved schema: User(role), ResearchCase,
CaseIDCounter, Theme, Construct, Tag, Collection(parent),
VariableDefinition, CaseVariableValue, Note, ValidationRecord,
SavedSearch, AuditLog (in core).
"""
from django.conf import settings
from django.db import models
from simple_history.models import HistoricalRecords


class Theme(models.Model):
    """A research theme — many themes can apply to one case."""

    name = models.CharField(max_length=120, unique=True)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class Construct(models.Model):
    """A psychological construct used as a controlled tag."""

    name = models.CharField(max_length=120, unique=True)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class Tag(models.Model):
    """A free tag created by researchers (case labels, keywords)."""

    name = models.CharField(max_length=60, unique=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class Collection(models.Model):
    """A nested folder-like grouping; a case can belong to several."""

    name = models.CharField(max_length=120)
    parent = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.CASCADE, related_name="children"
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="collections_created"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["parent", "name"], condition=models.Q(parent__isnull=False), name="unique_child_collection"
            ),
            models.UniqueConstraint(
                fields=["name"], condition=models.Q(parent__isnull=True), name="unique_root_collection"
            ),
        ]

    def __str__(self) -> str:
        if self.parent:
            return f"{self.parent} / {self.name}"
        return self.name


class VariableDefinition(models.Model):
    """A developmental, social or cognitive variable defined by researchers."""

    class VariableType(models.TextChoices):
        CATEGORY = "CATEGORY", "Category (choice list)"
        NUMBER = "NUMBER", "Number"
        BOOLEAN = "BOOLEAN", "Yes / No"

    name = models.CharField(max_length=120, unique=True)
    variable_type = models.CharField(max_length=10, choices=VariableType.choices)
    category_choices = models.TextField(
        blank=True,
        help_text="For category variables: one option per line.",
    )
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="variables_created"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return f"{self.name} ({self.get_variable_type_display()})"

    @property
    def choices_list(self) -> list[str]:
        return [line.strip() for line in self.category_choices.splitlines() if line.strip()]


class CaseVariableValue(models.Model):
    """The value one case has for one defined variable."""

    case = models.ForeignKey("ResearchCase", on_delete=models.CASCADE, related_name="variable_values")
    definition = models.ForeignKey(VariableDefinition, on_delete=models.PROTECT, related_name="values")
    value_category = models.CharField(max_length=120, blank=True)
    value_number = models.FloatField(null=True, blank=True)
    value_boolean = models.BooleanField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["case", "definition"], name="unique_case_variable"),
        ]

    def __str__(self) -> str:
        return f"{self.definition.name} = {self.display_value}"

    @property
    def display_value(self) -> str:
        if self.definition.variable_type == VariableDefinition.VariableType.CATEGORY:
            return self.value_category
        if self.definition.variable_type == VariableDefinition.VariableType.NUMBER:
            return "—" if self.value_number is None else f"{self.value_number:g}"
        return {True: "Yes", False: "No", None: ""}.get(self.value_boolean, "")


class CaseIDCounter(models.Model):
    """Per-year monotonic counter used to allocate TRC-YYYY-NNNNNN IDs."""

    year = models.PositiveIntegerField(unique=True)
    last_number = models.PositiveIntegerField(default=0)

    def __str__(self) -> str:
        return f"{self.year}: {self.last_number}"


class ResearchCase(models.Model):
    """An anonymised psychological research case record."""

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        SUBMITTED = "SUBMITTED", "Submitted"
        VALIDATED = "VALIDATED", "Validated"
        RETURNED = "RETURNED", "Returned"

    class AgeGroup(models.TextChoices):
        G0_4 = "0-4", "0–4 years"
        G5_12 = "5-12", "5–12 years"
        G13_17 = "13-17", "13–17 years"
        G18_25 = "18-25", "18–25 years"
        G26_40 = "26-40", "26–40 years"
        G41_60 = "41-60", "41–60 years"
        G61 = "61+", "61+ years"

    class SourceType(models.TextChoices):
        CLINICAL_INTERVIEW = "CLINICAL_INTERVIEW", "Clinical interview"
        SELF_REPORT = "SELF_REPORT", "Self-report questionnaire"
        PARENT_TEACHER = "PARENT_TEACHER", "Parent / teacher report"
        OBSERVATION = "OBSERVATION", "Behavioural observation"
        ARCHIVAL = "ARCHIVAL", "Archival record"
        MIXED = "MIXED", "Mixed sources"

    class Setting(models.TextChoices):
        CLINICAL = "CLINICAL", "Clinical service"
        SCHOOL = "SCHOOL", "School"
        COMMUNITY = "COMMUNITY", "Community programme"
        LAB = "LAB", "Laboratory"
        ONLINE = "ONLINE", "Online survey"
        OTHER = "OTHER", "Other"

    class ConsentStatus(models.TextChoices):
        OBTAINED = "OBTAINED", "Informed consent obtained"
        GUARDIAN_ASSENT = "GUARDIAN_ASSENT", "Guardian consent and assent"
        WAIVED = "WAIVED", "Waived (archival / secondary data)"
        UNKNOWN = "UNKNOWN", "Unknown"

    # ---- identity ------------------------------------------------------
    case_id = models.CharField(max_length=32, unique=True, editable=False, db_index=True)

    # ---- core fields ---------------------------------------------------
    title = models.CharField(max_length=200)
    summary = models.TextField()
    age_group = models.CharField(max_length=10, choices=AgeGroup.choices)
    record_year = models.PositiveIntegerField(db_index=True)
    record_month = models.PositiveSmallIntegerField(db_index=True)
    source_type = models.CharField(max_length=30, choices=SourceType.choices)

    # ---- standardised documentation fields ------------------------------
    setting = models.CharField(max_length=20, choices=Setting.choices)
    consent_status = models.CharField(max_length=30, choices=ConsentStatus.choices)
    documentation_notes = models.TextField(blank=True)

    # ---- workflow --------------------------------------------------------
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT, db_index=True)

    # ---- classification ---------------------------------------------------
    themes = models.ManyToManyField(Theme, blank=True, related_name="cases")
    constructs = models.ManyToManyField(Construct, blank=True, related_name="cases")
    tags = models.ManyToManyField(Tag, blank=True, related_name="cases")
    collections = models.ManyToManyField(Collection, blank=True, related_name="cases")

    # ---- provenance and lifecycle ------------------------------------------
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="cases_created"
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="cases_updated"
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)
    validated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="cases_validated"
    )
    validated_at = models.DateTimeField(null=True, blank=True)

    is_deleted = models.BooleanField(default=False, db_index=True)
    deleted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="cases_deleted"
    )
    deleted_at = models.DateTimeField(null=True, blank=True)

    history = HistoricalRecords()

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(record_month__gte=1) & models.Q(record_month__lte=12),
                name="record_month_is_1_to_12",
            ),
            models.CheckConstraint(condition=models.Q(record_year__gte=1990), name="record_year_min_1990"),
        ]
        indexes = [
            models.Index(fields=["status", "is_deleted"]),
            models.Index(fields=["age_group"]),
        ]

    def __str__(self) -> str:
        return f"{self.case_id} — {self.title}"

    # ---- visibility ------------------------------------------------------
    @classmethod
    def visible_to(cls, user):
        """Interns see their own records plus validated ones; researchers and admins see all."""
        qs = cls.objects.filter(is_deleted=False)
        if user.is_authenticated and user.can_view_all_cases:
            return qs
        return qs.filter(models.Q(created_by=user) | models.Q(status=cls.Status.VALIDATED))

    # ---- workflow transitions ---------------------------------------------
    def submit(self, user):
        if self.status not in (self.Status.DRAFT, self.Status.RETURNED):
            raise ValueError("Only Draft or Returned cases can be submitted.")
        if not (user.is_researcher_role or self.created_by_id == user.id):
            raise PermissionError("You can only submit your own cases.")
        self.status = self.Status.SUBMITTED
        self.save(update_fields=["status", "updated_at"])

    def validate(self, user):
        if not user.can_validate:
            raise PermissionError("Only researchers and admins can validate.")
        if self.status != self.Status.SUBMITTED:
            raise ValueError("Only Submitted cases can be validated.")
        from django.utils import timezone

        self.status = self.Status.VALIDATED
        self.validated_by = user
        self.validated_at = timezone.now()
        self.save(update_fields=["status", "validated_by", "validated_at", "updated_at"])
        ValidationRecord.objects.create(
            case=self, validator=user, decision=ValidationRecord.Decision.VALIDATED
        )

    def return_for_revision(self, user, comment: str):
        if not user.can_validate:
            raise PermissionError("Only researchers and admins can return cases.")
        if self.status != self.Status.SUBMITTED:
            raise ValueError("Only Submitted cases can be returned.")
        if not comment.strip():
            raise ValueError("A comment is required when returning a case.")
        self.status = self.Status.RETURNED
        self.save(update_fields=["status", "updated_at"])
        ValidationRecord.objects.create(
            case=self, validator=user, decision=ValidationRecord.Decision.RETURNED, comment=comment.strip()
        )

    def apply_edit_reopens(self):
        """Editing a validated case sends it back to Submitted (workflow rule)."""
        if self.status == self.Status.VALIDATED:
            self.status = self.Status.SUBMITTED
            self.validated_by = None
            self.validated_at = None
            self.save(update_fields=["status", "validated_by", "validated_at", "updated_at"])


class Note(models.Model):
    """A researcher note attached to a case (no files uploaded in v1)."""

    case = models.ForeignKey(ResearchCase, on_delete=models.CASCADE, related_name="notes")
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="notes_written"
    )
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Note by {self.author} on {self.case.case_id}"


class ValidationRecord(models.Model):
    """Who validated (or returned) a case, when, and why."""

    class Decision(models.TextChoices):
        VALIDATED = "VALIDATED", "Validated"
        RETURNED = "RETURNED", "Returned"

    case = models.ForeignKey(ResearchCase, on_delete=models.CASCADE, related_name="validation_records")
    validator = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="validations_made"
    )
    decision = models.CharField(max_length=10, choices=Decision.choices)
    comment = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.get_decision_display()} by {self.validator} on {self.case.case_id}"


class SavedSearch(models.Model):
    """A named set of list filters a user wants to run again."""

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="saved_searches"
    )
    name = models.CharField(max_length=120)
    filters = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["owner", "name"], name="unique_saved_search_name_per_user")
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.owner.username})"

"""Tamper-evident-ish audit trail: who did what, when, from where.

Logs logins, exports, validations, deletions and taxonomy changes.
This is an internal record for the prototype — every security-relevant
mutation should call :func:`core.audit.log_action`.
"""
from django.conf import settings
from django.db import models


class AuditLog(models.Model):
    """One row per security-relevant event."""

    class Action(models.TextChoices):
        LOGIN = "LOGIN", "Login"
        LOGOUT = "LOGOUT", "Logout"
        LOGIN_LOCKED = "LOGIN_LOCKED", "Login locked out"
        CASE_CREATE = "CASE_CREATE", "Case created"
        CASE_EDIT = "CASE_EDIT", "Case edited"
        CASE_SUBMIT = "CASE_SUBMIT", "Case submitted"
        CASE_VALIDATE = "CASE_VALIDATE", "Case validated"
        CASE_RETURN = "CASE_RETURN", "Case returned"
        CASE_DELETE = "CASE_DELETE", "Case soft-deleted"
        NOTE_ADD = "NOTE_ADD", "Note added"
        NOTE_DELETE = "NOTE_DELETE", "Note deleted"
        TAG_BULK = "TAG_BULK", "Bulk tagging applied"
        EXPORT_CSV = "EXPORT_CSV", "CSV export"
        EXPORT_JSON = "EXPORT_JSON", "JSON export"
        SAVED_SEARCH = "SAVED_SEARCH", "Saved search"
        TAXONOMY_CHANGE = "TAXONOMY_CHANGE", "Taxonomy change"
        USER_MANAGE = "USER_MANAGE", "User management"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="audit_entries",
    )
    action = models.CharField(max_length=30, choices=Action.choices, db_index=True)
    target_type = models.CharField(max_length=60, blank=True)
    target_id = models.CharField(max_length=60, blank=True)
    detail = models.TextField(blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Audit log entry"
        verbose_name_plural = "Audit log entries"

    def __str__(self) -> str:
        who = self.user.username if self.user_id else "anonymous"
        return f"{self.created_at:%Y-%m-%d %H:%M} {who} {self.action} {self.target_type}#{self.target_id}"

"""Audit-lockout bridge: record axes lockout events in the AuditLog.

django-axes raises PermissionDenied before the login view runs once the
account is locked, so LoginView.form_invalid never sees those attempts.
The user_lockout signal is the only reliable hook — it fires exactly when
the documented 5-attempt limit trips, and the AuditLog already defines the
LOGIN_LOCKED action for it.
"""
import logging

from axes.signals import user_locked_out
from django.dispatch import receiver

from core.audit import log_action

logger = logging.getLogger("axes")


@receiver(user_locked_out)
def audit_login_lockout(sender, request, credentials=None, **kwargs):
    username = (credentials or {}).get("username", "") or request.POST.get("username", "")
    log_action(
        request,
        action="LOGIN_LOCKED",
        detail=f"Account lockout triggered for '{username}'",
    )
    logger.info("Lockout audited for '%s'", username)

"""Helper to write audit entries consistently."""
from __future__ import annotations

from typing import TYPE_CHECKING

from .models import AuditLog

if TYPE_CHECKING:  # pragma: no cover
    from django.http import HttpRequest


def log_action(
    request: HttpRequest | None = None,
    *,
    action: str,
    target_type: str = "",
    target_id: str | int = "",
    detail: str = "",
    user=None,
) -> AuditLog:
    """Record one audit entry.

    ``user`` falls back to ``request.user``; pass explicitly when the actor
    differs from the requester (e.g. admin actions on behalf of others).
    """
    if user is None and request is not None:
        user = getattr(request, "user", None)
    ip = request.META.get("REMOTE_ADDR") if request else None
    ua = (request.META.get("HTTP_USER_AGENT") or "")[:200] if request else ""
    return AuditLog.objects.create(
        user=user if getattr(user, "is_authenticated", False) else None,
        action=action,
        target_type=target_type,
        target_id=str(target_id),
        detail=detail[:2000],
        ip_address=ip,
        user_agent=ua,
    )

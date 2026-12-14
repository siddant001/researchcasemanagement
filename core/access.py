"""Shared access-control decorators.

Permissions are enforced on the SERVER for every view, HTMX partial,
search result, dashboard count and export — never only by hiding buttons.
"""
from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


def researcher_required(view):
    """Allow interns too? No — only Researcher/Admin roles pass."""

    @wraps(view)
    @login_required
    def _wrapped(request, *args, **kwargs):
        user = request.user
        if not user.is_authenticated or not user.is_researcher_role:
            raise PermissionDenied("Researcher or administrator role required.")
        return view(request, *args, **kwargs)

    return _wrapped


def admin_required(view):
    @wraps(view)
    @login_required
    def _wrapped(request, *args, **kwargs):
        user = request.user
        if not user.is_authenticated or not user.is_admin_role:
            raise PermissionDenied("Administrator role required.")
        return view(request, *args, **kwargs)

    return _wrapped

"""Audit Phase 3/6: login auditing and django-axes lockout behaviour.

SA-011 regression: previously every failed POST ran authenticate() twice
(once in custom_login for the audit, once inside the auth form), so axes
counted TWO failures per attempt and locked accounts after 3 real tries —
contradicting the documented 5. Now exactly one authenticate per POST.
"""
import pytest
from django.urls import reverse

from core.models import AuditLog

pytestmark = pytest.mark.django_db


def _attempt(client, username, password):
    return client.post(reverse("accounts:login"), {"username": username, "password": password})


def test_successful_login_is_audited(client, intern):
    response = _attempt(client, intern.username, "test-pass-12345")
    assert response.status_code == 302
    assert AuditLog.objects.filter(action="LOGIN", user=intern,
                                   detail=f"User {intern.username} logged in").exists()


def test_failed_login_audited_exactly_once(client, intern):
    for _ in range(2):
        response = _attempt(client, intern.username, "totally-wrong")
        assert response.status_code == 200
    entries = AuditLog.objects.filter(detail=f"Failed login attempt for '{intern.username}'")
    assert entries.count() == 2  # one audit row per attempt — never two
    assert not any("totally-wrong" in e.detail for e in entries), "passwords must never be logged"


def test_unknown_user_failure_audited_without_enumeration(client):
    response = _attempt(client, "ghost.user", "whatever-pass")
    assert response.status_code == 200
    assert AuditLog.objects.filter(detail="Failed login attempt for 'ghost.user'").exists()


def test_lockout_after_documented_five_attempts(client, intern):
    """5 wrong attempts → the 5th returns 429 + LOGIN_LOCKED audit row.

    django-axes with AXES_FAILURE_LIMIT=5 locks ON the 5th failed attempt
    (which is exactly what the login page text documents). Before SA-011's
    fix the lockout tripped on the 3rd real attempt (double counting).
    """
    for _ in range(4):
        response = _attempt(client, intern.username, "wrong-pass-again")
        assert response.status_code == 200, "attempts 1-4 must render the login form"
    response = _attempt(client, intern.username, "wrong-pass-again")
    assert response.status_code == 429, "the 5th failed attempt must be locked out"
    assert AuditLog.objects.filter(action="LOGIN_LOCKED").exists()


def test_lockout_is_per_username(client, intern, researcher):
    """Locking one account must not lock a different one from the same IP."""
    for _ in range(5):
        _attempt(client, intern.username, "wrong")
    response = _attempt(client, researcher.username, "wrong-pass-xyz")
    assert response.status_code == 200, "other accounts stay unaffected"


def test_successful_login_resets_failure_counter(client, intern):
    for _ in range(3):
        _attempt(client, intern.username, "nope")
    _attempt(client, intern.username, "test-pass-12345")  # success resets (AXES_RESET_ON_SUCCESS)
    client.logout()
    for _ in range(4):
        response = _attempt(client, intern.username, "nope")
        assert response.status_code == 200
    # 5th failure after the reset → locked (not the 2nd)
    response = _attempt(client, intern.username, "nope")
    assert response.status_code == 429

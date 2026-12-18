"""SA-012 regression: administrators cannot demote or deactivate themselves.

Every user_edit editor is admin-capable, so self-demotion is the single path
that can leave the platform with zero active administrators (unrecoverable
without direct database access). Profile fields and own-password changes are
still allowed.
"""
import pytest
from django.urls import reverse

from accounts.models import User
from core.models import AuditLog

pytestmark = pytest.mark.django_db


def _edit_payload(**overrides):
    payload = {
        "first_name": "Test",
        "last_name": "Admin",
        "email": "admin@example.test",
        "role": User.Role.ADMIN,
        "is_active": "on",
        "new_password": "",
    }
    payload.update(overrides)
    return payload


def test_admin_cannot_demote_self(client, admin_user):
    client.force_login(admin_user)
    response = client.post(reverse("accounts:user_edit", args=[admin_user.pk]),
                           _edit_payload(role=User.Role.INTERN))
    assert response.status_code == 302
    admin_user.refresh_from_db()
    assert admin_user.role == User.Role.ADMIN, "self-demotion must be blocked"
    assert admin_user.is_active is True


def test_admin_cannot_deactivate_self(client, admin_user):
    client.force_login(admin_user)
    response = client.post(reverse("accounts:user_edit", args=[admin_user.pk]),
                           _edit_payload())  # is_active omitted → False
    payload = _edit_payload()
    payload.pop("is_active")
    response = client.post(reverse("accounts:user_edit", args=[admin_user.pk]), payload)
    assert response.status_code == 302
    admin_user.refresh_from_db()
    assert admin_user.is_active is True, "self-deactivation must be blocked"


def test_admin_can_still_edit_own_profile_and_password(client, admin_user):
    client.force_login(admin_user)
    response = client.post(reverse("accounts:user_edit", args=[admin_user.pk]),
                           _edit_payload(first_name="Renamed",
                                         new_password="Even-Str0nger-Pass!"))
    assert response.status_code == 302
    admin_user.refresh_from_db()
    assert admin_user.first_name == "Renamed"
    assert admin_user.check_password("Even-Str0nger-Pass!")
    assert admin_user.role == User.Role.ADMIN
    assert admin_user.is_active is True
    assert AuditLog.objects.filter(
        action="USER_MANAGE", target_id=str(admin_user.pk), detail__contains="password reset"
    ).exists()


def test_admin_can_edit_other_users_roles(client, admin_user, intern):
    client.force_login(admin_user)
    response = client.post(reverse("accounts:user_edit", args=[intern.pk]),
                           _edit_payload(role=User.Role.RESEARCHER))
    assert response.status_code == 302
    intern.refresh_from_db()
    assert intern.role == User.Role.RESEARCHER


def test_last_admin_survives_any_self_edit(client, admin_user):
    """End-to-end: one admin only — every self-edit leaves an active admin."""
    assert User.objects.filter(is_active=True, role=User.Role.ADMIN).count() == 1
    client.force_login(admin_user)
    for role in (User.Role.INTERN, User.Role.RESEARCHER):
        client.post(reverse("accounts:user_edit", args=[admin_user.pk]), _edit_payload(role=role))
    admin_user.refresh_from_db()
    assert User.objects.filter(is_active=True, role=User.Role.ADMIN).exists()
    assert admin_user.role == User.Role.ADMIN

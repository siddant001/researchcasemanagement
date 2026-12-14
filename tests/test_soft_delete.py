"""Soft delete hides cases everywhere without physical removal."""
import pytest
from django.urls import reverse

from cases.models import ResearchCase

pytestmark = pytest.mark.django_db


def test_deleted_case_hidden_from_lists(admin_user, client, case_factory):
    case = case_factory(admin_user, title="Soft deleted case")
    case.is_deleted = True
    case.save(update_fields=["is_deleted"])

    assert not ResearchCase.visible_to(admin_user).filter(pk=case.pk).exists()

    client.force_login(admin_user)
    response = client.get(reverse("cases:list"))
    assert b"Soft deleted case" not in response.content


def test_deleted_case_still_in_database(admin_user, case_factory):
    case = case_factory(admin_user, title="Still exists")
    case.is_deleted = True
    case.save(update_fields=["is_deleted"])
    assert ResearchCase.objects.filter(pk=case.pk, title="Still exists").exists()


def test_non_admin_cannot_delete(researcher, client, case_factory):
    case = case_factory(researcher)
    client.force_login(researcher)
    assert client.post(reverse("cases:delete", args=[case.pk])).status_code == 403
    case.refresh_from_db()
    assert case.is_deleted is False

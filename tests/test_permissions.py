"""The role permission matrix, enforced server-side on every view type."""
import pytest
from django.urls import reverse

from cases.models import ResearchCase

pytestmark = pytest.mark.django_db


# ---------------------------------------------------------------- visibility
def test_intern_sees_own_and_validated_only(intern, researcher, case_factory):
    own = case_factory(intern)
    other_draft = case_factory(researcher)
    other_validated = case_factory(researcher, status=ResearchCase.Status.VALIDATED)

    visible = set(ResearchCase.visible_to(intern).values_list("pk", flat=True))
    assert other_draft.pk not in visible
    assert other_validated.pk in visible
    assert own.pk in visible
    assert len(visible) == 2


def test_researcher_sees_all(researcher, intern, case_factory):
    case_factory(intern, status=ResearchCase.Status.DRAFT)
    case_factory(researcher)
    assert ResearchCase.visible_to(researcher).count() == 2


# ---------------------------------------------------------------- view access matrix
def _url_matrix():
    return [
        ("cases:list", None, 200, 200),          # (name, kwargs, researcher_ok, intern_status)
        ("cases:create", None, 200, 200),
        ("cases:taxonomy_home", None, 200, 403),
        ("dashboard:home", None, 200, 200),
        ("accounts:user_list", None, 403, 403),
    ]


@pytest.mark.parametrize("url_name,kwargs,researcher_status,intern_status", _url_matrix())
def test_page_access_by_role(researcher, intern, client, url_name, kwargs, researcher_status, intern_status):
    client.force_login(researcher)
    assert client.get(reverse(url_name, args=kwargs or None)).status_code == researcher_status
    client.logout()
    client.force_login(intern)
    assert client.get(reverse(url_name, args=kwargs or None)).status_code == intern_status


# ---------------------------------------------------------------- actions
def test_intern_cannot_validate(intern, researcher, client, case_factory):
    case = case_factory(researcher, status=ResearchCase.Status.SUBMITTED)
    client.force_login(intern)
    response = client.post(reverse("cases:validate", args=[case.pk]))
    assert response.status_code == 403
    case.refresh_from_db()
    assert case.status == ResearchCase.Status.SUBMITTED


def test_intern_cannot_export(intern, client, case_factory):
    case_factory(intern)
    client.force_login(intern)
    assert client.get(reverse("cases:export_csv")).status_code == 403
    assert client.get(reverse("cases:export_json")).status_code == 403
    assert client.get(reverse("dashboard:export_summary_csv")).status_code == 403


def test_intern_cannot_bulk_tag(intern, client, case_factory):
    case = case_factory(intern)
    client.force_login(intern)
    response = client.post(reverse("cases:bulk_tag"), {"selected": str(case.pk), "tags_text": "x"})
    assert response.status_code == 403


def test_intern_cannot_manage_taxonomy(intern, client):
    client.force_login(intern)
    assert client.post(reverse("cases:taxonomy_add", args=["theme"]), {"name": "X"}).status_code == 403


def test_researcher_can_validate(researcher, intern, client, case_factory):
    case = case_factory(intern, status=ResearchCase.Status.SUBMITTED)
    client.force_login(researcher)
    response = client.post(reverse("cases:validate", args=[case.pk]))
    assert response.status_code in (200, 302)
    case.refresh_from_db()
    assert case.status == ResearchCase.Status.VALIDATED
    assert case.validated_by == researcher


def test_only_admin_can_soft_delete(intern, researcher, admin_user, client, case_factory):
    case = case_factory(intern)
    client.force_login(researcher)
    assert client.post(reverse("cases:delete", args=[case.pk])).status_code == 403
    client.logout()
    client.force_login(admin_user)
    assert client.post(reverse("cases:delete", args=[case.pk])).status_code in (200, 302)
    case.refresh_from_db()
    assert case.is_deleted is True


def test_anonymous_is_redirected_to_login(client):
    response = client.get(reverse("cases:list"))
    assert response.status_code == 302
    assert "/accounts/login/" in response.url


def test_htmx_detail_enforces_visibility(intern, researcher, client, case_factory):
    other = case_factory(researcher, status=ResearchCase.Status.DRAFT)
    client.force_login(intern)
    response = client.get(reverse("cases:detail", args=[other.pk]))
    assert response.status_code == 404  # not leaked, no existence probe

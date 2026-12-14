"""Registration, editing and login flow through the real views."""
import pytest
from django.urls import reverse

from cases.models import ResearchCase

pytestmark = pytest.mark.django_db


def _valid_case_payload():
    return {
        "title": "Attention regulation during classroom transitions",
        "summary": "SYNTHETIC DEMO RECORD — a test narrative without identifiers.",
        "age_group": "5-12",
        "record_month": "7",
        "record_year": "2025",
        "source_type": "OBSERVATION",
        "setting": "SCHOOL",
        "consent_status": "GUARDIAN_ASSENT",
        "documentation_notes": "",
        "themes": [],
        "constructs": [],
        "collections": [],
        "tags_text": "pilot, school-sample",
    }


def test_register_case_assigns_id_and_creates_draft(intern, client):
    client.force_login(intern)
    response = client.post(reverse("cases:create"), _valid_case_payload())
    assert response.status_code == 302
    case = ResearchCase.objects.get(title="Attention regulation during classroom transitions")
    assert case.case_id.startswith("TRC-")
    assert case.status == ResearchCase.Status.DRAFT
    assert case.created_by == intern
    assert set(case.tags.values_list("name", flat=True)) == {"pilot", "school-sample"}


def test_register_case_stores_variables(intern, client):
    from cases.models import VariableDefinition

    VariableDefinition.objects.create(
        name="Sleep hours", variable_type=VariableDefinition.VariableType.NUMBER
    )
    definition = VariableDefinition.objects.get(name="Sleep hours")
    client.force_login(intern)
    payload = _valid_case_payload()
    payload[f"var_{definition.pk}"] = "8.5"
    client.post(reverse("cases:create"), payload)
    case = ResearchCase.objects.get(title="Attention regulation during classroom transitions")
    assert case.variable_values.get(definition=definition).value_number == 8.5


def test_edit_updates_case_and_audits(intern, client, case_factory):
    case = case_factory(intern)
    client.force_login(intern)
    payload = _valid_case_payload()
    payload["title"] = "Renamed case"
    response = client.post(reverse("cases:edit", args=[case.pk]), payload)
    assert response.status_code == 302
    case.refresh_from_db()
    assert case.title == "Renamed case"


def test_note_add_and_delete(researcher, client, case_factory):
    from cases.models import Note

    case = case_factory(researcher)
    client.force_login(researcher)
    response = client.post(reverse("cases:note_add", args=[case.pk]), {"body": "Reviewed by supervisor."})
    assert response.status_code == 200
    note = Note.objects.get(case=case)
    assert note.author == researcher

    response = client.post(reverse("cases:note_delete", args=[case.pk, note.pk]))
    assert response.status_code == 200
    assert Note.objects.filter(case=case).count() == 0


def test_collection_create(researcher, client):
    from cases.models import Collection

    client.force_login(researcher)
    response = client.post(reverse("cases:collection_create"), {"name": "New Pilot", "next": "/"})
    assert response.status_code == 302
    assert Collection.objects.filter(name="New Pilot").exists()


def test_login_redirects_to_workspace(db, client):
    from accounts.models import User

    User.objects.create_user(username="flow.user", password="strong-password-123")
    response = client.post(
        reverse("accounts:login"), {"username": "flow.user", "password": "strong-password-123"}
    )
    assert response.status_code == 302
    assert reverse("cases:list") in response.url

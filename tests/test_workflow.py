"""Validation workflow: Draft -> Submitted -> Validated / Returned."""
import pytest
from django.urls import reverse

from cases.models import ResearchCase, ValidationRecord

pytestmark = pytest.mark.django_db


def submit(client, case):
    return client.post(reverse("cases:submit", args=[case.pk]))


def test_owner_submits_draft(intern, client, case_factory):
    case = case_factory(intern)
    client.force_login(intern)
    assert submit(client, case).status_code in (200, 302)
    case.refresh_from_db()
    assert case.status == ResearchCase.Status.SUBMITTED


def test_researcher_can_submit_others_submitted_flow(intern, researcher, case_factory):
    """Researchers/admins may act on any record; interns only on their own."""
    case = case_factory(intern)
    case.submit(researcher)  # researcher may submit on the owner's behalf
    assert case.status == ResearchCase.Status.SUBMITTED


def test_intern_cannot_submit_others_draft(intern, researcher, case_factory):
    case = case_factory(researcher)
    with pytest.raises(PermissionError):
        case.submit(intern)


def test_validate_creates_validation_record(researcher, intern, client, case_factory):
    case = case_factory(intern)
    case.submit(intern)
    client.force_login(researcher)
    client.post(reverse("cases:validate", args=[case.pk]))
    record = ValidationRecord.objects.get(case=case)
    assert record.decision == ValidationRecord.Decision.VALIDATED
    assert record.validator == researcher


def test_return_requires_comment(researcher, intern, client, case_factory):
    case = case_factory(intern, status=ResearchCase.Status.SUBMITTED)
    client.force_login(researcher)
    client.post(reverse("cases:return", args=[case.pk]), {"comment": ""})
    case.refresh_from_db()
    assert case.status == ResearchCase.Status.SUBMITTED  # unchanged without a comment

    client.post(reverse("cases:return", args=[case.pk]), {"comment": "Please fix the age band."})
    case.refresh_from_db()
    assert case.status == ResearchCase.Status.RETURNED
    assert ValidationRecord.objects.filter(case=case, decision=ValidationRecord.Decision.RETURNED).exists()


def test_editing_validated_case_reopens_as_submitted(researcher, client, case_factory):
    case = case_factory(researcher, status=ResearchCase.Status.VALIDATED)
    client.force_login(researcher)
    payload = {
        "title": "Edited after validation",
        "summary": case.summary,
        "age_group": case.age_group,
        "record_month": case.record_month,
        "record_year": case.record_year,
        "source_type": case.source_type,
        "setting": case.setting,
        "consent_status": case.consent_status,
        "documentation_notes": "",
        "themes": [],
        "constructs": [],
        "collections": [],
        "tags_text": "",
    }
    response = client.post(reverse("cases:edit", args=[case.pk]), payload)
    assert response.status_code == 302
    case.refresh_from_db()
    assert case.status == ResearchCase.Status.SUBMITTED
    assert case.title == "Edited after validation"


def test_returned_case_can_be_resubmitted(intern, client, case_factory):
    case = case_factory(intern, status=ResearchCase.Status.RETURNED)
    client.force_login(intern)
    submit(client, case)
    case.refresh_from_db()
    assert case.status == ResearchCase.Status.SUBMITTED

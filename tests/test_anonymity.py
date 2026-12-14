"""Anonymity screening: email and phone detection, form confirmation flow."""
import pytest
from django.urls import reverse

from cases.forms import CaseForm
from cases.services import detect_identifier_risks


def test_detects_email():
    assert "an email address" in detect_identifier_risks(("summary", "reach me at john.doe@example.com"))


def test_detects_phone():
    assert "a phone number" in detect_identifier_risks(("summary", "call +91 98765 43210 today"))


def test_clean_text_has_no_risk():
    assert detect_identifier_risks(("summary", "The participant showed improved attention.")) == []


def test_blocks_save_without_confirmation(db):
    form = CaseForm(
        data={
            "title": "Contact case",
            "summary": "Please email admin@example.org for details.",
            "age_group": "26-40",
            "record_month": "3",
            "record_year": "2025",
            "source_type": "CLINICAL_INTERVIEW",
            "setting": "CLINICAL",
            "consent_status": "OBTAINED",
            "documentation_notes": "",
            "tags_text": "",
        },
        definitions=[],
    )
    assert not form.is_valid()
    assert any("anonymity" in error for error in form.non_field_errors())


def test_allows_save_after_confirmation(db):
    form = CaseForm(
        data={
            "title": "Contact case",
            "summary": "Please email admin@example.org for details.",
            "age_group": "26-40",
            "record_month": "3",
            "record_year": "2025",
            "source_type": "CLINICAL_INTERVIEW",
            "setting": "CLINICAL",
            "consent_status": "OBTAINED",
            "documentation_notes": "",
            "tags_text": "",
            "confirm_anonymity": "on",
        },
        definitions=[],
    )
    assert form.is_valid(), form.errors


@pytest.mark.django_db
def test_registration_view_blocks_unconfirmed_email(admin_user, client):
    client.force_login(admin_user)
    response = client.post(
        reverse("cases:create"),
        {
            "title": "Identifier case",
            "summary": "contact name@example.com",
            "age_group": "26-40",
            "record_month": "3",
            "record_year": "2025",
            "source_type": "CLINICAL_INTERVIEW",
            "setting": "CLINICAL",
            "consent_status": "OBTAINED",
            "documentation_notes": "",
            "tags_text": "",
        },
    )
    assert response.status_code == 200  # form re-rendered with the warning
    assert b"anonymity" in response.content.lower()

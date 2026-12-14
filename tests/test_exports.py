"""CSV/JSON exports: role access, audit logging, formula-injection guard."""
import csv
import io
import json

import pytest
from django.urls import reverse

from cases.services import build_csv_response, guard_csv_cell
from core.models import AuditLog

pytestmark = pytest.mark.django_db


def test_guard_prefixes_formula_injection():
    assert guard_csv_cell('=HYPERLINK("http://evil")') == "'=HYPERLINK(\"http://evil\")"
    assert guard_csv_cell("=1+1") == "'=1+1"
    assert guard_csv_cell("+cmd") == "'+cmd"
    assert guard_csv_cell("@SUM(A1)") == "'@SUM(A1)"
    assert guard_csv_cell("-2.5") == "-2.5"  # real numbers stay intact
    assert guard_csv_cell("plain text") == "plain text"


def test_csv_response_wraps_everything():
    response = build_csv_response("x.csv", ["Title", "Count"], [["=danger", "3"], ["safe", -4]])
    rows = list(csv.reader(io.StringIO(response.content.decode())))
    assert rows[1][0] == "'=danger"
    assert rows[2][1] == "-4"


def test_export_csv_lists_and_audits(researcher, case_factory, client):
    case_factory(researcher, title="Exported case")
    client.force_login(researcher)
    response = client.get(reverse("cases:export_csv"))
    assert response.status_code == 200
    assert response["Content-Type"].startswith("text/csv")
    rows = list(csv.reader(io.StringIO(response.content.decode())))
    assert rows[0][0] == "Case ID"
    assert any("Exported case" in cell for row in rows for cell in row)
    assert AuditLog.objects.filter(action="EXPORT_CSV").exists()


def test_export_json_structure(researcher, case_factory, client):
    case_factory(researcher, title="Json export case")
    client.force_login(researcher)
    response = client.get(reverse("cases:export_json"))
    payload = json.loads(response.content)
    assert payload["total"] == 1
    assert payload["cases"][0]["title"] == "Json export case"


def test_export_respects_filters(researcher, case_factory, client):
    case_factory(researcher, title="Alpha target")
    case_factory(researcher, title="Beta ignored")
    client.force_login(researcher)
    response = client.get(reverse("cases:export_csv"), {"q": "alpha"})
    rows = list(csv.reader(io.StringIO(response.content.decode())))
    titles = [row[1] for row in rows[1:]]
    assert "Alpha target" in titles
    assert "Beta ignored" not in titles


def test_deleted_cases_never_export(admin_user, case_factory, client):
    case = case_factory(admin_user, title="Deleted record")
    case.is_deleted = True
    case.save(update_fields=["is_deleted"])
    client.force_login(admin_user)
    response = client.get(reverse("cases:export_csv"))
    assert b"Deleted record" not in response.content


def test_summary_csv_export(researcher, case_factory, client):
    case_factory(researcher, title="Summary case")
    client.force_login(researcher)
    response = client.get(reverse("dashboard:export_summary_csv"))
    assert response.status_code == 200
    assert b"Overview" in response.content
    assert AuditLog.objects.filter(action="EXPORT_CSV", target_type="dashboard_summary").exists()

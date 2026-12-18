"""Audit Phase 3: input fuzzing for search, filters and forms.

Long strings, unicode, control bytes, HTML/SQL meta-characters, negative and
huge numbers, invalid dates — every one must produce a graceful response
(200 with the input ignored, or a clean form re-render), never an unhandled
500. Cases marked ``regression`` reproduce live defects found during the
audit and must stay green after the fixes.
"""
import pytest
from django.urls import reverse

from cases.models import ResearchCase

pytestmark = pytest.mark.django_db

FUZZ_STRINGS = [
    "A" * 5000,
    "ü" * 300,
    "你好\U0001f600emoji" * 10,
    "\x00\x01\x02binary",
    "<script>alert(1)</script>",
    "'; DROP TABLE cases_researchcase;--",
    '" OR "1"="1',
    "${jndi:ldap://evil}",
    "%s%s%s%n",
    "\\' OR 1=1 --",
    "-1",
    "0",
    "NaN",
    "1e999",
    "-" * 500,
]


# ----------------------------------------------------------------------
# search / filter fuzz
# ----------------------------------------------------------------------
@pytest.mark.parametrize("payload", FUZZ_STRINGS)
def test_search_q_fuzz_never_500s(client, researcher, case_factory, payload):
    case_factory(researcher, title="Fuzz anchor case")
    client.force_login(researcher)
    response = client.get(reverse("cases:list") + "?q=" + payload.replace("\x00", ""))
    assert response.status_code == 200


@pytest.mark.parametrize("param,value", [
    ("year_from", "abc"),            # regression SA-008: ValueError → 500
    ("year_to", "abc"),              # regression SA-008
    ("year_from", "1" * 25),         # regression SA-008: bigint overflow → 500
    ("year_from", "-99999999999"),   # huge negative
    ("year_to", "1e999"),
    ("theme", "abc"),                # regression SA-008: pk overflow/misparse
    ("construct", "-" * 40),
    ("tag", "1" * 25),
    ("collection", "NaN"),
    ("var", "1" * 30),
    ("var_min", "abc"),              # regression SA-008: float parse crash
    ("var_max", "1e999"),
    ("status", "<script>"),
    ("age_group", "999"),
    ("var_value", "\x00bad"),
    ("page", "1" * 40),
    ("sort", "title;--DROP"),        # not whitelisted → ignored
])
def test_filter_params_fuzz_never_500s(client, researcher, case_factory, param, value):
    case_factory(researcher, record_year=2025)
    client.force_login(researcher)
    response = client.get(reverse("cases:list") + f"?{param}={value}")
    assert response.status_code == 200, f"{param}={value!r} crashed with {response.status_code}"


def test_workspace_case_param_fuzz(client, researcher, case_factory):
    case_factory(researcher)
    client.force_login(researcher)
    for value in ("abc", "1" * 30, "-" * 10, "0x10"):
        response = client.get(reverse("cases:list") + f"?case={value}")
        assert response.status_code == 200, f"case={value!r} → {response.status_code}"


def test_htmx_table_fuzz(client, researcher, case_factory):
    case_factory(researcher)
    client.force_login(researcher)
    response = client.get(reverse("cases:table") + "?q=" + "A" * 3000,
                          headers={"HX-Request": "true", "HX-Target": "middle-pane-content"})
    assert response.status_code == 200


def test_date_range_edges_still_filter(client, researcher, case_factory):
    inside = case_factory(researcher, record_year=2025, title="Inside range")
    case_factory(researcher, record_year=1995, title="Outside range")
    client.force_login(researcher)
    body = client.get(reverse("cases:list") + "?year_from=2025&year_to=2025").content.decode()
    assert "Inside range" in body
    assert "Outside range" not in body
    assert inside.record_year == 2025


# ----------------------------------------------------------------------
# form fuzz
# ----------------------------------------------------------------------
def _valid_case_payload(overrides=None):
    payload = {
        "title": "Fuzzed case title",
        "summary": "Synthetic summary without identifiers.",
        "age_group": ResearchCase.AgeGroup.G26_40,
        "record_month": "6",
        "record_year": "2025",
        "source_type": ResearchCase.SourceType.CLINICAL_INTERVIEW,
        "setting": ResearchCase.Setting.CLINICAL,
        "consent_status": ResearchCase.ConsentStatus.OBTAINED,
        "documentation_notes": "",
        "tags_text": "",
        "confirm_anonymity": "on",
    }
    payload.update(overrides or {})
    return payload


@pytest.mark.parametrize("field,value,expect_valid", [
    ("title", "A" * 5000, False),                    # max_length 200 enforced
    ("title", "<script>alert(1)</script>", True),    # stored but escaped on render
    ("summary", "x" * 100000, True),                 # TextField — accepted, no crash
    ("record_year", "99999999999999", False),        # max 2100
    ("record_year", "-5", False),                    # min 1990
    ("record_year", "abc", False),
    ("record_month", "13", False),
    ("record_month", "-1", False),
    ("age_group", "HACKED", False),
    ("tags_text", ", ".join(f"t{i}" for i in range(30)), False),  # > 20 tags
    ("tags_text", "=" * 61, False),                  # tag length > 60
    ("tags_text", "ü" * 61, False),
])
def test_case_form_fuzz(client, intern, field, value, expect_valid):
    client.force_login(intern)
    payload = _valid_case_payload({field: value})
    response = client.post(reverse("cases:create"), payload)
    if expect_valid:
        assert response.status_code == 302, f"{field}={value[:30]!r} should be accepted"
        expected_title = "Fuzzed case title" if field != "title" else value
        assert ResearchCase.objects.filter(title=expected_title).exists()
    else:
        assert response.status_code == 200, f"{field}={value[:30]!r} rejected, got {response.status_code}"


def test_null_byte_in_form_fields_is_handled(client, intern):
    client.force_login(intern)
    payload = _valid_case_payload({"title": "bad\x00title", "summary": "ok\x00summary"})
    response = client.post(reverse("cases:create"), payload)
    assert response.status_code in (200, 302)  # never 500
    if response.status_code == 302:
        assert not ResearchCase.objects.filter(title__contains="\x00").exists()


def test_double_submit_is_safe(client, intern, case_factory):
    case = case_factory(intern)
    client.force_login(intern)
    url = reverse("cases:submit", args=[case.pk])
    assert client.post(url).status_code in (200, 302)
    # second submit must be rejected gracefully, not crash
    assert client.post(url).status_code in (200, 302)
    case.refresh_from_db()
    assert case.status == ResearchCase.Status.SUBMITTED


def test_bulk_tag_fuzz(client, researcher, case_factory):
    case = case_factory(researcher)
    client.force_login(researcher)
    # 25-digit "pk" — regression: bigint overflow on PostgreSQL
    response = client.post(reverse("cases:bulk_tag"),
                           {"selected": "1" * 25 + f",{case.pk}", "tags_text": "fuzz-tag"})
    assert response.status_code in (200, 302)
    # junk tokens ignored
    response = client.post(reverse("cases:bulk_tag"),
                           {"selected": "abc,,; ,1e999", "tags_text": "fuzz-tag-2"})
    assert response.status_code in (200, 302)
    case.refresh_from_db()
    assert case.tags.count() <= 1


# ----------------------------------------------------------------------
# export size / pagination limits
# ----------------------------------------------------------------------
def test_export_size_is_bounded_and_complete(client, researcher, case_factory):
    for i in range(60):
        case_factory(researcher, title=f"Export probe {i}", record_year=2025)
    client.force_login(researcher)
    response = client.get(reverse("cases:export_csv"))
    assert response.status_code == 200
    rows = response.content.decode().strip().splitlines()
    assert len(rows) == 61  # header + 60 cases


def test_pagination_far_out_of_range(client, researcher, case_factory):
    case_factory(researcher, record_year=2025)
    client.force_login(researcher)
    assert client.get(reverse("cases:list") + "?page=99999").status_code == 200
    assert client.get(reverse("cases:list") + "?page=-5").status_code == 200

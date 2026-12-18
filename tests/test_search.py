"""Search by Case ID and keywords, plus the combined filter set.

These tests are backend-tolerant: on PostgreSQL the full-text + trigram
path runs; on sqlite the icontains fallback runs. Production always has
PostgreSQL.
"""
import pytest
from django.urls import reverse

from cases.services import build_case_queryset

pytestmark = pytest.mark.django_db


def test_search_by_case_id(researcher, case_factory):
    case = case_factory(researcher, title="Nothing matching here")
    qs, _ = build_case_queryset(researcher, {"q": case.case_id})
    assert [c.pk for c in qs] == [case.pk]


def test_search_by_keyword(researcher, case_factory):
    match = case_factory(researcher, title="Working memory drift during planning")
    case_factory(researcher, title="Unrelated record about sleep")
    qs, _ = build_case_queryset(researcher, {"q": "memory"})
    assert match.pk in [c.pk for c in qs]


def test_filter_by_theme(researcher, case_factory):
    from cases.models import Theme

    theme = Theme.objects.create(name="Decision Making")
    match = case_factory(researcher)
    match.themes.add(theme)
    other = case_factory(researcher)

    qs, _ = build_case_queryset(researcher, {"theme": str(theme.pk)})
    assert match.pk in [c.pk for c in qs]
    assert other.pk not in [c.pk for c in qs]


def test_filter_by_tag(researcher, case_factory):
    from cases.models import Tag

    tag = Tag.objects.create(name="pilot")
    match = case_factory(researcher)
    match.tags.add(tag)
    qs, _ = build_case_queryset(researcher, {"tag": str(tag.pk)})
    assert qs.count() == 1


def test_filter_by_variable_value(researcher, case_factory):
    from cases.models import CaseVariableValue, VariableDefinition

    var = VariableDefinition.objects.create(
        name="Group sessions", variable_type=VariableDefinition.VariableType.NUMBER
    )
    match = case_factory(researcher)
    CaseVariableValue.objects.create(case=match, definition=var, value_number=7)
    case_factory(researcher)

    qs, _ = build_case_queryset(researcher, {"var": str(var.pk), "var_min": "5"})
    assert qs.count() == 1


def test_date_range_filter(researcher, case_factory):
    case_factory(researcher, record_year=2023)
    case_factory(researcher, record_year=2025)
    qs, _ = build_case_queryset(researcher, {"year_from": "2024"})
    assert qs.count() == 1


def test_sort_whitelist(researcher, case_factory):
    case_factory(researcher, title="B record")
    case_factory(researcher, title="A record")
    qs, applied = build_case_queryset(researcher, {"sort": "title"})
    assert applied["sort"] == "title"
    assert [c.title for c in qs] == sorted(c.title for c in qs)
    _qs2, applied2 = build_case_queryset(researcher, {"sort": "password; DROP"})
    assert "sort" not in applied2  # rejected


def test_list_view_renders_search(researcher, client, case_factory):
    case_factory(researcher, title="Attention regulation case")
    client.force_login(researcher)
    response = client.get(reverse("cases:list"), {"q": "attention"})
    assert response.status_code == 200
    assert b"Attention regulation case" in response.content


def test_htmx_middle_partial(researcher, client, case_factory):
    case_factory(researcher)
    client.force_login(researcher)
    response = client.get(reverse("cases:list"), {"q": "record"},
                          HTTP_HX_REQUEST="true", HTTP_HX_TARGET="middle-pane-content")
    assert response.status_code == 200
    assert b"<html" not in response.content.lower()  # partial, not the full shell

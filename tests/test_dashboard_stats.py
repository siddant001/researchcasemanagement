"""Phase 4: dashboard statistics edge cases — 0, 1 and many values, empty
aggregations, category/boolean variable breakdowns. Guards the division-by-
zero paths in describe_number_values and the scope handling of the dashboard.
"""
import pytest

from accounts.models import User
from cases.models import CaseVariableValue, ResearchCase, VariableDefinition
from dashboard.services import collect_dashboard_stats, describe_number_values
from tests.conftest import make_user

pytestmark = pytest.mark.django_db


def test_describe_number_values_empty():
    stats = describe_number_values([])
    assert stats["count"] == 0
    assert stats["mean"] is None and stats["median"] is None
    assert stats["std_dev"] is None and stats["min"] is None


def test_describe_number_values_single_value():
    stats = describe_number_values([7.5])
    assert stats["count"] == 1
    assert stats["mean"] == 7.5
    assert stats["median"] == 7.5
    assert stats["std_dev"] == 0.0  # guarded — stdev needs >= 2 values


def test_describe_number_values_many():
    stats = describe_number_values([1.0, 2.0, 3.0, 4.0])
    assert stats["count"] == 4
    assert stats["mean"] == 2.5
    assert stats["median"] == 2.5
    assert stats["min"] == 1.0 and stats["max"] == 4.0
    assert stats["std_dev"] is not None and stats["std_dev"] > 0


def test_describe_number_values_ignores_none():
    stats = describe_number_values([None, 5.0, None])
    assert stats["count"] == 1


def test_collect_stats_on_empty_queryset(researcher):
    from cases.models import ResearchCase

    qs = ResearchCase.objects.none()
    stats = collect_dashboard_stats(qs)
    assert stats["total"] == 0
    assert stats["by_theme"] == [] and stats["by_construct"] == []
    assert stats["by_status"] == [] and stats["by_month"] == []


def test_collect_stats_variable_breakdown(researcher, case_factory):
    definition = VariableDefinition.objects.create(
        name="Session count", variable_type=VariableDefinition.VariableType.NUMBER
    )
    case = case_factory(researcher)
    CaseVariableValue.objects.create(case=case, definition=definition, value_number=3.0)
    other = case_factory(researcher)
    CaseVariableValue.objects.create(case=other, definition=definition, value_number=5.0)

    from cases.models import ResearchCase

    stats = collect_dashboard_stats(ResearchCase.objects.filter(is_deleted=False))
    variable = next(v for v in stats["variables"] if v["name"] == "Session count")
    assert variable["n_cases"] == 2
    assert variable["stats"]["count"] == 2
    assert variable["stats"]["mean"] == 4.0


def test_collect_stats_boolean_breakdown(researcher, case_factory):
    definition = VariableDefinition.objects.create(
        name="Consented again", variable_type=VariableDefinition.VariableType.BOOLEAN
    )
    case = case_factory(researcher)
    CaseVariableValue.objects.create(case=case, definition=definition, value_boolean=True)
    other = case_factory(researcher)
    CaseVariableValue.objects.create(case=other, definition=definition, value_boolean=False)

    from cases.models import ResearchCase

    stats = collect_dashboard_stats(ResearchCase.objects.filter(is_deleted=False))
    variable = next(v for v in stats["variables"] if v["name"] == "Consented again")
    assert variable["rows"] == [("Yes", 1), ("No", 1), ("Not recorded", 0)]

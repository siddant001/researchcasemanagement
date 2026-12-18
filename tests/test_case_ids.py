"""Case ID generation: format, sequence and uniqueness."""
from django.utils import timezone

from cases.models import CaseIDCounter, ResearchCase
from cases.services import allocate_case_id


def test_ids_are_sequential_and_unique(intern, case_factory):
    created = [case_factory(intern) for _ in range(40)]
    ids = [c.case_id for c in created]
    assert len(set(ids)) == 40
    year = timezone.localdate().year
    for i, case_id in enumerate(ids, start=1):
        assert case_id == f"TRC-{year}-{i:06d}"


def test_counter_increments(intern, case_factory):
    case_factory(intern)
    case_factory(intern)
    counter = CaseIDCounter.objects.get(year=timezone.localdate().year)
    assert counter.last_number == 2


def test_allocate_is_safe_after_counter_exists(intern):
    first = allocate_case_id(timezone.localdate().year)
    second = allocate_case_id(timezone.localdate().year)
    assert second != first
    assert ResearchCase.objects.count() == 0  # allocation alone creates no case

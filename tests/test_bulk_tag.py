"""Bulk tagging and saved searches."""
import pytest
from django.urls import reverse

from cases.models import SavedSearch, Tag

pytestmark = pytest.mark.django_db


def test_bulk_tag_creates_and_applies_tags(researcher, case_factory, client):
    a = case_factory(researcher)
    b = case_factory(researcher)
    client.force_login(researcher)
    response = client.post(
        reverse("cases:bulk_tag"), {"selected": f"{a.pk},{b.pk}", "tags_text": "pilot, phase-2"}
    )
    assert response.status_code == 302
    assert Tag.objects.filter(name="pilot").exists()
    assert set(a.tags.values_list("name", flat=True)) == {"pilot", "phase-2"}
    assert set(b.tags.values_list("name", flat=True)) == {"pilot", "phase-2"}


def test_bulk_tag_ignores_nonnumeric_ids(researcher, case_factory, client):
    case = case_factory(researcher)
    client.force_login(researcher)
    response = client.post(
        reverse("cases:bulk_tag"), {"selected": f"{case.pk},<script>", "tags_text": "safe"}
    )
    assert response.status_code == 302
    assert case.tags.count() == 1


def test_saved_search_create_and_reuse(researcher, client, case_factory):
    case_factory(researcher, title="Attention case")
    client.force_login(researcher)
    response = client.post(
        reverse("cases:saved_search_create"), {"name": "Attention review", "filters": "q=attention"}
    )
    assert response.status_code == 302
    search = SavedSearch.objects.get(name="Attention review")
    assert search.filters == {"q": "attention"}
    assert search.owner == researcher

    # The saved search link reproduces the filtered list.
    response = client.get(reverse("cases:list"), search.filters)
    assert b"Attention case" in response.content


def test_saved_search_is_per_user(intern, researcher, client):
    SavedSearch.objects.create(owner=researcher, name="Mine", filters={"q": "x"})
    client.force_login(intern)
    response = client.get(reverse("cases:list"))
    assert b"Mine" not in response.content


def test_saved_search_requires_filters(researcher, client):
    client.force_login(researcher)
    client.post(reverse("cases:saved_search_create"), {"name": "Empty", "filters": ""})
    assert not SavedSearch.objects.filter(name="Empty").exists()


def test_saved_search_delete(researcher, client):
    search = SavedSearch.objects.create(owner=researcher, name="Old", filters={})
    client.force_login(researcher)
    response = client.post(reverse("cases:saved_search_delete", args=[search.pk]))
    assert response.status_code == 302
    assert SavedSearch.objects.count() == 0


def test_other_user_cannot_delete_saved_search(researcher, intern, client):
    search = SavedSearch.objects.create(owner=researcher, name="Protected", filters={})
    client.force_login(intern)
    client.post(reverse("cases:saved_search_delete", args=[search.pk]))
    assert SavedSearch.objects.filter(pk=search.pk).exists()  # scoped to owner

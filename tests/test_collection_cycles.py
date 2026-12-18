"""SA-009 regression: collection parent/child cycles must be impossible to
create through the form, and a (hypothetically) cyclic tree must never hang
the subtree walk used by collection filtering."""
import pytest
from django.urls import reverse

from cases.forms import CollectionForm
from cases.models import Collection
from cases.services import _collection_with_descendants_ids, build_case_queryset

pytestmark = pytest.mark.django_db


def test_form_rejects_self_parent(client, researcher):
    root = Collection.objects.create(name="CycRoot", created_by=researcher)
    client.force_login(researcher)
    response = client.post(reverse("cases:collection_create"),
                           {"name": "CycChild", "parent": root.pk})
    assert response.status_code == 302  # created with a normal parent is fine

    form = CollectionForm(data={"name": "SelfParent", "parent": root.pk},
                          instance=root)
    assert not form.is_valid()
    assert "own parent" in str(form.errors)


def test_form_rejects_descendant_parent(client, researcher):
    root = Collection.objects.create(name="CycA", created_by=researcher)
    child = Collection.objects.create(name="CycB", parent=root, created_by=researcher)
    grandchild = Collection.objects.create(name="CycC", parent=child, created_by=researcher)

    # Root under its own grandchild would close the cycle A→B→C→A
    form = CollectionForm(data={"name": root.name, "parent": grandchild.pk}, instance=root)
    assert not form.is_valid()
    assert "own children" in str(form.errors)


def test_subtree_walk_terminates_on_cyclic_data(client, researcher, case_factory):
    """Even if a cycle reaches the database (e.g. via Django admin), the
    filter walk must terminate and not hang the request."""
    a = Collection.objects.create(name="CycWalkA", created_by=researcher)
    b = Collection.objects.create(name="CycWalkB", parent=a, created_by=researcher)
    # Force the cycle directly at the ORM level (bypassing the form):
    b.parent = a
    a.parent = b
    a.save()
    b.save()

    case = case_factory(researcher)
    case.collections.add(a)
    ids = _collection_with_descendants_ids(a)
    assert len(ids) == len(set(ids)) == 2  # terminates, no duplicates, no hang

    qs, _applied = build_case_queryset(researcher, {"collection": str(a.pk)})
    assert qs.count() == 1

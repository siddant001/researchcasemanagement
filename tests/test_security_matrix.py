"""Security dynamic tests (audit Phase 3): permission matrix for EVERY URL,
session lifecycle, redirect safety, method tampering, error pages, soft-delete
invisibility, dashboard scoping and query-count guards.

Roles: anonymous, intern, researcher, admin — every route must allow or deny
exactly as the permission matrix in accounts/models.py states.
"""
import threading

import pytest
from django.db import connection
from django.urls import reverse

from accounts.models import User
from cases.models import Note, ResearchCase

pytestmark = pytest.mark.django_db


# ----------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------
def _status(client, url, method="get", **kwargs):
    if method == "get":
        return client.get(url, **kwargs).status_code
    return client.post(url, **kwargs).status_code


def _hx(client, url, method="get", **kwargs):
    headers = {"HX-Request": "true", "HX-Target": "middle-pane-content"}
    merged = dict(kwargs)
    if method == "get":
        return client.get(url, headers=headers, **merged)
    return client.post(url, headers=headers, **merged)


# ----------------------------------------------------------------------
# 1. Full permission matrix — page views (GET)
# ----------------------------------------------------------------------
MATRIX_GET = [
    # (url builder, anon, intern, researcher, admin)
    ("cases:list", {}, 302, 200, 200, 200),
    ("cases:create", None, 302, 200, 200, 200),
    ("cases:taxonomy_home", None, 302, 403, 200, 200),
    ("dashboard:home", None, 302, 200, 200, 200),
    ("dashboard:report", None, 302, 200, 200, 200),
    ("accounts:user_list", None, 302, 403, 403, 200),
    ("cases:export_csv", None, 302, 403, 200, 200),
    ("cases:export_json", None, 302, 403, 200, 200),
    ("dashboard:export_summary_csv", None, 302, 403, 200, 200),
]


@pytest.mark.parametrize("url_name,kwargs,exp_anon,exp_intern,exp_researcher,exp_admin", MATRIX_GET)
def test_get_matrix(client, intern, researcher, admin_user, url_name, kwargs,
                   exp_anon, exp_intern, exp_researcher, exp_admin):
    url = reverse(url_name, args=kwargs)
    assert _status(client, url) == exp_anon, "anonymous"
    client.force_login(intern)
    assert _status(client, url) == exp_intern, "intern"
    client.logout()
    client.force_login(researcher)
    assert _status(client, url) == exp_researcher, "researcher"
    client.logout()
    client.force_login(admin_user)
    assert _status(client, url) == exp_admin, "admin"


def test_case_detail_visibility_matrix(client, intern, researcher, admin_user, case_factory):
    """IDOR check: an intern must not open another user's draft by ID."""
    own = case_factory(intern)
    foreign_draft = case_factory(researcher)  # researcher-authored DRAFT
    foreign_validated = case_factory(researcher, status=ResearchCase.Status.VALIDATED)

    url = lambda pk: reverse("cases:detail", args=[pk])  # noqa: E731

    # anonymous → login redirect
    assert _status(client, url(own.pk)) == 302

    # intern: own → 200, foreign draft → 404, foreign validated → 200
    client.force_login(intern)
    assert _status(client, url(own.pk), headers={"HX-Request": "true"}) == 200
    assert _status(client, url(foreign_draft.pk), headers={"HX-Request": "true"}) == 404
    assert _status(client, url(foreign_validated.pk), headers={"HX-Request": "true"}) == 200

    # researcher + admin see everything
    for user in (researcher, admin_user):
        client.logout()
        client.force_login(user)
        for pk in (own.pk, foreign_draft.pk, foreign_validated.pk):
            assert _status(client, url(pk), headers={"HX-Request": "true"}) == 200


def test_case_edit_visibility_matrix(client, intern, researcher, case_factory):
    own = case_factory(intern)
    foreign = case_factory(researcher)
    url = lambda pk: reverse("cases:edit", args=[pk])  # noqa: E731

    client.force_login(intern)
    assert _status(client, url(own.pk)) == 200
    assert _status(client, url(foreign.pk)) == 404  # intern cannot edit others' drafts

    client.logout()
    client.force_login(researcher)
    assert _status(client, url(own.pk)) == 200
    assert _status(client, url(foreign.pk)) == 200


def test_taxonomy_edit_matrix(client, intern, researcher, case_factory):
    from cases.models import Theme

    theme = Theme.objects.create(name="matrix-theme")
    url = reverse("cases:taxonomy_edit", args=["theme", theme.pk])
    client.force_login(intern)
    assert _status(client, url) == 403
    client.logout()
    client.force_login(researcher)
    assert _status(client, url) == 200


def test_admin_site_restricted(client, intern):
    response = client.get("/admin/")
    assert response.status_code == 302
    assert response["Location"].startswith("/admin/login")
    client.force_login(intern)  # is_staff is False → still cannot enter
    assert client.get("/admin/").status_code == 302


def test_health_is_public(client):
    assert client.get(reverse("health")).status_code == 200


def test_login_page_no_user_enumeration(client, intern):
    """Wrong user and wrong password produce identical generic messaging."""
    response_no_user = client.post(reverse("accounts:login"), {"username": "ghost", "password": "x"})
    body_no_user = response_no_user.content.decode()
    response_wrong_pass = client.post(
        reverse("accounts:login"), {"username": intern.username, "password": "wrong-pass"})
    body_wrong_pass = response_wrong_pass.content.decode()
    assert "Incorrect username or password" in body_no_user
    assert "Incorrect username or password" in body_wrong_pass
    assert "ghost" not in body_no_user


# ----------------------------------------------------------------------
# 2. Action endpoints (POST) — role + ownership enforcement
# ----------------------------------------------------------------------
def test_post_action_matrix(client, intern, researcher, admin_user, case_factory):
    case = case_factory(intern, status=ResearchCase.Status.SUBMITTED)
    submit_url = reverse("cases:submit", args=[case.pk])
    validate_url = reverse("cases:validate", args=[case.pk])
    delete_url = reverse("cases:delete", args=[case.pk])

    # anonymous POSTs → login redirect
    assert _status(client, submit_url, method="post") == 302
    assert _status(client, validate_url, method="post") == 302
    assert _status(client, delete_url, method="post") == 302

    # intern: may submit own case; may NOT validate or delete
    client.force_login(intern)
    assert _status(client, validate_url, method="post") == 403
    assert _status(client, delete_url, method="post") == 403

    # researcher: may validate; may NOT delete
    client.logout()
    client.force_login(researcher)
    assert _status(client, validate_url, method="post") in (200, 302)

    # admin: may delete (soft)
    client.logout()
    client.force_login(admin_user)
    response = client.post(delete_url)
    assert response.status_code in (302, 204)
    case.refresh_from_db()
    assert case.is_deleted is True


def test_intern_cannot_submit_foreign_draft(client, intern, researcher, case_factory):
    foreign = case_factory(researcher)
    client.force_login(intern)
    url = reverse("cases:submit", args=[foreign.pk])
    assert _status(client, url, method="post") == 404
    foreign.refresh_from_db()
    assert foreign.status == ResearchCase.Status.DRAFT


def test_note_delete_ownership(client, intern, researcher, admin_user, case_factory):
    other_intern = User.objects.create_user(username="other.intern", password="test-pass-12345")
    other_intern.role = User.Role.INTERN
    other_intern.save(update_fields=["role"])
    case = case_factory(intern)
    note = Note.objects.create(case=case, author=intern, body="intern note")
    foreign_note = Note.objects.create(case=case, author=other_intern, body="someone else's note")

    del_own = reverse("cases:note_delete", args=[case.pk, note.pk])
    del_foreign = reverse("cases:note_delete", args=[case.pk, foreign_note.pk])

    client.force_login(intern)
    assert _status(client, del_own, method="post") == 200
    assert _status(client, del_foreign, method="post") == 403  # intern: not author, not admin

    client.logout()
    client.force_login(researcher)  # researcher: not author, not admin → denied
    assert _status(client, del_foreign, method="post") == 403

    client.logout()
    client.force_login(admin_user)
    assert _status(client, del_foreign, method="post") == 200


def test_saved_search_scoped_to_owner(client, intern, researcher, case_factory):
    from cases.models import SavedSearch

    case_factory(intern)
    client.force_login(intern)
    client.post(reverse("cases:saved_search_create"),
                {"name": "mine", "filters": "status=DRAFT"})
    search = SavedSearch.objects.get(owner=intern, name="mine")

    client.logout()
    client.force_login(researcher)
    client.post(reverse("cases:saved_search_delete", args=[search.pk]))
    assert SavedSearch.objects.filter(pk=search.pk).exists(), "another user must not delete it"


def test_user_management_admin_only(client, intern, researcher, admin_user):
    create_url = reverse("accounts:user_create")
    edit_url = reverse("accounts:user_edit", args=[intern.pk])

    for url in (create_url, edit_url):
        assert _status(client, url) == 302  # anonymous
        client.force_login(intern)
        assert _status(client, url) == 403
        client.logout()
        client.force_login(researcher)
        assert _status(client, url) == 403
        client.logout()

    client.force_login(admin_user)
    assert _status(client, create_url) == 200
    assert _status(client, edit_url) == 200


def test_user_create_no_mass_assignment(client, admin_user, client_db=None):
    """Posting superuser-ish fields must not escalate privileges."""
    from django.test import Client

    c = Client()
    c.force_login(admin_user)
    response = c.post(reverse("accounts:user_create"), {
        "username": "hacker.try",
        "role": User.Role.INTERN,
        "password1": "Str0ng-Passphrase!",
        "password2": "Str0ng-Passphrase!",
        "is_superuser": "on",
        "is_staff": "on",
    })
    assert response.status_code == 302
    created = User.objects.get(username="hacker.try")
    assert created.is_superuser is False
    assert created.is_staff is False
    assert created.role == User.Role.INTERN


# ----------------------------------------------------------------------
# 3. HTTP method tampering
# ----------------------------------------------------------------------
def test_mutations_reject_get(client, intern, case_factory):
    """GET on POST-only endpoints must never execute the action.

    405 (method not allowed) or 403 (role gate runs first) are both correct
    denials — the mutation itself must not happen either way.
    """
    case = case_factory(intern)
    client.force_login(intern)
    with_pk = ["cases:submit", "cases:validate", "cases:delete", "cases:note_add"]
    no_pk = ["cases:collection_create", "cases:saved_search_create", "cases:bulk_tag"]
    for name in with_pk:
        response = client.get(reverse(name, args=[case.pk]))
        assert response.status_code in (403, 405), name
    for name in no_pk:
        response = client.get(reverse(name))
        assert response.status_code in (403, 405, 302), name
    assert client.get(reverse("accounts:logout")).status_code == 405
    assert client.post(reverse("health")).status_code == 405
    case.refresh_from_db()
    assert case.status == ResearchCase.Status.DRAFT  # submit never executed via GET


# ----------------------------------------------------------------------
# 4. Open-redirect safety on ?next=
# ----------------------------------------------------------------------
@pytest.mark.parametrize("next_url", [
    "https://evil.example.com/",
    "//evil.example.com/",
    "http://evil.example.com/",
    "/\\evil.example.com",
])
def test_login_next_is_same_host_only(client, intern, next_url):
    from django.test import Client

    c = Client()
    page = c.get(reverse("accounts:login") + f"?next={next_url}")
    token = page.cookies["csrftoken"].value
    response = c.post(reverse("accounts:login"),
                      {"username": intern.username, "password": "test-pass-12345",
                       "next": next_url, "csrfmiddlewaretoken": token},
                      HTTP_REFERER=reverse("accounts:login"))
    location = response.headers.get("Location", "")
    assert "evil.example.com" not in location
    assert location.startswith("/")


def test_logout_invalidates_session(client, intern):
    client.force_login(intern)
    session_key = client.cookies["sessionid"].value
    client.post(reverse("accounts:logout"))
    # replay the old session cookie
    client.cookies["sessionid"] = session_key
    response = client.get(reverse("cases:list"))
    assert response.status_code == 302
    assert "/accounts/login/" in response["Location"]


# ----------------------------------------------------------------------
# 5. Soft-delete invisibility everywhere
# ----------------------------------------------------------------------
def test_soft_deleted_case_hidden_everywhere(client, intern, researcher, admin_user, case_factory):
    case = case_factory(intern, title="Doomed case")
    detail_url = reverse("cases:detail", args=[case.pk])
    edit_url = reverse("cases:edit", args=[case.pk])
    submit_url = reverse("cases:submit", args=[case.pk])

    client.force_login(admin_user)
    delete_url = reverse("cases:delete", args=[case.pk])
    client.post(delete_url)
    case_pk_gone = not ResearchCase.objects.filter(pk=case.pk, is_deleted=False).exists()
    assert case_pk_gone

    client.logout()
    client.force_login(researcher)
    assert client.get(reverse("cases:list") + "?q=Doomed").content.decode().count("Doomed case") == 0
    assert _status(client, detail_url, headers={"HX-Request": "true"}) == 404
    assert _status(client, edit_url) == 404
    assert _status(client, submit_url, method="post") == 404
    assert "Doomed case" not in client.get(reverse("cases:export_csv")).content.decode()
    assert client.get(reverse("dashboard:home")).status_code == 200  # stats simply exclude it

    client.logout()
    client.force_login(intern)
    assert _status(client, detail_url, headers={"HX-Request": "true"}) == 404


# ----------------------------------------------------------------------
# 6. Dashboard / export scoping for interns (no hidden-record leakage)
# ----------------------------------------------------------------------
def test_intern_dashboard_counts_exclude_hidden_records(client, intern, researcher, case_factory):
    own = case_factory(intern)
    case_factory(researcher)  # hidden draft
    client.force_login(intern)
    body = client.get(reverse("dashboard:home")).content.decode()
    assert own.title.split()[0] in body or "Dashboard" in body  # page renders for the intern
    response = client.get(reverse("dashboard:home") + "?scope=all")
    assert response.status_code == 200
    # scope=all still applies visible_to — the hidden draft must not inflate totals:
    from django.test import RequestFactory

    from dashboard.views import _scoped_queryset

    request = RequestFactory().get("/dashboard/?scope=all")
    request.user = intern
    qs, _applied, _scope = _scoped_queryset(request)
    assert qs.count() == 1  # only the intern's own case


# ----------------------------------------------------------------------
# 7. CSV formula-injection guard and XSS escaping (stored)
# ----------------------------------------------------------------------
def test_csv_export_neutralises_formula_prefixes(client, researcher, case_factory):
    case_factory(researcher, title='=HYPERLINK("http://evil.example","x")', record_year=2025)
    client.force_login(researcher)
    csv_body = client.get(reverse("cases:export_csv")).content.decode()
    assert "'=HYPERLINK" in csv_body  # prefixed → not executable as a formula
    assert "\n=HYPERLINK" not in csv_body


def test_stored_html_is_escaped(client, intern, case_factory):
    case_factory(intern, title="<script>alert(1)</script>")
    client.force_login(intern)
    body = client.get(reverse("cases:list") + "?q=script").content.decode()
    assert "<script>alert(1)</script>" not in body
    assert "&lt;script&gt;" in body


def test_note_html_is_escaped(client, intern, case_factory):
    case = case_factory(intern)
    Note.objects.create(case=case, author=intern, body="<img src=x onerror=alert(1)>")
    client.force_login(intern)
    body = _hx(client, reverse("cases:detail", args=[case.pk])).content.decode()
    assert "<img src=x" not in body
    assert "&lt;img" in body


def test_sql_meta_in_search_is_inert(client, researcher, case_factory):
    case_factory(researcher, title="Benign synthetic title")
    client.force_login(researcher)
    response = client.get(reverse("cases:list") + "?q=" + "' OR 1=1 --")
    assert response.status_code == 200
    response = client.get(reverse("cases:list") + "?q=" + '"; DROP TABLE cases_researchcase;--')
    assert response.status_code == 200
    with connection.cursor() as cursor:
        cursor.execute("SELECT COUNT(*) FROM cases_researchcase")
        assert cursor.fetchone()[0] == 1  # table survived


# ----------------------------------------------------------------------
# 8. Case ID race safety (concurrent allocation never duplicates)
# ----------------------------------------------------------------------
def test_concurrent_case_id_allocation_is_unique():
    """8 threads x 5 allocations - every ID unique (PostgreSQL row-lock contract).

    Skipped on SQLite: it serialises writers with 'database table is locked'
    errors at the driver level, which is a backend limitation, not an app
    defect. The uniqueness property itself is covered sequentially in
    tests/test_case_ids.py; this test is the concurrency proof for production.
    """
    from cases.services import allocate_case_id

    if connection.vendor == "sqlite":
        pytest.skip("SQLite cannot host concurrent writers; run against PostgreSQL")

    results, errors = [], []
    barrier = threading.Barrier(8)

    def worker():
        try:
            barrier.wait()
            for _ in range(5):
                results.append(allocate_case_id(2099))
        except Exception as exc:  # pragma: no cover
            errors.append(exc)

    threads = [threading.Thread(target=worker) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert not errors
    assert len(results) == 40
    assert len(set(results)) == 40, "duplicate Case IDs allocated under concurrency"


# ----------------------------------------------------------------------
# 9. Error pages: no stack traces, correct codes
# ----------------------------------------------------------------------
def test_404_page_clean(client, researcher):
    client.force_login(researcher)
    response = client.get("/cases/99999999/detail/", headers={"HX-Request": "true"})
    assert response.status_code == 404
    assert b"Traceback" not in response.content


def test_403_page_clean(client, intern):
    client.force_login(intern)
    response = client.get(reverse("cases:taxonomy_home"))
    assert response.status_code == 403
    assert b"Traceback" not in response.content


def test_500_has_no_traceback(client, researcher, monkeypatch):
    """An exception inside the view must render a clean 500 — no stack trace."""
    from django.test import Client

    from cases.models import ResearchCase

    # force_login on the SAME client so the session middleware sees a valid session
    no_reraise = Client(raise_request_exception=False)
    no_reraise.force_login(researcher)

    def boom(*args, **kwargs):
        raise RuntimeError("synthetic database failure")

    monkeypatch.setattr(ResearchCase, "visible_to", classmethod(boom))
    try:
        response = no_reraise.get(reverse("cases:list"))
        assert response.status_code == 500
        assert b"Traceback" not in response.content
        assert b"RuntimeError" not in response.content
        assert b"synthetic database failure" not in response.content
    finally:
        monkeypatch.undo()


def test_health_reports_503_when_db_down(client, monkeypatch):
    from django.db import connection as db_connection

    def boom():
        raise RuntimeError("database unreachable")

    monkeypatch.setattr(db_connection, "cursor", boom)
    response = client.get(reverse("health"))
    assert response.status_code == 503


# ----------------------------------------------------------------------
# 10. Zero-record dashboard is safe (no division by zero / crashes)
# ----------------------------------------------------------------------
def test_empty_dashboard_and_report_render(client, researcher):
    client.force_login(researcher)
    assert client.get(reverse("dashboard:home")).status_code == 200
    assert client.get(reverse("dashboard:report")).status_code == 200
    assert client.get(reverse("dashboard:home") + "?scope=all").status_code == 200


# ----------------------------------------------------------------------
# 11. Query-count guards (N+1 canaries) — added with the SA-015 fix
# ----------------------------------------------------------------------


def test_case_list_query_count_is_flat(client, researcher, case_factory):
    """SA-015 regression canary: query count must not grow with case volume.

    Before the fix the workspace executed ~2 extra queries per rendered case
    (measured 17 → 57 between 3 and 23 cases). select_related/prefetch_related
    in build_case_queryset keeps it flat.
    """
    from django.test.utils import CaptureQueriesContext

    for i in range(3):
        case_factory(researcher, title=f"N+1 probe {i}")
    client.force_login(researcher)

    with CaptureQueriesContext(connection) as small:
        client.get(reverse("cases:list"))

    for i in range(20):
        case_factory(researcher, title=f"N+1 probe extra {i}")

    with CaptureQueriesContext(connection) as large:
        client.get(reverse("cases:list"))

    assert len(large) <= len(small) + 2, (
        f"case_list queries grew from {len(small)} to {len(large)} — N+1 regression?"
    )

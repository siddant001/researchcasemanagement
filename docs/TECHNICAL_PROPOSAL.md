# Technical proposal — stack justification and 14-day roadmap

Assignment: *Research Case Management & Intelligence Platform*, Thinkaastra Research Center
for Integrated Research Sciences, 14-day prototype. This document covers the day-one items:
proposed architecture (see ARCHITECTURE.md), database design (see ARCHITECTURE.md), dashboard
wireframe (see ARCHITECTURE.md), **stack justification**, and the **14-day roadmap**.

## 1. Stack justification

| Layer | Choice | Why this, and why not the alternative |
|---|---|---|
| Language/framework | **Python + Django 5.2 LTS** | The brief allows Django or Flask. Django ships an ORM, migrations, a session/auth/permission stack, CSRF protection and a templates engine in one coherent package — for a 14-day solo build that is weeks of work not re-implemented. LTS gives 3+ years of security fixes. Flask would need 6–10 extra libraries (SQLAlchemy, Alembic, Flask-Login, WTForms…) assembled by hand. |
| Database | **PostgreSQL** (not SQLite) | Required features are Postgres-native: full-text search (`websearch` syntax), `pg_trgm` trigram similarity for typo tolerance, GIN indexes. SQLite would silently drop the search quality. Postgres also matches the production host (Railway) so dev and prod behave the same — the brief explicitly allows SQLite locally, but one engine everywhere removes a whole class of "works locally, breaks on deploy" bugs. |
| UI | **Django templates + HTMX + Bootstrap 5** (not React/SPA) | The brief rules out a separate frontend and React. HTMX keeps every interaction server-rendered, so the permission system is enforced once, server-side, for every partial — there is no second API layer to protect. Bootstrap covers dropdowns/collapse without custom JS plumbing. Total custom JS in the app ≈ 250 lines. (Alpine.js was dropped in the responsive Phase 6 review: it shipped 45 KB on every page but nothing in the final UI used it.) |
| Dashboard | **Chart.js inside Django** (not Streamlit) | The brief suggests Streamlit "or an equivalent". Streamlit would mean a second app with its own auth and its own deployment — two logins, two permission systems, two things to keep alive. Embedding Chart.js in Django views gives one app, one login, role-aware dashboard counts and one deploy. |
| Search | **PostgreSQL FTS + pg_trgm** | Keyword search with `websearch` syntax plus trigram fallback for titles (typo tolerance) — no external search service (Elasticsearch/Meilisearch) needed for a 200–50,000-row prototype; indexes keep it fast. |
| Change history / audit | **django-simple-history + AuditLog model** | simple-history gives per-record row history (who changed what, shown in the UI); AuditLog records security-relevant events (logins, exports, validations, deletions, taxonomy changes) — the brief's confidentiality requirements demand both. |
| Login security | **django-axes** | Account lockout after 5 failures (per username+IP) — small library, big security win for an internal tool. |
| Static files / serving | **WhiteNoise + vendored assets** (no CDN) | The confidentiality rules forbid third-party services; Bootstrap/HTMX/Chart.js are vendored into the repo and served compressed by WhiteNoise. Works air-gapped, no external requests, CSP can be strict (`script-src 'self'`). |
| Tests | **pytest + pytest-django** | Better fixtures/parametrisation than Django's TestCase; the 65-test suite covers the permission matrix, ID generation, workflow, search, exports and injection guards. |
| Hosting | **Railway** (web + Postgres services) | One-click deploy from GitHub, `railway.json` as code (build/pre-deploy/start commands), managed Postgres with `DATABASE_URL`, `/health/` healthcheck, free tier sufficient for a prototype. |

## 2. 14-day roadmap (what was built, day by day)

| Day | Phase | Deliverable in this repo |
|---|---|---|
| 1 | **Phase 0 — design** | `docs/ARCHITECTURE.md` (Mermaid architecture + ER + wireframe), `docs/TECHNICAL_PROPOSAL.md`, schema review |
| 2–3 | **Phase 1 — skeleton** | Django project, custom user model with roles, login + lockout, Railway deploy of the empty app (`railway.json`, `/health/`) |
| 4–5 | **Phase 2 — registration** | `ResearchCase` model (anonymised fields), `CaseIDCounter` + `allocate_case_id` (transaction + row lock), case form with dynamic variable fields, anonymity warning flow |
| 6–7 | **Phase 3 — classification + workflow** | Themes/constructs/tags/collections (nested), variables + values, bulk tagging, Draft→Submitted→Validated/Returned, `ValidationRecord`, edit-reopens rule |
| 8–9 | **Phase 4 — three-pane UI + search** | Zotero-style workspace shell, HTMX partials (table + detail), filters, FTS + trigram search, saved searches, collections tree |
| 10–11 | **Phase 5 — dashboard + exports** | Aggregation service, Chart.js views, scope toggle (validated default), CSV/JSON exports with formula-injection guard, print report |
| 12 | **Phase 6 — security review + tests** | CSP + security headers middleware, axes config, audit logging everywhere, soft-delete enforcement, 65-test suite green, `manage.py check --deploy` clean |
| 13–14 | **Phase 7 — documentation + demo** | README, this proposal, DEPLOYMENT.md (Railway + backups), USER_MANUAL.md, DEMO_SCRIPT.md, `seed_demo` (200 synthetic cases) |

## 3. Risks, ethics and honesty notes

- **Anonymity is a process, not a feature.** The email/phone heuristic in the case form is a
  reminder; it cannot guarantee anything. Documents say so explicitly (form help text, user
  manual, README).
- **Synthetic data only.** `seed_demo` generates obviously-marked fictional cases; no real
  psychological records were accessed for this project.
- **No automated judgement.** Dashboard statistics are descriptive only; every classification
  requires human validation by design (workflow + `ValidationRecord`).
- **What is not in v1:** file uploads, email notifications, REST API, role self-service, full
  text search over notes with ranking tuning, i18n. All are additive and none block the
  assignment objectives.
- **Tested vs assumed:** everything listed in README "Tests" was executed (65 passing tests);
  Railway deployment itself was not executed from this sandbox — DEPLOYMENT.md documents the
  exact steps and the `/health/` verification to run after the first deploy.

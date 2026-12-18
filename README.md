# Research Case Management & Intelligence Platform

A Zotero-inspired web application for organising, classifying, retrieving and analysing
**anonymised psychological research case records** — built for the Thinkaastra Research Center
for Integrated Research Sciences (internship project, 14-day prototype).

> Think "Zotero, but for anonymised research case records instead of papers": a three-pane
> workspace with a collections tree on the left, a sortable case table in the middle and the
> full record detail on the right. The workflow is borrowed from Zotero; the code, UI and
> branding are original, and the domain (case registration, validation workflow, research
> variables, descriptive dashboard) is specific to the centre's needs.

## Status

Working prototype with a 65-test automated suite (all passing) verified against the codebase
in this repository. Data in any demo deployment is 100% synthetic (see `seed_demo`).

## Feature map (internship assignment objectives)

| Assignment objective | Where it lives |
|---|---|
| Research case registration with unique Case IDs | `cases/services.py::allocate_case_id` — `TRC-YYYY-000001`, transaction + row-lock, concurrency-safe |
| Anonymised case information + standardised documentation fields | `cases/forms.py::CaseForm` (age bands only, month+year record date, no identifier fields, email/phone warning) |
| Research classification (themes, constructs, variables, nested collections, free tags, bulk tagging) | `cases/models.py`, `cases/views.py::bulk_tag`, `cases/views.py::taxonomy_*` |
| Validation workflow (Draft → Submitted → Validated / Returned with comment, human-validated records) | `ResearchCase.submit/validate/return_for_revision/apply_edit_reopens`, `ValidationRecord` |
| Search and retrieval (Case ID + keywords, PostgreSQL FTS + pg_trgm typo tolerance, combined filters, saved searches) | `cases/services.py::build_case_queryset` |
| Research intelligence dashboard (counts by theme/construct/status/month, frequency tables, descriptive stats, CSV/JSON export, print report) | `dashboard/` |
| User management (intern / researcher / admin roles, no public sign-up) | `accounts/`, permission matrix in `User` model |

## Tech stack (as agreed — see docs/TECHNICAL_PROPOSAL.md for justification)

- Python 3.12, Django 5.2 LTS, PostgreSQL (full-text search + `pg_trgm`)
- Server-rendered Django templates + HTMX + Bootstrap 5 (Alpine.js removed in Phase 6 — nothing used it, 45 KB saved on every page)
- Chart.js inside Django — one app, one login, one permission system
- Gunicorn + WhiteNoise (JS/CSS served from the app itself — no CDN, no third-party calls)
- django-simple-history (per-record change history), django-axes (login lockout)
- pytest + pytest-django; hosting: Railway (web service + PostgreSQL service)

## Quick start (local, PostgreSQL)

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 1. Vendor the front-end libraries once (pinned versions, SHA-256 verified;
#    Railway runs this automatically at build time — see scripts/download_vendor.py)
python scripts/download_vendor.py

# 2. Create the database (local PostgreSQL)
createdb rcm            # or: psql -c "CREATE DATABASE rcm;"
# optional demo superuser if pg_trgm needs privileges:
#   psql -c "ALTER USER myuser SUPERUSER;"

# 3. Configure
cp .env.example .env    # then edit SECRET_KEY / DATABASE_URL

# 4. Migrate (includes pg_trgm extension + trigram indexes on PostgreSQL)
python manage.py migrate

# 5. Demo data: 200 obviously-synthetic cases + one demo user per role
python manage.py seed_demo

# 6. Run
python manage.py runserver
```

Demo logins (passwords come from `DEMO_ADMIN_PASSWORD`, `DEMO_RESEARCHER_PASSWORD`,
`DEMO_INTERN_PASSWORD`; printed defaults when unset — demo only, never production):

| User | Role | Can |
|---|---|---|
| `demo.intern` | Intern | register/edit own drafts, view own + validated |
| `demo.researcher` | Researcher | everything above + validate/return, taxonomy, exports |
| `demo.admin` | Administrator | everything above + soft delete + user management |

## Quick start (disposable sqlite run)

For a quick look without PostgreSQL (search falls back to `icontains`; FTS/trigram run only
on PostgreSQL — the way it is deployed):

```bash
# DEBUG=True keeps the disposable sqlite workflow zero-config; any real
# deployment (DEBUG=False) requires SECRET_KEY in the environment.
DATABASE_URL=sqlite:///db.sqlite3 DEBUG=True python manage.py migrate
DATABASE_URL=sqlite:///db.sqlite3 DEBUG=True python manage.py seed_demo
DATABASE_URL=sqlite:///db.sqlite3 DEBUG=True python manage.py runserver
```

## Tests

```bash
pip install -r requirements.txt
DATABASE_URL=sqlite:///db.sqlite3 python -m pytest
```

170 tests cover: Case ID sequence/uniqueness, the role permission matrix (server-side), the
security regression suite (fuzzing, lockout, audit trail, SECRET_KEY hardening), the
validation workflow, anonymity warnings, search + every filter, exports (including CSV
formula-injection guard), soft delete, bulk tagging, saved searches and the health endpoint.
On a machine with PostgreSQL the same suite exercises the real FTS/trigram code path.

## Deployment

Railway-ready: `railway.json` runs `collectstatic` at build time, `migrate` as the pre-deploy
command, Gunicorn on `$PORT`, `/health/` healthcheck. Step-by-step instructions and database
backup/restore procedures: **docs/DEPLOYMENT.md**.

## Repository layout

```
config/        Django project (settings, urls, wsgi) — env-driven, prod-hardened
core/          Audit log, security-headers middleware, /health/
accounts/      Custom user model + roles, login, admin-only user management
cases/         ResearchCase + classification system, ID allocation, search, views, templates
dashboard/     Aggregations, Chart.js views, CSV/JSON exports, print report
templates/     Three-pane workspace and all other pages
static/        App CSS/JS + vendored Bootstrap/HTMX/Chart.js (served from the app)
tests/         pytest suite (65 tests)
docs/          Architecture, deployment, user manual, technical proposal, demo script
```

## Security and ethics notes

- Synthetic data only; every seeded record is marked "SYNTHETIC DEMO RECORD".
- No automated diagnosis, no risk prediction, no AI classification, no external AI/analytics
  calls — all JS and CSS served from the application itself.
- No identifier fields exist in the schema; free text is screened for email/phone patterns,
  but **this warning cannot guarantee anonymity** — human review stays mandatory.
- Every login, export, validation, deletion and taxonomy change is written to `AuditLog`.
- Deleting is soft-delete only, administrator-only.
- Secrets live in environment variables; `.env` is gitignored, `.env.example` is the template.
- Production hardening (verified with `manage.py check --deploy`): HSTS, HTTPS redirect,
  secure cookies, CSRF, CSP (`script-src 'self'`), strict ALLOWED_HOSTS, axes lockout.

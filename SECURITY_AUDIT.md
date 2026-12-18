# Security Audit — Research Case Management & Intelligence Platform

**Deployment:** https://researchcasemanagement-production.up.railway.app/ (Railway + PostgreSQL)
**Codebase:** `siddant001/researchcasemanagement` @ `e0fecec` at audit start; all fixes on `main` (see commit table below)
**Audit scope:** own app, own local copy, own Railway deployment only. Synthetic data only. No load/DoS testing against the live site. All tooling run locally; no code, data or secrets sent to any external service.
**Status: COMPLETE** (Phases 1–6). Raw tool evidence: `download/security-audit-evidence/`.

---

## 1. Summary and overall risk rating

**Residual risk after remediation: LOW.**

The platform was in strong shape when the audit started: zero automated High/Critical findings, a complete security-header set on the live site, hash-pinned vendored front-end assets, a tamper-evident read-only audit log, server-side permission enforcement on every endpoint, CSV formula-injection guards, and no secrets anywhere in git history. The audit's value was in the manual, dynamic and robustness layers — it found and fixed **8 real defects**, including a class of crafted-URL 500 crashes that worked on both SQLite and PostgreSQL, a login path that locked accounts after 3 attempts instead of the documented 5, an administrator self-demotion path that could leave the platform with zero admins, and a live-worker hang vector via collection cycles.

Every fix ships with a regression test; the suite grew from 65 to **184 tests, all passing**, and the full scan battery was re-run clean afterwards.

**Defence-in-depth verdicts (checked, found sound, kept):** XSS surface (no `|safe`/`mark_safe`, strict CSP `script-src 'self'`, `json_script` for chart data, autoescaping everywhere), CSRF (token via `hx-headers` from template context — safe even with an HttpOnly CSRF cookie; POST-only logout; axes-protected login), IDOR (all case actions funnel through `visible_to`; exports/dashboard/saved-searches/notes scoped per role), open redirects (Django `LoginView` same-host `next=` validation — probed with 4 payloads), HTTP-method tampering (POST-only mutations), mass assignment (no `is_superuser`/`is_staff` in forms — verified by test), user enumeration (identical error text — verified by test), soft-delete invisibility (list/search/detail/edit/export/dashboard — verified by test), audit logging of logins/logouts/exports/validations/deletions/role changes with no password material.

---

## 2. Findings table (final)

Severity: Critical / High / Medium / Low / Info. Status: FIXED (commit) / VERIFIED-OK / ACCEPTED-RISK.

| ID | Severity | Location | Description | Reproduce | Fix / outcome | Status |
| --- | --- | --- | --- | --- | --- | --- |
| SA-001 | **Medium** | `config/settings.py:16` | Hardcoded insecure fallback `SECRET_KEY`; a `DEBUG=False` deployment missing the env var booted silently with a publicly known key (sessions/CSRF forgeable). | `env -u SECRET_KEY DEBUG=False python manage.py check --deploy` → W009 (evidence `01b`) | settings now raise `ImproperlyConfigured` at boot; pytest uses a dedicated `config/test_settings.py` shim; README/DEPLOYMENT updated. `tests/test_settings_hardening.py` (4 subprocess tests) | **FIXED** `1ff7581` + `570d1c0` |
| SA-002 | Low | `requirements-dev.txt` | pytest 9.0.2 — PYSEC-2026-1845 (dev-only, not on Railway). | `pip-audit` (evidence `03b`) | Bumped to 9.2.0; `pip-audit` clean for runtime **and** dev environments. | **FIXED** `570d1c0` |
| SA-003 | Info | `requirements.txt` | Outdated-but-supported pins: Django 5.2.20 (LTS → Apr 2028), argon2-cffi 23.1.0, asgiref 3.13.0, dj-database-url 3.1.2. No known CVEs. | `pip list --outdated` (`03c`) | Track quarterly; no runtime bump during audit (risk > benefit). | ACCEPTED (documented) |
| SA-004 | Info | multiple | 49 ruff style findings + 1 mypy typing note; no security impact but noise hides real signals. | `ruff check` (`06`) | `pyproject.toml` ruff config (E/F/W/I/UP/C4/RUF/B/BLE, Django-choices ignore); tree fully clean; blind `except Exception` narrowed (SA-010). | **FIXED** `570d1c0` + `2eb2aa0`/`8dfb194`/`9e01666` |
| SA-005 | Info | `scripts/download_vendor.py` | Supply chain: vendor libs (Bootstrap 5.3.3, htmx 1.9.12, Chart.js 4.4.4) fetched at build time, pinned SHA-256 verified, no runtime CDN. htmx 1.x upstream-EOL. | Read `railway.json` + script | Keep; plan htmx 2.x migration someday. | VERIFIED-OK |
| SA-006 | Info | `core/middleware.py` | CSP `style-src 'self' 'unsafe-inline'` (needed by Chart.js canvas styles). `script-src 'self'` is the strong half and blocks all inline JS. | `curl -I` (`08`) | Accepted; revisit if Bootstrap/Chart usage changes. | ACCEPTED-RISK |
| SA-007 | **Medium** | `seed_demo.py:214-227` | Hardcoded fallback demo passwords incl. a `demo.admin` account. **Live probe (1 attempt each): all three accounts DENIED on production** — no default credentials exist today. But nothing prevented a future prod seeding from minting a known-password admin. | `09_live_credential_probe.txt`; locally: `DEBUG=False python manage.py seed_demo` | Command now refuses (CommandError) on `DEBUG=False` unless all `DEMO_*_PASSWORD` env vars set; DEBUG=True local workflows unchanged. `tests/test_seed_guard.py` (3 subprocess tests) | **FIXED** `8dfb194` + **VERIFIED** live |
| SA-008 | **Medium** | `cases/services.py`, `cases/views.py` | Malformed GET/POST params crashed views → **HTTP 500**: `year_from=abc` (ValueError), 25-digit pk in `?theme=`/`?collection=`/`bulk_tag` (OverflowError/SQLAlchemy DataError), `var_min=abc`/`1e999`, `?case=abc`, NUL bytes in text params (fatal to PostgreSQL literals). Worked on SQLite **and** PostgreSQL. | `tests/test_fuzz.py` (8 crashing cases before fix) | `_safe_int` / `_safe_float` / `_clean_text` defensive parsing applied to every parameter; invalid values ignored; oversized ids → 404. 52-test fuzz suite added. | **FIXED** `2eb2aa0` + `8dfb194` |
| SA-009 | Low | `cases/services.py:_collection_with_descendants_ids`, `cases/forms.py` | Collection subtree walk had no visited set — a parent/child cycle (creatable via unrestricted Django admin) would loop **forever, hanging the worker** on every collection-filter request. | ORM-level cycle → walk never returns | Visited-set in the walk + `CollectionForm.clean` rejects self/descendant parents. `tests/test_collection_cycles.py` (3 tests, incl. cyclic-data walk). | **FIXED** `8dfb194` |
| SA-010 | Low | `accounts/views.py:519`, hygiene | Dead `_safe_next()` helper (LoginView already validates `next=`); blind `except Exception` in taxonomy delete. | `ruff`/read | Removed dead code; catch narrowed to `(ProtectedError, IntegrityError, ValueError)`. | **FIXED** `1ff7581` + `2eb2aa0` |
| SA-011 | **Medium** | `accounts/views.py` (old `custom_login`) | Every failed login POST called `authenticate()` **twice** (once for the audit, once in the auth form) → django-axes counted 2 failures per attempt and **locked accounts on the 3rd real try**, contradicting the documented 5; plus double password-hash work. Lockouts bypassed the view and were never audited. | `tests/test_login_audit.py` (failed before fix) | Failures audited from `LoginView.form_invalid` (one authenticate per POST — lockout now exactly on the documented 5th attempt, HTTP 429); axes `user_locked_out` signal writes `LOGIN_LOCKED` audit rows; passwords never logged (asserted). 6 regression tests. | **FIXED** `1ff7581` + `570d1c0` |
| SA-012 | **Medium** | `accounts/views.py:user_edit` | An administrator could demote or **deactivate themselves** from the edit form; with one admin that left zero administrators — unrecoverable without database access. (No mass-assignment issue: `is_superuser`/`is_staff` not form-reachable — verified.) | `tests/test_user_management.py` | Own role/active-status changes rejected with a clear message; profile + own-password edits (with session-hash update) still work; editing others unchanged. 5 regression tests. | **FIXED** `1ff7581` |
| SA-013 | Info | `core/models.py`, audit content | Audit trail reviewed: logins/failed logins/lockouts/exports/validations/deletions/taxonomy/user changes all recorded; detail fields hold ids, usernames, filter dicts — **no passwords, tokens, or case free-text beyond filter values**; UA truncated to 200; IP stored as GenericIPAddressField. | Read `core/audit.py` + grep of all `log_action` calls | VERIFIED-OK (SA-011 added the missing lockout rows). | VERIFIED-OK |
| SA-014 | Info | `templates/`, `static/js` | XSS/CSRF/CSP surface reviewed: no `|safe`/`mark_safe`/inline handlers; chart data via `json_script`; HTMX CSRF token delivered via `hx-headers` body attribute (not cookie JS access) — consistent with `CSRF_COOKIE_HTTPONLY=True`. Stored-XSS escaping asserted by tests. | `tests/test_security_matrix.py` | VERIFIED-OK | VERIFIED-OK |
| SA-015 | **Medium (perf)** | `cases/services.py:build_case_queryset` | **N+1 on the case list:** query count grew 17 → 57 between 3 and 23 cases (`created_by` + M2M evaluation per rendered row). Availability/performance defect under load, not data exposure. | `CaptureQueriesContext` measurements (§4) | `select_related(created_by, validated_by)` + `prefetch_related(themes, constructs, tags, collections)`; flat count now. Canary test: 3 vs 23 cases within +2 queries. | **FIXED** `8dfb194` |
| SA-016 | Low | error pages | Verified under DEBUG=False: 500 renders with **no traceback/content leak** (asserted by test), 403/404 clean, `/health/` degrades to 503 when the DB is down. Django default templates are used (no custom branded pages) — cosmetic, no security impact. | `tests/test_security_matrix.py` | VERIFIED-OK (custom templates optional polish, not done — no new features per audit rules). | VERIFIED-OK |

---

## 3. What was tested and what was NOT tested

### Tested
- **Automated (Phase 1):** `check --deploy` (3 env scenarios), bandit, pip-audit (runtime + dev), semgrep (`p/python` + `p/django`, sanity-verified with a planted XSS snippet), gitleaks (whole history), ruff, mypy, vendor-pin review, live security headers, TLS handshake/cert, live anonymous cookie flags, `/health/` payload, `npm audit` N/A (no Node project; SHA-256-pinned vendoring instead).
- **Manual review (Phase 2):** every view, form, template, HTMX partial, management command and settings file against the OWASP Top 10 categories listed in the brief (access control, authn, injection, XSS, CSRF, data exposure, misconfiguration, insecure design, logging, supply chain).
- **Dynamic (Phase 3, local):** full URL × role permission matrix incl. HTMX partials; IDOR probes; soft-delete invisibility; session invalidation after logout (cookie replay); open-redirect `next=` fuzz (4 payloads); HTTP-method tampering; saved-search/user-management scoping; mass-assignment; login enumeration; **5-attempt lockout behaviour**; CSV formula injection; stored-XSS escaping; SQL-meta inertness; **concurrent Case-ID allocation** (40 allocations, 8 threads — uniqueness holds; uniqueness test skips on SQLite by driver limitation, PG is the deployment backend); fuzzing (15 string payloads × search + 17 filter params + 11 form-field payloads + null bytes + double submit); export/pagination size limits; DB-unreachable (500 without traceback, `/health/` 503); empty-dashboard statistics.
- **Non-security bug hunt (Phase 4):** coverage 65→184 tests (81% line coverage overall; `accounts/views` 97%, `core` 94–100%, `cases/services` 88%, `dashboard/services` 48%→100% after the stats edge-case tests; remaining gaps are view boilerplate and the PG-only FTS branch); migrations fresh-install + reverse (`cases 0002` unapplies and re-applies cleanly); query-count N+1 canaries; date-range edges; Railway ops items below.

### NOT tested (with reasons)
- **No load/DoS testing on the live Railway deployment** (audit rule).
- **No destructive actions on the live deployment** — workflow mutations were exercised only on the local copy.
- **Authenticated live-session cookie flags** could not be observed (no credentials available for the deployed instance; `SESSION_COOKIE_SECURE/HTTPONLY` enforced in settings whenever `DEBUG=False`, which is the deployed configuration).
- **Railway dashboard items** (env-var presence, backup schedule, restore drill, log retention) require console access the audit does not have — see hardening checklist.
- **PostgreSQL-only code paths** (FTS/trigram search, `SELECT FOR UPDATE` under true concurrency) ran only as sqlite fallbacks locally; the concurrency test skips on SQLite by design and is the PG proof.
- **TLS scanning beyond the handshake** (cipher-suite enumeration, HSTS preload submission status) — Railway-terminated TLS; chain validity, TLS 1.3 and HSTS header verified.
- **DEBUG on a forced live error** — deliberately not triggered in production (a forced 500 on the live app is a destructive-ish action); covered by tests + settings review instead.

---

## 4. Commit trail on GitHub (fixes + regression tests)

Every finding was fixed with its own regression tests during the audit (developed locally as
one commit per finding); the GitHub mirror below groups the fixes into thematic commits —
the audit ran in a sandbox without direct `git push` credentials, so changes were mirrored
through the GitHub contents API with per-file SHA verification.

| GitHub commit | Findings | Content |
| --- | --- | --- |
| `570d1c0` | SA-002, SA-004 (config), SA-001 (test shim), SA-011 (wiring) | axes lockout signal → AuditLog; pytest settings shim (`config/test_settings.py`); ruff config; pytest 9.2.0; .gitignore |
| `1ff7581` | SA-001, SA-010, SA-011, SA-012 | SECRET_KEY fail-fast; dead helper removed; one authenticate per login attempt; admin self-edit guards |
| `2eb2aa0` | SA-008, SA-010 | view-side safe parameter parsing (`?case=`, pks, bulk-tag ids); narrowed taxonomy catch; zip strict |
| `8dfb194` | SA-007, SA-008, SA-009, SA-015 | `_safe_int`/`_safe_float`/`_clean_text` service parsers; collection cycle guards; seed_demo prod guard; N+1 prefetch |
| `9e01666` | SA-004, SA-001/007 docs | dashboard/script lint hygiene; README sqlite quick-start DEBUG=True; DEPLOYMENT troubleshooting |
| `33147a0` | tests | regression suites: SA-011 login/lockout, SA-012 user management, SA-009 cycles, SA-001 settings, SA-007 seed, dashboard stats |
| `d7f6dbc` | tests | permission-matrix suite (39) + fuzz suite (52) incl. the eight SA-008 crash regressions |
| *(this commit)* | — | docs: SECURITY_AUDIT.md (this file) |

**Final verification battery (run after the last fix):** pytest **184 passed, 1 skipped** (sqlite concurrency skip) · bandit unchanged-accepted · `pip-audit` clean on runtime **and** dev requirements · semgrep **0 findings / 0 errors** · migrations fresh+reverse OK · ruff clean · gitleaks clean (unchanged history scanned once).

---

## 5. Pre-launch checklist

- [x] `check --deploy` clean with production env (now enforced by boot-time fail-fast)
- [x] No secrets in git history (gitleaks, 19 commits)
- [x] Runtime + dev dependencies CVE-free (pip-audit)
- [x] Security headers complete and strong on live (CSP/HSTS/nosniff/DENY/referrer/permissions/COOP)
- [x] TLS 1.3, valid auto-managed certificate
- [x] `/health/` minimal payload; degrades to 503 without DB
- [x] Demo credentials absent from live deployment (live probe: all DENIED) **and** prod seeding now guarded
- [x] OWASP manual review of every view/form/template/command (SA-013/014 verdicts)
- [x] Permission matrix + fuzz + lockout + session tests green (184 tests)
- [x] SECRET_KEY fail-fast (deploy fails loudly if misconfigured) — **owner action remains:** confirm `SECRET_KEY` present in Railway variables (it evidently is, since the live app runs, but keep it in the rotation drill)
- [ ] Railway database backup schedule verified + one restore drill performed (owner, console access)
- [ ] Dependabot enabled on the repo (owner, 2 clicks)

## 6. Railway hardening checklist

- [x] `DEBUG` defaults False; SSL redirect + HSTS + secure cookies enforced when DEBUG=False
- [x] Pre-deploy `migrate --noinput`; healthcheck `/health/` wired (120 s timeout); restart on-failure ×10
- [x] Gunicorn 2 workers behind Railway proxy with `SECURE_PROXY_SSL_HEADER`
- [x] Wrong-Host requests serve nothing (probed: no content for foreign Host header)
- [ ] Confirm env vars in dashboard: `SECRET_KEY`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `DATABASE_URL` (leave `DEMO_*_PASSWORD` unset unless demo users are wanted)
- [ ] Enable automatic backups on the PostgreSQL service; store one off-platform dump; rehearse `pg_restore` (commands already documented in `docs/DEPLOYMENT.md`)
- [ ] Review Railway deploy logs once after this push (the SA-001 fail-fast should NOT appear; if it does, set `SECRET_KEY`)

## 7. Ongoing practices (recommended)

1. **Dependabot** on the repo + monthly `pip-audit` in CI — catches SA-002/SA-003 drift.
2. **Quarterly secret rotation:** rotate `SECRET_KEY` and any `DEMO_*_PASSWORD` from the Railway dashboard; re-run `python manage.py check --deploy`.
3. **Backup + restore drill** monthly on Railway PostgreSQL; keep one dump off-platform.
4. **Audit-log review:** skim `core_auditlog` monthly (Django admin, read-only) for unexpected `LOGIN_LOCKED`, `EXPORT_*`, or `USER_MANAGE` entries.
5. **Re-run this audit's Phase 1 battery** after every dependency bump — commands and outputs archived in `download/security-audit-evidence/`.
6. **Future hardening (optional, not required):** htmx 2.x migration (SA-005), branded 400/403/404/500 templates (SA-016), consider dropping `'unsafe-inline'` from `style-src` if Chart.js usage changes (SA-006).

---

*Evidence: `download/security-audit-evidence/` — 01/01b check --deploy, 02 bandit (app-scoped), 03/03b/03c pip-audit + outdated, 04 semgrep JSON, 05 gitleaks, 06 ruff, 07 mypy, 08 live headers, 09 live credential probe. Audit performed entirely locally; no load testing; no secrets printed or committed.*

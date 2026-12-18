# Deployment guide — Railway (one web service + one PostgreSQL service)

## 0. Prerequisites

- This repository on GitHub.
- A Railway account (railway.app) — the free/trial tier is enough for the prototype.

## 1. Create the project

1. railway.app → **New Project** → **Deploy from GitHub repo** → pick
   `siddant001/researchcasemanagement`.
2. Railway detects Python via Nixpacks (`.python-version` pins 3.12) and reads
   `railway.json`:
   - build: `python scripts/download_vendor.py && python manage.py collectstatic --noinput`
   - pre-deploy: `python manage.py migrate --noinput`
   - start: `gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers 2 --timeout 60`
   - healthcheck: `/health/`

## 2. Add PostgreSQL

1. In the same project: **New** → **Database** → **PostgreSQL**.
2. Open the PostgreSQL service → **Connect** tab → copy the `DATABASE_URL` value.
3. Open the **web service** → **Variables** and add (see `.env.example` for the full list):

| Variable | Value |
|---|---|
| `DATABASE_URL` | the copied Postgres URL (Railway injects a reference variable `{{Postgres.DATABASE_URL}}` you can use instead) |
| `SECRET_KEY` | a long random string (`python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"`) |
| `ALLOWED_HOSTS` | your Railway domain, e.g. `researchcasemanagement-production.up.railway.app` |
| `CSRF_TRUSTED_ORIGINS` | `https://researchcasemanagement-production.up.railway.app` |
| `DEMO_ADMIN_PASSWORD` / `DEMO_RESEARCHER_PASSWORD` / `DEMO_INTERN_PASSWORD` | set real values if you will run `seed_demo` on the server |
| `AXES_ENABLED` | `True` (login lockout on) |

4. **Settings → Networking → Generate Domain** to get a public URL. The first deploy runs
   migrations automatically (pre-deploy command); the `pg_trgm` extension and trigram GIN
   indexes are created by migration `cases/0002_postgres_search_infrastructure` — Railway's
   managed Postgres user has the required privileges.

## 3. Seed demo data (optional, demo only)

Railway service → **Deployments → latest → … (menu) → Run Command** (or use `railway run`
from the CLI with `railway link`):

```bash
python manage.py seed_demo            # 200 synthetic cases + demo users
python manage.py createsuperuser     # your own admin account (recommended)
```

Then **delete or disable the demo accounts before any real use** — demo passwords are not
safe for production.

## 4. Verify the deployment

- `GET /health/` → `{"status": "ok", "database": "ok"}` (also used by the Railway healthcheck).
- Log in with your admin account → Workspace, Dashboard, Taxonomy, Users all reachable.
- Run one export as a researcher/admin and confirm an `EXPORT_CSV` row appears in
  Django admin → Audit log entries.

## 5. Backups (database)

### One-off manual backup (railway CLI)

```bash
npm i -g @railway/cli
railway login
railway link            # pick the project + service
railway run bash -c 'pg_dump "$DATABASE_URL" --no-owner --format=custom -f backup_$(date +%F).dump'
```

`backup_YYYY-MM-DD.dump` lands in your local directory. Keep copies outside Railway.

### Restore

```bash
railway run bash -c 'pg_restore --clean --if-exists --dbname "$DATABASE_URL" backup_2026-12-21.dump'
```

### Scheduled dumps

Railway does not run cron jobs natively. Two practical options:

1. **GitHub Actions cron** — a workflow that runs once a day, installs `@railway/cli` and
   performs the `pg_dump` above, uploading the file to a private storage (e.g. S3/R2) with
   restricted credentials stored as Actions secrets.
2. **Volume + cron service** — add a small service in the same project that runs `pg_dump`
   on a schedule and writes to an attached Railway volume.

Either way, verify restores on a scratch database at least once before relying on them.

## 6. Environment parity checklist (production)

`manage.py check --deploy` passes with zero warnings when:

- `DEBUG=False` (default)
- `SECRET_KEY` set from the environment
- `ALLOWED_HOSTS` set to the real domain (no wildcard)
- HTTPS enabled by Railway → `SECURE_SSL_REDIRECT`, HSTS (1 year, preload), secure cookies,
  CSRF cookie secure, CSP headers, `X-Frame-Options: DENY` all activate automatically.

## 7. Troubleshooting

| Symptom | Likely cause / fix |
|---|---|
| Deploy fails at `collectstatic` | missing env vars — `SECRET_KEY` is REQUIRED when DEBUG=False — the app now refuses to boot without it (check deploy logs for the ImproperlyConfigured message); static errors show a missing file reference |
| `health/` returns 503 | `DATABASE_URL` wrong or Postgres service not running in the same project |
| Extension error on migrate | run `CREATE EXTENSION IF NOT EXISTS pg_trgm;` manually via `railway run psql "$DATABASE_URL"` |
| Login always blocked | axes lockout — unlock via Django admin (Access attempts) or `AXES_ENABLED=False` temporarily |
| 400 Bad Request on first visit | `ALLOWED_HOSTS`/`CSRF_TRUSTED_ORIGINS` missing your domain |

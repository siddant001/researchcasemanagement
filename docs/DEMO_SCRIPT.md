# Demo script — 5-minute walkthrough

Use `seed_demo` data (200 synthetic cases, demo users in each role). Open the site, log in as
each role in sequence. Every step below is safe to show on screen — all data is marked
synthetic.

## 0. Before the demo

```bash
# On the deployed site (or locally):
python manage.py seed_demo      # prints the demo passwords it created
```

Have three browser tabs (or one, re-logging in): demo.intern, demo.researcher, demo.admin.

## 1. The workspace (as intern) — 90s

1. Log in as `demo.intern`. Point at the three panes: collections tree, case table, details.
2. Search `attention` — show instant results and the theme chips in rows.
3. Click a case → the right pane loads the detail: fields, classification chips, variables,
   notes, validation history, change history.
4. Click **+ New Case** — emphasise the form has NO name/contact/address/DOB fields, age
   bands only, month+year record date. Mention the anonymity confirmation and that the check
   "cannot guarantee anonymity" (say it out loud — it is in the UI).
5. Save a quick draft → the platform assigns a sequential Case ID (`TRC-2026-0002xx`).

## 2. Classification and bulk actions — 45s

1. Still as intern (or researcher): edit the draft, tick two themes, pick constructs, type
   free tags, fill a variable, save.
2. In the table, tick 3 cases → the bulk bar appears → type `demo-tag` → Tag selected.
3. Click the left-pane theme link to filter by it; show counts next to themes/tags.

## 3. The validation workflow (as researcher) — 60s

1. Log out, log in as `demo.researcher` — note the role badge.
2. Open the case the intern submitted (status Submitted) → **Validate**. The status flips to
   Validated and the validation record ("Validated by demo.researcher …") appears.
3. Open another Submitted case → **Return…** with a comment ("please expand summary").
4. (Talk while showing) Editing a validated case automatically re-opens it as Submitted —
   re-validation is enforced by the workflow, not by discipline.
5. Open **Taxonomy**: show themes/constructs/variables; add a variable of type "Number"
   ("Sleep hours (self-reported)") live.

## 4. Dashboard and exports — 60s

1. Click **Dashboard**. Default scope: **validated only** — say why (reporting integrity).
2. Walk through: stat cards, charts by theme/construct/status/month, the frequency tables,
   and one number-variable table with count/mean/median/mode/std-dev/min/max.
3. Toggle "All visible records" — counts move; toggle back.
4. Click **Export summary CSV** (researcher-only action) and open it — mention the CSV
   formula-injection guard.
5. Click **Print report** — print-friendly summary opens.

## 5. Security story (as admin) — 45s

1. Log in as `demo.admin` → **Users**: show role management, no public sign-up.
2. Open any case → **Delete** → confirm → the case vanishes from lists/exports/dashboard —
   explain soft delete (recoverable in DB, deleted_by/deleted_at recorded).
3. Django admin (/admin/) → **Audit log entries**: show LOGIN, EXPORT_CSV, CASE_VALIDATE,
   CASE_DELETE rows — "every security-relevant action is recorded".
4. Close with the ethics slide points: synthetic data only; no automated diagnosis or
   prediction; human validation is mandatory by design; no external AI/analytics calls.

## Q&A ammunition

- **How are Case IDs unique under concurrency?** `SELECT … FOR UPDATE` on a per-year counter
  row inside a transaction + atomic `F()` increment + UNIQUE constraint backstop.
- **Where are permissions enforced?** Server-side on every view/partial/queryset — templates
  only hide buttons; 65 tests cover the matrix.
- **How does search tolerate typos?** PostgreSQL trigram similarity fallback on titles after
  full-text ranking.
- **What if someone enters an email by mistake?** The save is blocked until the text is
  cleaned or the author explicitly confirms anonymisation; the UI and docs state the check's
  limits.
- **Backup/restore?** `railway run pg_dump` procedure in docs/DEPLOYMENT.md.

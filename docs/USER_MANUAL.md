# User manual — Research Case Management & Intelligence Platform

This manual explains the platform the way each person actually uses it. The interface is a
single workspace (three panes, like Zotero): **left** = collections/themes/constructs/tags and
saved searches, **middle** = the case table with search and filters, **right** = the details of
the selected case. Panes stack on small screens.

---

## 1. Signing in

- There is **no public sign-up**. An administrator creates your account and assigns your role:
  Intern, Researcher or Administrator.
- After 5 failed sign-in attempts the account is locked for 1 hour (brute-force protection).
- The user menu (top right) shows your role badge and the logout button.

What your role allows:

| Action | Intern | Researcher | Admin |
|---|---|---|---|
| Register and edit **own** drafts | yes | yes | yes |
| View cases | own + validated | all | all |
| Validate or return a submitted case | no | yes | yes |
| Manage themes, constructs, variables, collections | no | yes | yes |
| Export CSV / JSON | no | yes | yes |
| Delete a case (soft delete) | no | no | yes |
| Manage users | no | no | yes |

---

## 2. Registering a case (everyone)

1. Click **+ New Case** (top bar).
2. Fill in a **descriptive, anonymised title** (e.g. "Attention regulation during classroom
   transitions") and the **summary**. Never enter names, contact details, addresses or exact
   dates of birth — those fields do not exist in the system.
3. Choose the **age band** (bands only: 0–4 … 61+), **record month + year**, **source type**,
   **documentation setting** and **consent status**; add optional documentation notes.
4. Classify: tick one or more **research themes**, select **psychological constructs**,
   optionally a **collection**, and type comma-separated **free tags** (new tags are created
   automatically).
5. Fill any **research variables** defined by your researchers (category / number / yes-no).
6. If your free text looks like it contains an email address or a phone number, the platform
   blocks the save and asks you to remove it — or to explicitly confirm the text is already
   anonymised. **This check is a reminder, not a guarantee**: final responsibility stays with
   the author.
7. Save. The system assigns a permanent **Research Case ID** (`TRC-2026-000001` style), the
   case starts as **Draft**, and the ID is shown at the top of the case.

## 3. The validation workflow (interns and researchers)

```
Draft ──submit──▶ Submitted ──researcher validates──▶ Validated
                        │
                        └──researcher returns (comment)──▶ Returned ──resubmit──▶ Submitted
```

- **Intern**: open the case → *Submit for validation*.
- **Researcher/Admin**: open a Submitted case → **Validate** (records who validated and when)
  or **Return…** with a required comment. Returned cases appear back to their author.
- **Editing a Validated case automatically sets it back to Submitted** so a researcher can
  re-validate the change — the platform shows a warning before you save.
- Every validation decision is stored in the case's **validation history** (right pane).

## 4. Finding cases (everyone)

- **Search bar**: type keywords (title, summary, documentation notes) or a Case ID
  (`TRC-2026-000014` — partial IDs work too). On PostgreSQL the search understands quotation
  marks (`"attention regulation"`) and tolerates typos in titles.
- **Filters** (Filters button): status, age band, theme, construct, collection, year range,
  and variable-based filters (exact value for category/yes-no, min/max for numbers).
- **Left pane shortcuts**: click a theme, construct, tag or collection (includes its whole
  subtree) to filter instantly; counts show how many cases you can see.
- **Saved searches**: apply filters, type a name in the left pane box → Save. Re-run with one
  click; remove with the small ×.
- **Sorting**: click column headers (Case ID, Title, Status, Age band, Record date,
  Registered). Pagination is 25 cases per page.

## 5. Bulk tagging (researchers/admins)

Tick the checkboxes of several cases in the table (or *select all* on the page), type the tags
in the bar that appears above the table, and click **Tag selected**. Tags are added to every
selected case (missing tags are created).

## 6. Notes

In the right pane, add free-text notes under **Notes**. Notes are attributed to their author.
You can delete your own notes; administrators can delete any note.

## 7. Dashboard (everyone) and exports (researchers/admins)

- Open **Dashboard** from the top bar. Default scope is **validated records only** — the safe
  default for reporting. Toggle to *All visible records* to include drafts/submitted/returned
  cases you are allowed to see.
- You get: totals, records by status, charts by **theme, construct, status and month**,
  frequency tables for category and yes/no variables, and full descriptive statistics for
  number variables (**count, mean, median, mode, standard deviation, min, max**).
- **Export summary CSV** downloads all the aggregates; **Workspace exports** (top bar →
  Intelligence, or Dashboard page) offer the current case list as **CSV** and **JSON** with
  the filters you applied. CSV export is protected against spreadsheet formula injection.
- **Print report** opens a print-friendly descriptive summary (browser print dialog).

## 8. Taxonomy management (researchers/admins)

**Taxonomy** in the top bar manages the classification vocabulary:

- **Themes** and **constructs**: add/edit/delete; counts show current usage.
- **Variables**: add/edit/delete with type (Category with option list, Number, Yes/No) and an
  active flag. A variable that already has values cannot be deleted — deactivate it instead
  so historical records stay intact.
- **Collections**: create nested collections (a collection can have a parent); a case can
  belong to several collections.

## 9. User management (admins)

**Users** in the top bar: create accounts (username + role + password), edit role/name/
active flag, reset passwords. Disabling a user blocks sign-in without deleting their records.

## 10. Deleting records (admins)

The Delete button in the case detail performs a **soft delete**: the case disappears from all
lists, searches, dashboards and exports but stays in the database (with who/when recorded) so
it can be restored by an administrator if needed. Nothing is ever hard-deleted through the UI.

## 11. What this system deliberately does NOT do

- No automated diagnosis, suicide/risk prediction, or AI-based classification of any kind —
  the dashboard is purely descriptive and every classification needs human validation.
- No file uploads (single-version prototype) and no external AI/analytics services.
- It cannot guarantee anonymisation: the email/phone check helps, but review before saving.

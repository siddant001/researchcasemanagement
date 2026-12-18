# Responsive audit — Phase 1 (no code changes)

Date: 2026-12-17 · Scope: every template and page, per the responsive task brief.

## Method

1. **Static review** of all 16 templates, `static/css/app.css`, `static/js/app.js`, `static/js/charts.js`.
2. **Live sweep** against a locally running instance (embedded PostgreSQL, 200 seeded cases,
   logged in as `demo.admin`) using a headless Chromium at **10 viewport configurations**:
   360×780, 640×360 (360 landscape), 390×844, 844×390 (390 landscape), 768×1024, 1024×768
   (768 landscape), 1024×768, 1366×768, 1920×1080, 2560×1440.
   Each page was checked for: horizontal page overflow (`document.scrollWidth > innerWidth`),
   individual elements extending past the viewport, and console errors.
3. **Screenshots** captured at 360p / 768p / 1024 / 2560 (workspace) and 390p (dashboard).
4. **Baseline tests: 65/65 passed** before the audit; no code was changed during the audit.

Pages swept: workspace list, workspace with case detail, new case, edit case, dashboard,
print report, taxonomy, users. Console errors: **none** on any page at any width.

## Problem table

Severity: 🔴 breaks a task requirement or hides functionality · 🟠 degrades usability · 🟡 polish/preparation.

| # | Page(s) | Width(s) | Issue (verified how) | Proposed fix | Phase |
|---|---|---|---|---|---|
| 1 | **Every authenticated page** | **1024×768** (also 768-landscape=1024) | 🔴 Navbar overflows the viewport by 72 px (`navbar-collapse` w=759, doc 1096 vs 1024). The user dropdown ("demo.admin Administrator") is **clipped off-screen — logout unreachable**. Screenshot confirmed. | Content needs ~1100 px but `navbar-expand-lg` expands at 992. Hide brand text below 1200, move "Intelligence" into the nav menu, switch breakpoint to `navbar-expand-xl`, and allow the actions group to shrink. | 3 |
| 2 | Every page with the bulk bar (workspace) | **All widths** | 🔴 Bulk-tag bar shows "**0 selected**" permanently even when nothing is selected (screenshots at 360p/768p/1024/2560). Cause: `.d-flex` (`display:flex !important`) overrides the HTML `hidden` attribute. | Add `[hidden] { display: none !important; }` to app.css, or have app.js toggle a class instead of the attribute. One-line fix. | 2 |
| 3 | Workspace, case table | 360 / 390 (portrait) | 🔴 The main case list scrolls **horizontally inside its card** (table 551 px in a 360 px viewport; case IDs wrap onto 3 lines). Brief explicitly forbids horizontal scroll for the main list on phones. | <768 px: replace table rows with stacked cards (Case ID, title, status; rest behind "more"). | 4 |
| 4 | Workspace, whole layout | <992 px | 🔴 Panes stack in a fixed order (list → detail → collections): the detail of a tapped case is **a full page-scroll away**, there is no back button, no way to reach collections except scrolling past everything. Brief requires one-pane-at-a-time with back button + off-canvas drawer below 768. | Mobile one-pane navigation: list is home; detail opens full-screen with back; collections in off-canvas drawer; keep HTMX `hx-push-url` + browser back working. | 3 |
| 5 | Workspace | 768–1199 | 🟠 Brief wants collections as a collapsible drawer with list+detail side-by-side here. Currently: 768–991 fully stacked; 992–1199 three panes squeezed (middle pane ≈ 330 px at 1024 — columns cramped, titles cut). | New 768–1199 tier: drawer for left pane, list+detail remain side-by-side. | 3 |
| 6 | New case / Edit case | 360 / 390 (portrait) | 🔴 Page overflows (doc 394–409 vs 360/390). Offenders: the two **variable NUMBER inputs** render as bare ~202 px inputs (`forms.py:96` sets `attrs={"step": "any"}` but **no `form-control` class**, so Bootstrap `width:100%` never applies) inside `col-6`. | Add `form-control` to the dynamic var field widgets (front-end widget attrs only — no logic change) + `min-width: 0` safety. | 2 |
| 7 | Taxonomy | 360 / 390 (portrait) | 🔴 **Page-level** horizontal scroll, 109 px (doc 499 vs 390): the variables table (5 columns, `text-nowrap` action cell holding two buttons) has no `table-responsive` wrapper. | Wrap all taxonomy tables in `table-responsive`; on phones stack Edit/Delete buttons or move into a row footer. | 4 |
| 8 | Users | 360 / 390 (portrait) | 🔴 **Page-level** horizontal scroll, 138 px (doc 528 vs 390): 6-column user table, no wrapper. | `table-responsive` wrapper + hide/merge "Name" and "Last login" on phones. | 4 |
| 9 | All pages | 1366 / 1920 / **2560** | 🟠 No content width cap: the workspace grid stretches edge-to-edge (at 2560 the middle pane is ≈ 1900 px — unreadable line lengths; left/right panes float at the far edges). Screenshot confirmed. | Cap the workspace (e.g. `max-width: 1680px; margin-inline: auto`) and dashboard/report containers; widen side panes slightly ≥1920. | 2 |
| 10 | All pages (mobile browsers) | <1024 | 🟠 `100vh` used for `body` and `.pane` min-heights (`app.css:17,62`) — mobile browser toolbars cause jumps/clipping; brief mandates `100dvh`. | `min-height: 100dvh` with `100vh` fallback; panes sized to `dvh`-derived values. | 2 |
| 11 | iPhone notch / home bar | All mobile | 🟠 No `env(safe-area-inset-*)` anywhere; bottom UI (pagination, future bottom bar) can sit under the home indicator. | Safe-area padding on footer/topbar and any bottom-fixed UI; `viewport-fit=cover`. | 3 |
| 12 | Forms (new/edit case) | 360 / 390 | 🟠 No sticky Save button (long form — submit is far down); month/year selects in `col-3` ≈ 85 px wide are cramped; no `inputmode`/`autocomplete`/`input type` hints; two number inputs side-by-side force squinting. | Sticky action bar; single-column stacking <576; proper input types; month+year on one full-width row. | 4 |
| 13 | Filters panel (workspace) | 360 / 390 | 🟠 Works but cramped: 8 controls at `col-6`/`col-3`; "Year from/to" ≈ 80 px each. Brief wants a full-screen filter sheet on mobile. | <768: "Filters" button opens a bottom-sheet/full-screen sheet; inline panel stays ≥768. | 4 |
| 14 | Left pane items, chips, saved-search "×", tag "×", note delete | All widths (touch) | 🟠 Tap targets ≈ 24–28 px (`filter-list li` padding 3px 6px; `.chip` 2px 10px; `p-0` ×-buttons) — well under 44×44. | Enlarge hit areas via padding/pseudo-elements; keep visual size. | 5 |
| 15 | Search row | 360 | 🟡 Input group (search + Filters + Search) is tight; placeholder truncates to "Search b…"; three controls compete for 330 px. | Let the input group wrap or collapse Search into the return key on phones. | 4 |
| 16 | Dashboard frequency/variable tables | 360 / 390 | 🟡 Currently fits (sweep clean) but fragile with long theme/variable names — no `table-responsive`. | Add wrappers to dashboard card tables. | 4 |
| 17 | Detail pane variables table | <992 | 🟡 Stacks full-width; 2 columns so it fits, but no wrapper for safety. | Add `table-responsive`. | 4 |
| 18 | All pages (motion/colour) | All | 🟡 No `prefers-reduced-motion` handling (HTMX fade, Bootstrap transitions run regardless); no `prefers-color-scheme` support (light theme only — acceptable per brief "if simple"). | Reduced-motion media query zeroing transitions; optional dark scheme later. | 2 |

## Things that are already fine (verified, not assumed)

- `<meta name="viewport" content="width=device-width, initial-scale=1">` present in `base.html`.
- **No page-level horizontal overflow** on login, dashboard, report, workspace at ≥768, 360-landscape, 390-landscape.
- **Chart.js loads only on the dashboard page** (`extra_js` block) and renders correctly at 390 px (all four canvases 324×260, `maintainAspectRatio:false`, capped by `max-height:260px`), with `aria-label` + `role="img"` on every canvas.
- Dashboard grid already gives 1 column on phones, and 2-up stat cards; header buttons wrap.
- Print stylesheet exists (topbar/footer/buttons hidden, `break-inside: avoid`).
- Form labels always visible; errors render next to fields; Bootstrap `form-control`/`form-select` are 16 px so iOS won't zoom (except finding #6 inputs).
- Nav collapses to a working hamburger below 992 px (verified at 360/390/768 portrait).
- The case table already hides secondary columns progressively (`d-lg-none` / `d-xl-none`) on smaller screens.
- No console errors anywhere; no CDNs; everything self-served.

## Performance notes gathered for Phase 6 (not acted on)

- Alpine.js (45 KB) loads on every page but only registers one trivial component (`filterPanel`) that nothing uses — candidate to drop or replace.
- Bootstrap JS bundle (81 KB) needed for collapse/dropdown/collapse-panels — keep.
- No compression/cache-header configuration verified in production settings yet (`STATICFILES_BACKEND` env is consulted; defaults to be checked in Phase 6).
- No PWA manifest; images: only inline SVG — no `loading="lazy"` needed; layout shift risk low except chart canvases.

## What I could NOT verify (honesty list)

- **Real devices**: no iPhone/Android/real tablet — Safari iOS behaviour (safe-area, 100vh quirks, zoom-on-focus) is inferred from code, not measured.
- **Firefox / Edge / real Safari desktop**: sweep used headless Chromium only.
- **Print output**: print CSS reviewed statically; no paper/PDF render check yet (Phase 7).
- **Lighthouse scores**: not run in Phase 1 (Phase 7 task).
- **HTMX browser-back behaviour** on mobile one-pane flow: can't exist before Phase 3 implements it.
- **Landscape on real phones with dynamic toolbars**: emulated sizes only (640×360, 844×390).

## Sweep evidence (condensed)

`doc` = document.scrollWidth, `w` = viewport width. Overflow flagged when `doc > w`.

| Viewport | workspace | detail | newcase | dashboard | report | taxonomy | users | edit |
|---|---|---|---|---|---|---|---|---|
| 360p | ok* | ok* | **394>360** | ok | ok | **499>360** | **528>360** | **394>360** |
| 360l (640) | ok | ok | ok | ok | ok | ok | ok | ok |
| 390p | ok* | ok* | **409>390** | ok | ok | **499>390** | **528>390** | **409>390** |
| 390l (844) | ok | ok | ok | ok | ok | ok | ok | ok |
| 768p | ok | ok | ok | ok | ok | ok | ok | ok |
| 768l (1024) | **1096>1024** | **1096>1024** | **1096>1024** | **1096>1024** | **1096>1024** | **1096>1024** | **1096>1024** | **1096>1024** |
| 1024 | **1096>1024** | **1096>1024** | **1096>1024** | **1096>1024** | **1096>1024** | **1096>1024** | **1096>1024** | **1096>1024** |
| 1366 | ok | ok | ok | ok | ok | ok | ok | ok |
| 1920 | ok | ok | ok | ok | ok | ok | ok | ok |
| 2560 | ok (no cap) | ok | ok | ok | ok | ok | ok | ok |

\* "ok" = no *page* overflow, but the case table scrolls horizontally *inside* its card (finding #3).

---

# Phase 2 — quick fixes (COMPLETED 2026-12-17)

Findings #2, #6, #9, #10 and the reduced-motion half of #18 are fixed. Baseline tests re-run
after the changes: **65/65 passed**. All fixes verified live (headless Chromium against the
seeded local instance, logged in as `demo.admin`) as described below. `prefers-color-scheme`
dark support stays deferred (brief: only "if simple").

## What changed

| Fix | File(s) | Change |
|---|---|---|
| #2 bulk bar "0 selected" | `static/css/app.css` | Added global `[hidden] { display: none !important; }` so the HTML `hidden` attribute beats Bootstrap's `.d-flex { display:flex !important; }`. No JS change — `app.js` already toggles the attribute. |
| #6 variable field overflow | `cases/forms.py` | Dynamic var fields now carry Bootstrap classes: NUMBER → `form-control` (kept `step="any"`), CATEGORY/BOOLEAN selects → `form-select`. Widget attrs only, no logic change. Plus a CSS safety rule `min-width: 0` for form controls inside grid columns. |
| #9 no width cap | `static/css/app.css` | `.workspace` and `.dashboard-page` capped at `max-width: 1680px; margin-inline: auto`. New ≥1920 tier widens side panes to `280px / 1fr / 460px`. (Print report already capped by Bootstrap `.container`.) |
| #10 100vh jumps | `static/css/app.css` | `body.app-shell` and `.pane` now declare `100dvh`-based min-heights after the `100vh` fallback. |
| #18 reduced motion | `static/css/app.css` | `@media (prefers-reduced-motion: reduce)` zeroes transitions/animations globally (standard 0.01ms pattern). |

## Live verification evidence

| Check | Viewport | Before | After |
|---|---|---|---|
| Workspace bulk bar with 0 selected | 1366×768 | visible "0 selected" bar | `display: none`, `hidden=true`; toggles to `flex`/count updates when a row is selected, back to `none` on unselect |
| New case page overflow | 360×780 | doc 394 > 360 | doc 360, no overflow; all 4 var fields carry `form-control`/`form-select` |
| Edit case page overflow | 360×780 | doc 394 > 360 | doc 360, no overflow |
| Workspace width | 2560×1440 | grid stretched edge-to-edge (middle ≈ 1900 px) | workspace exactly 1680 px, centered (left=440, symmetric), columns `280px 900px 460px`, middle pane 900 px |
| Dashboard width | 2560×1440 | full-bleed | `.dashboard-page` 1680 px, centered, no overflow |
| dvh rules present | — | — | both `body` and `.pane` rules found in computed stylesheet; desktop computed values unchanged (1440 px / 1290 px) |
| reduced-motion rule present | — | — | `@media (prefers-reduced-motion: reduce)` found in stylesheet |
| Console errors | 360 + 2560 | — | none |

Intentionally **not** fixed yet (later phases, unchanged): #1 navbar at 1024 (Phase 3),
#3 mobile case cards + #7/#8 table wrappers (Phase 4), #4/#5 mobile one-pane flow (Phase 3),
#11–#17 (Phase 3–5). At 360 the taxonomy/users tables still overflow as documented —
their Phase 4 wrappers come later. (Phase 3 has since fixed #1/#4/#5/#11, Phase 4
#3/#7/#8/#12/#13/#15/#16/#17 — see the sections below.)

---

# Phase 3 — navbar tiers & workspace navigation (COMPLETED 2026-12-17)

Findings #1, #4, #5 and #11 are fixed. Tests re-run after the changes: **65/65 passed**.
All fixes verified live (headless Chromium against the seeded local instance, 200 cases,
logged in as `demo.admin`) as described below.

## What changed

| Fix | File(s) | Change |
|---|---|---|
| #1 navbar at 1024 | `templates/base.html`, `static/css/app.css` | `navbar-expand-lg` → `navbar-expand-xl` (full menu only ≥1200; hamburger below, so 992–1199 can never overflow again). Brand text hidden below 1200 (`d-none d-xl-inline`). The standalone "Intelligence" button was removed — it pointed at the same URL as Dashboard (the user manual already treats them as one page) and it pushed the actions group past the viewport at 1024. `me-lg-2`/`mt-lg-0` became `me-xl-2`/`mt-xl-0` so spacing stays correct while the menu is collapsed. The actions group may now shrink: the user dropdown truncates with an ellipsis (max-width 240 px). |
| #4 mobile one-pane flow | `templates/cases/case_list.html`, `_case_table.html`, `_case_detail.html`, `static/css/app.css`, `static/js/app.js` | Below 768 the workspace shows one pane at a time, driven by a `has-detail` class on `#workspace` (also rendered server-side for deep links `/?case=pk`). The list is the home view; opening a case swaps the detail into the full-screen right pane (middle pane hidden), scrolls to top and shows a sticky "‹ Back to list" bar (visible <768 only). Case links now carry `hx-push-url="true"`, so HTMX caches the page and the **browser back button** (and the visible back button) restores the list from the history cache; the back button falls back to the list URL when the detail was reached by deep link. Collections/filters live in a Bootstrap off-canvas drawer (`#collections-drawer`) opened from a toolbar row; picking a link closes the drawer automatically. |
| #5 768–1199 tier | `static/css/app.css`, `templates/cases/case_list.html` | New tier: list + detail side-by-side (`minmax(0,1fr) minmax(320px,380px)`); the left pane is hidden and moved into the drawer; the toolbar row is visible below 1200 only (pure CSS). |
| #11 safe-area | `templates/base.html`, `static/css/app.css` | `viewport-fit=cover` added to the viewport meta; `env(safe-area-inset-top)` padding on the topbar; `env(safe-area-inset-bottom)` on the footer and the off-canvas body (drawer bottom padding). |
| latent bulk-bar bug | `static/js/app.js` | Found while implementing #4: bulk selection listeners were bound at page load, so the first HTMX swap of the table silently broke bulk tagging (stale element references). Listeners are now delegated on `document` and elements are re-queried per event. Verified working before and after a filter swap. |

## Live verification evidence

| Check | Viewport | Before | After |
|---|---|---|---|
| Navbar | 1024×768 | doc 1096 > 1024, logout clipped off-screen | doc 1024, no overflow; hamburger layout; opening the menu, logout sits inside the viewport (top 327, left 13) |
| Navbar | 1200×800 | overflowed at 1024 with expand-lg | full menu expanded, doc 1200, dropdown right edge 1188 ≤ 1200 |
| Navbar | 1366×768 | Intelligence button duplicated Dashboard | merged into the menu; no overflow, dropdown right edge 1354 |
| Two-pane tier | 1024×768 | three squeezed panes (middle ≈ 330 px) | columns `614px 380px`, left pane hidden, toolbar visible |
| Two-pane tier | 768×1024 | fully stacked panes | columns `358px 380px` side-by-side |
| Drawer | 768×1024 | — | opens at 400 px (88vw cap keeps it inside 360 px phones), 33 links, inside viewport; picking a theme closes it and filters the list (`?theme=1`) |
| Mobile flow | 360×780 | detail a full page-scroll away, no back button | initial: list only (right pane `display:none`); after tapping a case: full-screen detail, `has-detail` set, back bar present, `scrollY=0`, URL `/cases/200/detail/`; the visible back button restores the list at `/`; **the browser back button also restores the list** |
| Deep link | 360×780 | — | `/?case=1` renders straight into the detail view with the back bar |
| Bulk bar | 1366×768 | listeners lost after the first HTMX swap | count updates before **and after** a filter swap (delegation fix) |
| Overflow sweep | 360/390/768/1024/1200/1366/2560 × 7 pages | — | no page-level overflow anywhere; taxonomy (499) and users (528) still overflow at 360/390 — documented Phase 4 findings #7/#8 |
| Console errors | all steps | — | none |

## Intentionally not fixed yet (Phase 5+)

#14 touch targets (left-pane filter rows, chips, ×-buttons — Phase 5).
`prefers-color-scheme` dark stays deferred (brief: only "if simple"). Performance
follow-ups (Alpine 45 KB, cache headers) and Lighthouse/print verification are Phase 6/7.

---

# Phase 4 — tables, cards & forms (COMPLETED 2026-12-18)

Findings #3, #7, #8, #12, #13, #15, #16 and #17 are fixed. Tests re-run after the changes:
**65/65 passed**. All fixes verified live (headless Chromium against the seeded local
instance, logged in as `demo.admin`) — **45/45 sweep checks passed**, no page-level
overflow at 360/390/768/1366, no console errors. Code commit: `13b51a5`.

## What changed

| Fix | File(s) | Change |
|---|---|---|
| #3 mobile case cards | `static/css/app.css` | Below 768 the case table renders as stacked cards — pure CSS over the same markup so HTMX swaps keep working: `thead` hidden, each `tbody` row becomes a grid card (checkbox · Case ID · status badge on line 1, full-width wrapped title on line 2, age band + record date with `::before` "Age band:"/"Record date:" labels on line 3). `display:block !important` beats Bootstrap's `d-none` for the two meta cells, so the brief's "no horizontal scroll for the main list on phones" holds. |
| #7 taxonomy overflow | `templates/cases/taxonomy_home.html`, `static/css/app.css` | All three taxonomy tables wrapped in `table-responsive` (the variables table had none — doc 499 > 390). Below 576 Edit/Delete stack vertically inside the action cell (`.cell-actions .btn` → `display:block`, delete form un-inlined with `!important` against Bootstrap `.d-inline`), shrinking the `text-nowrap` column that caused the overflow. |
| #8 users overflow | `templates/accounts/user_list.html`, `static/css/app.css` | User table wrapped in `table-responsive`; Name and Last login hidden below 768 (`d-none d-md-table-cell`), tighter cell padding below 576. Username/Role/Active/Edit now fit a 360 px phone (doc 528 → 360). |
| #12 sticky save bar | `templates/cases/case_form.html`, `static/css/app.css` | The actions row lives in `.form-actions`: sticky to the viewport bottom on the case form below 768 (with `env(safe-area-inset-bottom)` padding), buttons share the row equally; ≥768 it stays a normal block. On phones the age band and source take a full row, month + year share one row instead of four cramped `col-3` selects, and variable inputs stack `col-12 col-md-6 col-lg-3` instead of two-up squinting. |
| #13 mobile filter sheet | `templates/cases/_case_table.html`, `static/css/app.css`, `static/js/app.js` | Below 768 the filters panel opens as a fixed full-screen bottom sheet (`position:fixed; bottom:0; height:calc(100dvh - 56px) !important` — `!important` beats the inline height Bootstrap sets mid-transition, so it opens at full height in one step) with a new header/close bar inside the panel; ≥768 the same markup stays the inline collapse panel and the bar is hidden. `app.js` starts the sheet closed on load and after every HTMX swap when arriving with active filters (`?status=…` deep links must not cover the list on phones). |
| #15 search row wrap | `static/css/app.css` | Below 576 the search input group wraps: icon + input on line one, Filters + Search share line two — nothing competes for 330 px and the placeholder is readable again. |
| #16 dashboard tables | `templates/dashboard/dashboard.html` | Frequency, variable and descriptive-statistics card tables all wrapped in `table-responsive` (5 wrappers) — they fit today but were one long theme name away from overflowing. |
| #17 detail variables table | `templates/cases/_case_detail.html` | The variables table in the detail pane got a `table-responsive` safety wrapper for long variable names below 992. |

## Live verification evidence (headless Chromium, 360×780 unless noted)

| Check | Before | After |
|---|---|---|
| Overflow sweep, 360/390 × workspace, taxonomy, users, new case, dashboard | taxonomy 499 > 390, users 528 > 390 (Phase 1); case table 551 px wide inside its card (#3) | doc = viewport on every page at both widths; card content scroll 316 ≤ 360 |
| #3 case list | table rows, IDs wrapping over 3 lines | `thead` `display:none`; rows render as grid cards (radius 10 px); age band + record date visible with uppercase `::before` labels |
| #13 filter sheet | inline collapse panel, 8 controls in cramped `col-6`/`col-3` | opens as a fixed bottom sheet (pos fixed, bottom 0, top 56 on a 780 px viewport), header bar visible, × closes it; `?status=DRAFT` deep link starts closed and still filters |
| #12 save bar | submit reachable only after scrolling the whole form | sticky at the viewport bottom mid-scroll (rect bottom 780 = viewport height); age band renders `col-12` |
| #8 users | 6 columns, doc 528 | Name/Last login `display:none`, doc 360 |
| #15 search row | three controls compete for 330 px | group wraps — Filters/Search buttons on the second line |
| Regression: Phase 3 flow | — | detail still opens full-screen with `has-detail` + back bar (doc 360); at 768 the list stays a real table with secondary columns hidden and filters stay inline (no sheet header); at 1366 table rows intact, themes column shown, form actions static |
| Console errors | — | none |

> Note: the local sweep depends on `scripts/download_vendor.py` (Bootstrap/HTMX/Alpine/Chart
> are pinned and fetched, not committed). Running the sweep without those assets 404s the
> vendor files and shows the pre-Phase-2 layout — re-run the script first. (Alpine was later
> removed in Phase 6; the remaining vendored files are Bootstrap CSS/JS, HTMX and Chart.js.)

---

# Phase 5 — touch targets (COMPLETED 2026-12-18)

Finding #14 is fixed. Tests re-run after the changes: **65/65 passed**. Final sweep:
**63/63 checks passed** (headless Chromium against the seeded local instance, 200 cases,
logged in as `demo.admin`), including real tap interactions on the enlarged targets.
CSS only — no markup or behaviour change, so no HTMX contract is touched.

## Approach

The audit asked for ≥44×44 px hit areas (Apple HIG / Material both use 44 px). Rules are
scoped to `@media (pointer: coarse)`: phones and tablets get the comfortable targets, while
mouse users keep the compact Zotero-style visuals **unchanged** (the primary pointer is
`fine`, so the block never applies on desktop). Rows/buttons grow into *real* 44 px boxes
instead of overlapping pseudo-element extensions — overlapping extended hit areas would
make taps ambiguous (e.g. a stacked list where one row's × steals taps meant for the next
row's link).

## What changed (`static/css/app.css`, one `@media (pointer: coarse)` block)

| Element | Before (measured) | After (measured, touch) |
|---|---|---|
| `.filter-list li` rows (themes / constructs / saved searches, incl. drawer) | ≈ 26×N px, link ≈ 20 px tall | row 290×44, link 240×44 (link fills the whole row: no vertical padding, `align-self: stretch`) |
| `.collection-tree a` (left pane + taxonomy) | ≈ 20 px tall | 129×44 |
| Tag-cloud chips (left pane, taxonomy) | ≈ 25 px tall | 122×44 (taxonomy chip with its × : 170×58) |
| Saved-search "×" | ≈ 13×21 px | 44×44 |
| Taxonomy tag "×" | ≈ 13×21 px | 44×44 |
| Note "delete" | ≈ 33×21 px | 46×44 |
| Left-pane quick-add / save buttons | ≈ 31 px tall | min-height 44 |

Bootstrap's `p-0` (an `!important` utility) keeps the ×-buttons' padding at zero, so the
glyph stays centered and the visual footprint grows only as far as the row can absorb it.

## Live verification evidence

| Check | Result |
|---|---|
| `matchMedia('(pointer: coarse)')` in the emulated touch context (Playwright `has_touch`+`is_mobile`) | `true` — rules active |
| All drawer targets ≥44×44 (row, link, tree link, chip, saved-search ×) | pass (sizes above) |
| Taxonomy tag ×, chip, collection link ≥44×44 | pass |
| Note delete ≥44×44 | pass |
| **Function, not just size**: tapping the first theme row in the drawer | drawer closes and list filters (`/?theme=1`, 25 rows) |
| **Function, not just size**: tapping the saved-search × (confirm dialog accepted) | row deleted (`before=1 after=0`) |
| Desktop regression (pointer:fine, 1366): filter row 27 px, chip 25 px | compact visuals unchanged |
| Console errors (touch + mouse contexts) | none |

No saved searches existed in the seed data, so the sweep creates one through the UI
(`/?status=DRAFT` → "Save current filters as…") before measuring, and deletes it through
the × at the end — the end state of the database is unchanged.

---

# Phase 6 — performance (COMPLETED 2026-12-18)

Two changes: **Alpine.js removed** (45,228 bytes raw / 16,314 bytes gzipped on every page,
registered one `filterPanel` component that nothing used) and **GZipMiddleware added** for
dynamic responses. WhiteNoise's `CompressedManifestStaticFilesStorage` — flagged as
"to be checked in Phase 6" by the Phase 1 audit — was **verified in production mode**: it
already served every static asset pre-compressed with year-long immutable cache headers.

## What changed

| Change | File(s) | Detail |
|---|---|---|
| Drop Alpine.js | `templates/base.html`, `static/js/app.js`, `scripts/download_vendor.py` | Script tag and the `alpine:init` component registration removed; the vendored file no longer pinned/downloaded. `filterPanel` had zero `x-data` users (grep-verified). Docs updated: README stack line, `docs/TECHNICAL_PROPOSAL.md` (UI + static rows), `docs/ARCHITECTURE.md` (mermaid + decision list). |
| GZip for dynamic responses | `config/settings.py` | `django.middleware.gzip.GZipMiddleware` right after `SecurityMiddleware`. WhiteNoise responses already carry `Content-Encoding` and are skipped — nothing is compressed twice (verified below). |
| — | `static/vendor/js/alpine-csp.min.js` | Deleted locally; not in git (vendor files are fetched by `download_vendor.py` at build time). |

## Production-mode verification (DEBUG=False, WhiteNoise manifest storage, gunicorn)

| Check | Result |
|---|---|
| Static asset URL is content-hashed | `/static/css/app.b5f4e42f5f6f.css` (manifest storage active) |
| Cache-Control on hashed assets | `max-age=315360000, public, immutable` + `Vary: Accept-Encoding` |
| app.css transfer | 18,730 raw → 5,685 gzipped (−70%) |
| Login page transfer | 3,645 raw → 1,484 gzipped (−59%), `Vary: Cookie, Accept-Encoding` |
| Workspace (authenticated, 200 cases) | 59,897 raw → 8,140 gzipped (−86%) |
| No double compression of static assets | WhiteNoise assets pass through GZipMiddleware unchanged (already `Content-Encoding: gzip`) |
| Vendor files served | bootstrap.bundle/htmx/chart → 200; `alpine-csp.min.js` → 404 (correctly gone) |
| Page HTML contains any Alpine reference | 0 (`alpine` grep over the decoded workspace HTML) |

## Page weight on the wire (from the Phase 7 Lighthouse runs, production mode)

| Page | Requests | Total transfer | HTML | JS | CSS |
|---|---|---|---|---|---|
| Login | 8 | 81.6 KB | 2.5 KB | 41.5 KB | 37.0 KB |
| Workspace (mobile 425) | 9 | 87.9 KB | 8.7 KB | 41.5 KB | 37.0 KB |
| Workspace (desktop 1350) | 8 | 87.9 KB | 8.8 KB | 41.5 KB | 37.0 KB |
| Dashboard (mobile 425) | 10 | 153.1 KB | 4.1 KB | 111.4 KB (Chart.js) | 37.0 KB |

Everything is defer'd (`bootstrap.bundle`, `htmx`, `app.js`, and Chart.js on the dashboard
only); there are no render-blocking scripts.

## Accepted trade-offs (documented, not fixed)

- **Render-blocking CSS** (Bootstrap 30.5 KB + app.css 6.5 KB on the wire): unavoidable for
  a server-rendered page without FOUC hacks; FCP stays at 1.1 s on throttled mobile.
- **app.css is not minified** (Lighthouse: 2.3 KB "wasted" on the 6.3 KB wire transfer —
  the unminified file gzips to the same size; adding a minifier to the build was judged
  not worth the complexity for a prototype).
- **Unused Bootstrap CSS/JS** (~half the bundle): purging Bootstrap fights maintenance;
  bundle stays 23.6 KB JS / 30.5 KB CSS on the wire.
- `CONN_MAX_AGE=60` persistent DB connections were already configured; no other backend
  changes were needed — every page renders in well under the Railway round-trip time
  (TBT 0–140 ms).

---

# Phase 7 — Lighthouse + print validation (COMPLETED 2026-12-18)

## Lighthouse

**Real Lighthouse 12.8.2** runs against the production-mode local server (gunicorn,
DEBUG off, WhiteNoise manifest storage) on headless Chromium (the Playwright build,
`CHROME_PATH`). Authenticated pages were audited by passing the session cookie with
`--extra-headers`. Reports: JSON + HTML for each run (kept out of the repo; numbers below).

Fixes applied during validation (all verified by re-running the suite):

| Fix | File(s) | Trigger |
|---|---|---|
| Brand link had no accessible name (SVG-only below 1200 px) | `templates/base.html` | `link-name` audit — a11y 95/91 |
| aria-label now contains the visible label text (2.5.3 Label-in-Name) | `templates/base.html` | `label-content-name-mismatch` on desktop |
| `<meta name="description">` added | `templates/base.html` | SEO `meta-description` |
| `.btn-outline-secondary` text darkened `#6c757d → #5c636a` (4.3:1 → 5.6:1 on the app background) | `static/css/app.css` | `color-contrast` on the toolbar/scope buttons |
| "manage" link in the Collections heading: 10.5 px → 12 px, blue darkened `#0d6efd → #0a58ca` (4.3:1 → 6.2:1) | `static/css/app.css` | `color-contrast` on desktop |
| All UI text ≥ 12 px: badges fixed at `0.75rem` (Bootstrap's `0.75em` ≈ 10 px inside dense panes), footer/heading/labels `0.72/0.7/0.66rem → 0.75rem` | `static/css/app.css` | `font-size` audit |

### Final scores (Lighthouse 12.8.2, throttled mobile / desktop presets)

| Run | Performance | Accessibility | Best practices | SEO |
|---|---|---|---|---|
| Login (mobile) | 100 | 100 | 100 | 60 |
| Workspace (mobile 425) | 100 | 100 | 100 | 60 |
| Dashboard (mobile 425) | 96–99 across 4 runs | 100 | 100 | 60 |
| Workspace (desktop 1350) | 100 | 100 | 100 | 60 |

Mobile metrics (median-ish across runs): FCP 1.1–1.4 s, LCP 1.4–2.1 s, TBT 0–140 ms,
CLS 0–0.006, Speed Index 1.1–1.4 s. Desktop: FCP 0.2–0.3 s, LCP 0.4 s, TBT 0, CLS 0.
Dashboard variance comes from the four Chart.js canvases under mobile CPU throttling.

### Remaining audit findings — accepted, with reasons

- **SEO 60**: the only failing audit is `is-crawlable` — the deliberate
  `<meta name="robots" content="noindex">` on an internal tool holding sensitive case
  records. Blocking crawlers is a requirement here, not a defect.
- `render-blocking-resources` / `unminified-css` / `unused-css-rules` — see the Phase 6
  trade-offs above.
- `forced-reflow-insight`, `network-dependency-tree-insight`, `render-blocking-insight` —
  Lighthouse 12 "insight" audits (informational); the reflow is Chart.js measuring its
  canvases once at startup.

## Print validation

Two levels, both against the report page (`/dashboard/report/?scope=validated`):

1. **Print-media emulation** (headless Chromium `emulate_media('print')`): `.topbar`,
   `.app-footer` and the button row (`.no-print`) are `display:none`; every
   `.report-section` and `.print-report .table` computes `break-inside: avoid`.
2. **Real A4 PDF** (`page.pdf()`, 12 mm margins, `print_background=False`) →
   5 pages, 55 KB, saved as evidence. Rendered to images and inspected page by page:
   - No topbar/footer/buttons on any page; the teal report header and "110" overview open page 1.
   - The long "Records by month" table (~31 rows) breaks once across pages 3→4 — unavoidable
     (taller than one page) — and Chromium **repeats the `thead` header row** on page 4.
   - Every other section keeps its heading and table together (no orphaned headings, no
     clipped rows); the closing disclaimer sits on the last page.
   - Grey table row borders print cleanly without `print_background`.

The generated PDF is kept as evidence: `download/print_report_A4.pdf` (this sandbox copy;
the report is reproducible via the Print button on the report page).

## What could still not be verified (honesty list, carried over)

- Real iPhone/Android/tablet: touch targets and safe-area behaviour are emulated
  (`pointer: coarse`, `viewport-fit=cover`), not measured on devices.
- Lighthouse ran against `127.0.0.1` — network latency is simulated by Lighthouse
  throttling, not a real Railway round-trip.
- Print check used Chromium's PDF engine; macOS Safari/HP printer drivers may paginate
  slightly differently (the CSS uses only `break-inside`, no exotic pagination).
- Firefox/Edge/real Safari: sweeps remain headless Chromium.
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

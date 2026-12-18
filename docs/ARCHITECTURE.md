# Architecture — Research Case Management & Intelligence Platform

Day-one deliverable: system architecture diagram, database design/schema, dashboard wireframe.
All diagrams are Mermaid and render on GitHub.

## 1. System architecture

```mermaid
flowchart TB
    subgraph Browser["Researcher's browser"]
        UI["Three-pane workspace<br/>HTMX + Bootstrap 5<br/>Chart.js (dashboard)"]
    end

    subgraph Railway["Railway project"]
        subgraph Web["Web service (Nixpacks build)"]
            G["Gunicorn<br/>0.0.0.0:$PORT"]
            subgraph Django["Django 5.2 LTS"]
                V["Views (server-side permission checks)"]
                S["Services<br/>ID allocation · search · exports"]
                M["Models + simple_history"]
                MW["Security middleware<br/>CSP · CSRF · axes · session"]
            end
            WN["WhiteNoise<br/>compressed static files"]
            T["templates/ (Django templates)"]
            ST["static/ (vendored JS/CSS, no CDN)"]
        end
        subgraph DB["PostgreSQL service"]
            PG[("PostgreSQL 15+<br/>FTS + pg_trgm indexes")]
        end
    end

    UI -->|"HTML over the wire (partials via HTMX)"| G
    G --> MW --> V --> S --> M --> PG
    G --> WN --> ST
    V --> T
```

Key decisions:

- **One process, one login, one permission system.** The dashboard is a Django view, not a
  separate Streamlit app — dashboard counts obey the same visibility rules as lists and exports.
- **All dynamic behaviour is server-rendered HTML swapped by HTMX**; Bootstrap handles small UI
  interactions (Alpine.js was removed in the responsive Phase 6 review — 45 KB on every page for a
  component nothing used). Chart.js receives server-computed aggregates as JSON
  (`json_script`) — no analytics leave the deployment.
- **PostgreSQL is required in production** for full-text search, `pg_trgm` typo tolerance and
  the trigram GIN indexes (created by migration `cases/0002`). On non-PostgreSQL backends the
  search code degrades to `icontains` so tests can run anywhere.

## 2. Database design

```mermaid
erDiagram
    USER ||--o{ RESEARCHCASE : "creates"
    USER ||--o{ VALIDATIONRECORD : "validates"
    USER ||--o{ NOTE : "writes"
    USER ||--o{ SAVEDSEARCH : "owns"
    USER ||--o{ COLLECTION : "creates"
    USER ||--o{ VARIABLEDEFINITION : "defines"

    RESEARCHCASE ||--o{ NOTE : "has"
    RESEARCHCASE ||--o{ VALIDATIONRECORD : "has"
    RESEARCHCASE ||--o{ CASEVARIABLEVALUE : "has"
    RESEARCHCASE ||--o{ HISTORICALRESEARCHCASE : "history rows"
    RESEARCHCASE }o--o{ THEME : "themes"
    RESEARCHCASE }o--o{ CONSTRUCT : "constructs"
    RESEARCHCASE }o--o{ TAG : "tags"
    RESEARCHCASE }o--o{ COLLECTION : "collections"

    VARIABLEDEFINITION ||--o{ CASEVARIABLEVALUE : "values"

    CASEIDCOUNTER {
        int year UK
        int last_number
    }

    RESEARCHCASE {
        string case_id UK "TRC-YYYY-000001"
        string title
        text summary
        string age_group "bands only"
        int record_year
        int record_month "1-12"
        string source_type
        string setting
        string consent_status
        text documentation_notes
        string status "DRAFT|SUBMITTED|VALIDATED|RETURNED"
        bool is_deleted "soft delete"
        datetime deleted_at
    }

    VARIABLEDEFINITION {
        string name UK
        string variable_type "CATEGORY|NUMBER|BOOLEAN"
        text category_choices "one per line"
        bool is_active
    }

    CASEVARIABLEVALUE {
        string value_category
        float value_number
        bool value_boolean
    }

    VALIDATIONRECORD {
        string decision "VALIDATED|RETURNED"
        text comment
        datetime created_at
    }

    SAVEDSEARCH {
        string name
        json filters
    }
```

Schema notes:

- **`CaseIDCounter(year, last_number)`** — one row per year. Allocation runs inside
  `transaction.atomic` with `SELECT … FOR UPDATE` plus an atomic `F()` increment; the
  `UNIQUE` constraint on `ResearchCase.case_id` is the final backstop. IDs are never reused.
- **`ResearchCase` has no identifier fields** — no name, contact, address or exact birth date.
  Age is a band; record date is month + year.
- **`ValidationRecord`** stores who validated (or returned) the case, when and with which
  comment — human validation of classifications is part of the record itself.
- **`AuditLog`** (in `core`) is append-only via the application; Django admin shows it
  read-only.
- **`simple_history`** keeps a full row history of every `ResearchCase` change (shown in the
  right pane, "Change history").
- Indexes: `status+is_deleted`, `age_group`, `case_id` (unique), `record_year`,
  `record_month`, plus `GIN(gin_trgm_ops)` on title / summary / documentation_notes.

## 3. Three-pane layout (Zotero-style) and dashboard wireframe

```mermaid
flowchart TB
    subgraph TOP["Top bar"]
        B["Brand"] --> N1["Workspace"] & N2["Dashboard"] & N3["Taxonomy (researcher+)"] & N4["Users (admin)"] & N5["+ New Case"] & N6["user menu (role badge, logout)"]
    end

    subgraph WORKSPACE["Workspace (login required)"]
        direction LR
        subgraph LEFT["Left pane"]
            L1["Collections tree<br/>(nested, quick-add)"]
            L2["Themes (+counts)"]
            L3["Constructs (+counts)"]
            L4["Tags (+counts)"]
            L5["Saved searches<br/>(save current filters)"]
        end
        subgraph MIDDLE["Middle pane"]
            M1["Search bar: Case ID / keywords<br/>Filters: status, age band, theme, construct,<br/>collection, year range, variable value/min"]
            M2["Sortable case table<br/>ID · Title · Status · Age · Themes · Date<br/>select checkboxes → bulk tag bar"]
            M3["Pagination 25/page"]
        end
        subgraph RIGHT["Right pane (HTMX partial)"]
            R1["Case ID + status + Edit/Delete"]
            R2["Record details + summary"]
            R3["Classification chips + variables table"]
            R4["Workflow: Submit / Validate / Return(⌐comment)"]
            R5["Notes (add/delete)"]
            R6["Validation records + change history"]
        end
        LEFT --> MIDDLE --> RIGHT
    end

    subgraph DASH["Dashboard"]
        D1["Scope toggle: Validated only (default) | All visible"]
        D2["Stat cards: total + by status"]
        D3["Charts: theme bar · construct bar · status doughnut · month line"]
        D4["Frequency tables (category variables)<br/>Descriptive stats (number variables):<br/>count, mean, median, mode, std dev, min, max"]
        D5["Exports: summary CSV · case list CSV/JSON · print report"]
    end
```

## 4. Request flow for one HTMX interaction

```mermaid
sequenceDiagram
    participant U as User
    participant HT as HTMX
    participant V as Django view
    participant P as Permission check
    participant DB as PostgreSQL

    U->>HT: click case row link
    HT->>V: GET /cases/123/detail/ (HX-Request)
    V->>P: case in visible_to(user)?
    alt not visible
        V-->>HT: 404 (no existence leak)
    else visible
        V->>DB: select case + notes + history + records
        V-->>HT: _case_detail.html partial
        HT-->>U: swap into #right-pane
    end
```

## 5. Module map

| Module | Responsibility |
|---|---|
| `config/settings.py` | Environment-driven settings; production hardening; axes config |
| `core/middleware.py` | CSP and security headers on every response |
| `core/audit.py` | One `log_action()` call per security-relevant event |
| `accounts/models.py` | Role enum + permission matrix properties (single source of truth) |
| `cases/services.py` | Case ID allocation, anonymity detection, search/filter builder, CSV guards |
| `cases/views.py` | Three-pane workspace, workflow actions, taxonomy, exports |
| `dashboard/services.py` | Aggregations and descriptive statistics |
| `dashboard/views.py` | Dashboard, print report, summary export (validated-only default) |

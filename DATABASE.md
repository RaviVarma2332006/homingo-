# ZYVEX – Database Design

> Work, without the chaos. · Team TuringTesters · Track: Automation · Problem statement B1

This document is the exact reference for tables, columns, enums, constraints and indexes. Behavioural rules live in [PROJECT_SPEC.md](PROJECT_SPEC.md); service responsibilities in [ARCHITECTURE.md](ARCHITECTURE.md). Rule IDs (BR-xx, VR-xx) and proposed decisions (PD-nn) are defined in the spec.

## 1. Database Choice and Rationale

**SQLite** (single file, `zyvex.db`) is the initial database, as specified.

| Reason | Detail |
|---|---|
| Zero setup | Fits a two-person hackathon team and a one-command local run. |
| Relational integrity | Foreign keys, CHECK constraints, partial unique indexes and transactions are all available. |
| Sufficient scale | A demo/MVP workload with a few writers. |

Required SQLite settings, applied on every connection by `core/database.py`:

```sql
PRAGMA foreign_keys = ON;      -- SQLite ignores FKs unless enabled per connection
PRAGMA journal_mode = WAL;     -- readers do not block the writer
PRAGMA busy_timeout = 5000;    -- wait instead of failing immediately on a locked DB
```

Known limits (documented, accepted for the MVP): one writer at a time; no native decimal type; limited `ALTER TABLE`. See [§13](#13-migration-considerations) for the path to PostgreSQL.

## 2. Conventions

| Topic | Convention |
|---|---|
| Naming | `snake_case`, plural table names, singular column names. |
| Primary key | `id INTEGER PRIMARY KEY AUTOINCREMENT` on every table. Internal only. |
| Public numbers | Human-readable unique numbers derived from year and row ID after insert, in the same transaction: `passport_no = ZVX-<YYYY>-<id:06d>`, `request_no = PR-<YYYY>-<id:05d>`, `po_number = PO-<YYYY>-<id:05d>`, `exception_no = EXC-<YYYY>-<id:05d>`, `record_no = PAY-<YYYY>-<id:05d>`, `internal_ref = INV-<YYYY>-<id:05d>` [PD-14]. All have `UNIQUE` constraints. |
| Passport ID on every business table | `passport_id` (FK → `request_passports.id`, `NOT NULL`) on every transactional table. This is deliberate denormalisation so one indexed query returns everything for a request. The value is copied from the parent at creation, never updated; services and tests assert it equals the parent's value (BR-02). |
| Money | `INTEGER` paise, columns suffixed `_minor`, with `currency TEXT NOT NULL DEFAULT 'INR'` where relevant (BR-03, PD-01, PD-24). Example: ₹10,00,000.00 → `100000000`. |
| Quantities | `INTEGER CHECK (quantity > 0)` (PD-02). |
| Timestamps | `DATETIME` in UTC. `created_at NOT NULL DEFAULT CURRENT_TIMESTAMP`; `updated_at` set by the ORM on update. Dates without a time (`invoice_date`, `needed_by_date`) are `DATE`. |
| Enums | Stored as `TEXT` with a `CHECK (col IN (...))` constraint; the same values exist as Python `Enum`s in `models/enums.py`. |
| JSON | `TEXT` columns holding JSON (`*_json`), validated by Pydantic before storage. |
| Booleans | `INTEGER CHECK (col IN (0,1))`. |
| Deletion | Business records are never hard-deleted by the application. Users are deactivated (`is_active = 0`). Audit rows are append-only. |

## 3. Entity Relationship Diagram

```mermaid
erDiagram
    departments ||--o{ users : "employs"
    users ||--o{ request_passports : "creates"
    request_passports ||--|| purchase_requests : "opens"
    request_passports ||--|| workflow_runs : "drives"
    request_passports ||--o| purchase_orders : "has"
    request_passports ||--o| payment_ready_records : "ends in"
    request_passports ||--o{ audit_logs : "records"
    purchase_requests ||--|{ purchase_request_items : "lists"
    purchase_requests ||--o{ quotations : "receives"
    vendors ||--o{ quotations : "submits"
    quotations ||--|{ quotation_items : "lists"
    quotations ||--o| purchase_orders : "becomes"
    vendors ||--o{ purchase_orders : "supplies"
    purchase_orders ||--|{ purchase_order_items : "lists"
    purchase_orders ||--o{ invoices : "is billed by"
    invoices ||--|{ invoice_items : "lists"
    invoices ||--o{ exceptions : "raises"
    invoices ||--o{ approvals : "reviewed in"
    purchase_orders ||--o{ approvals : "approved in"
    approvals ||--o{ approval_comments : "discusses"
    approvals ||--o{ exceptions : "decides"
    invoices ||--o| payment_ready_records : "yields"
    approvals ||--o| payment_ready_records : "authorises"
    users ||--o{ approvals : "decides"
    users ||--o{ audit_logs : "acts in"
    users ||--o{ idempotency_keys : "owns"

    departments {
        int id PK
        string code UK
        string name
    }
    users {
        int id PK
        string email UK
        string role
        int department_id FK
        int is_active
    }
    request_passports {
        int id PK
        string passport_no UK
        string status
        int created_by FK
    }
    purchase_requests {
        int id PK
        int passport_id FK
        string request_no UK
        string status
        int requested_by FK
    }
    purchase_request_items {
        int id PK
        int purchase_request_id FK
        int quantity
    }
    vendors {
        int id PK
        string name_normalised UK
        string status
    }
    quotations {
        int id PK
        int passport_id FK
        int purchase_request_id FK
        int vendor_id FK
        int total_minor
        string status
    }
    quotation_items {
        int id PK
        int quotation_id FK
        int unit_price_minor
    }
    purchase_orders {
        int id PK
        int passport_id FK
        int quotation_id FK
        int vendor_id FK
        string po_number UK
        int total_minor
        string status
    }
    purchase_order_items {
        int id PK
        int purchase_order_id FK
        int unit_price_minor
    }
    invoices {
        int id PK
        int passport_id FK
        int purchase_order_id FK
        string file_hash
        string invoice_number_normalised
        int total_minor
        string status
    }
    invoice_items {
        int id PK
        int invoice_id FK
        int matched_po_item_id FK
    }
    approvals {
        int id PK
        int passport_id FK
        string approval_type
        int purchase_order_id FK
        int invoice_id FK
        string status
    }
    approval_comments {
        int id PK
        int approval_id FK
        int author_id FK
        string comment_type
    }
    exceptions {
        int id PK
        int passport_id FK
        int invoice_id FK
        int approval_id FK
        string category
        string status
        string dedupe_key
    }
    workflow_runs {
        int id PK
        int passport_id FK
        string current_step
        string status
        int version
    }
    audit_logs {
        int id PK
        int passport_id FK
        int actor_user_id FK
        string event_type
    }
    payment_ready_records {
        int id PK
        int passport_id FK
        int invoice_id FK
        int approval_id FK
        int approved_amount_minor
        string status
    }
    idempotency_keys {
        int id PK
        int user_id FK
        string key
    }
```

Foreign-key columns that are not drawn above (for readability) are listed in the table definitions below.

**Plain-English reading of the diagram.** A *passport* is opened by a user and anchors a request. The request lists items and receives quotations from vendors. One quotation becomes the purchase order. The purchase order is billed by invoices; each invoice lists items and may raise exceptions. PO approvals and invoice-exception approvals both live in `approvals`. A clean or approved invoice yields one payment-ready record. Every important action writes an `audit_logs` row against the passport.

## 4. Table Definitions

Legend: **PK** primary key · **FK** foreign key · **UQ** unique · **NN** not null · **CK** check constraint. Unless stated, FKs use `ON DELETE RESTRICT`.

### 4.1 `departments`

| Column | Type | Constraints | Notes |
|---|---|---|---|
| id | INTEGER | PK | |
| code | TEXT | NN, UQ | `PROC`, `FIN`, `MGMT` (seeded, PD-20) |
| name | TEXT | NN | Procurement, Finance, Management |
| created_at | DATETIME | NN | |

### 4.2 `users`

| Column | Type | Constraints | Notes |
|---|---|---|---|
| id | INTEGER | PK | |
| email | TEXT | NN, UQ | stored lower-case |
| full_name | TEXT | NN | |
| password_hash | TEXT | NN | bcrypt; never returned by the API |
| role | TEXT | NN, CK in (`ADMIN`,`PROCUREMENT_EMPLOYEE`,`FINANCE_EMPLOYEE`,`MANAGER`,`VIEWER`) | |
| department_id | INTEGER | FK → departments.id, NN | |
| is_active | INTEGER | NN, default 1, CK (0,1) | |
| last_login_at | DATETIME | | |
| created_at, updated_at | DATETIME | NN | |

Index: `ix_users_role (role)`.

### 4.3 `request_passports`

| Column | Type | Constraints | Notes |
|---|---|---|---|
| id | INTEGER | PK | |
| passport_no | TEXT | NN, UQ | `ZVX-2026-000001` |
| title | TEXT | NN | copied from the request title for display/search |
| status | TEXT | NN, default `OPEN`, CK in (`OPEN`,`COMPLETED`,`REJECTED`,`CANCELLED`) | set only by the workflow engine |
| created_by | INTEGER | FK → users.id, NN | |
| created_at | DATETIME | NN | immutable |
| closed_at | DATETIME | | set when status leaves `OPEN` |

Indexes: `ix_passports_status (status)`, `ix_passports_created_by (created_by)`.

### 4.4 `purchase_requests`

| Column | Type | Constraints | Notes |
|---|---|---|---|
| id | INTEGER | PK | |
| passport_id | INTEGER | FK → request_passports.id, NN, **UQ** | one request per passport |
| request_no | TEXT | NN, UQ | `PR-2026-00001` |
| title | TEXT | NN | |
| justification | TEXT | NN | business reason |
| requested_by | INTEGER | FK → users.id, NN | |
| requesting_department_id | INTEGER | FK → departments.id, NN | |
| priority | TEXT | NN, default `NORMAL`, CK in (`LOW`,`NORMAL`,`HIGH`,`URGENT`) | |
| needed_by_date | DATE | | |
| estimated_total_minor | INTEGER | CK ≥ 0 | optional |
| currency | TEXT | NN, default `INR` | |
| status | TEXT | NN, default `SUBMITTED`, CK in (`SUBMITTED`,`IN_PROCUREMENT`,`ORDERED`,`COMPLETED`,`REJECTED`,`CANCELLED`) | |
| decision_reason | TEXT | | rejection/cancellation reason |
| created_at, updated_at | DATETIME | NN | |

Indexes: `ix_pr_status (status)`, `ix_pr_requested_by (requested_by)`, `ix_pr_department (requesting_department_id)`.

### 4.5 `purchase_request_items`

| Column | Type | Constraints |
|---|---|---|
| id | INTEGER | PK |
| purchase_request_id | INTEGER | FK → purchase_requests.id, NN, `ON DELETE CASCADE` |
| line_no | INTEGER | NN |
| description | TEXT | NN |
| specification | TEXT | |
| quantity | INTEGER | NN, CK > 0 |
| unit_of_measure | TEXT | NN, default `each` |
| estimated_unit_price_minor | INTEGER | CK ≥ 0 |

Constraint: `UNIQUE (purchase_request_id, line_no)`.

### 4.6 `vendors`

| Column | Type | Constraints | Notes |
|---|---|---|---|
| id | INTEGER | PK | |
| name | TEXT | NN | display name |
| name_normalised | TEXT | NN, **UQ** | case-folded, punctuation/space-collapsed, suffixes such as "pvt ltd", "private limited", "ltd" removed. Prevents duplicate vendors and powers VR-06. |
| tax_id | TEXT | | e.g. GSTIN; optional; used by VR-06 when present on both sides |
| contact_name, contact_email, contact_phone, address | TEXT | | |
| status | TEXT | NN, default `ACTIVE`, CK in (`ACTIVE`,`INACTIVE`) | |
| created_by | INTEGER | FK → users.id, NN | |
| created_at, updated_at | DATETIME | NN | |

Index: `ix_vendors_status (status)`.

### 4.7 `quotations`

| Column | Type | Constraints | Notes |
|---|---|---|---|
| id | INTEGER | PK | |
| passport_id | INTEGER | FK, NN | copied from the request |
| purchase_request_id | INTEGER | FK → purchase_requests.id, NN | |
| vendor_id | INTEGER | FK → vendors.id, NN | |
| quote_reference | TEXT | NN | supplier's reference |
| quote_date | DATE | NN | |
| valid_until | DATE | | |
| subtotal_minor, tax_minor, total_minor | INTEGER | NN, CK ≥ 0 | BR-12 checked in service |
| currency | TEXT | NN, default `INR` | |
| delivery_days | INTEGER | CK ≥ 0 | |
| payment_terms | TEXT | | |
| notes | TEXT | | |
| status | TEXT | NN, default `RECEIVED`, CK in (`RECEIVED`,`SELECTED`,`NOT_SELECTED`) | |
| selection_justification | TEXT | | required by BR-14 when applicable |
| selected_by | INTEGER | FK → users.id | |
| selected_at | DATETIME | | |
| created_by | INTEGER | FK → users.id, NN | |
| created_at, updated_at | DATETIME | NN | |

Constraints and indexes:
- `UNIQUE (purchase_request_id, vendor_id, quote_reference)` – blocks double-submits of the same quotation.
- Partial unique index: `CREATE UNIQUE INDEX ux_quotation_one_selected ON quotations (purchase_request_id) WHERE status = 'SELECTED';` – at most one selected quotation per request.
- `ix_quotations_request (purchase_request_id)`.

### 4.8 `quotation_items`

| Column | Type | Constraints |
|---|---|---|
| id | INTEGER | PK |
| quotation_id | INTEGER | FK → quotations.id, NN, `ON DELETE CASCADE` |
| line_no | INTEGER | NN |
| purchase_request_item_id | INTEGER | FK → purchase_request_items.id |
| description | TEXT | NN |
| quantity | INTEGER | NN, CK > 0 |
| unit_price_minor | INTEGER | NN, CK ≥ 0 |
| line_total_minor | INTEGER | NN, CK ≥ 0 |

Constraint: `UNIQUE (quotation_id, line_no)`.

### 4.9 `purchase_orders`

| Column | Type | Constraints | Notes |
|---|---|---|---|
| id | INTEGER | PK | |
| passport_id | INTEGER | FK, NN, **UQ** | one PO per request (PD-08) |
| quotation_id | INTEGER | FK → quotations.id, NN, UQ | the request is reached through the quotation |
| vendor_id | INTEGER | FK → vendors.id, NN | copied from the quotation |
| po_number | TEXT | NN, UQ | `PO-2026-00001`; the number suppliers must quote on invoices |
| status | TEXT | NN, default `DRAFT`, CK in (`DRAFT`,`PENDING_APPROVAL`,`APPROVED`,`REJECTED`,`CANCELLED`) | |
| subtotal_minor, tax_minor, total_minor | INTEGER | NN, CK ≥ 0 | copied from quotation |
| currency | TEXT | NN, default `INR` | |
| payment_terms | TEXT | | |
| expected_delivery_date | DATE | | |
| notes | TEXT | | |
| created_by | INTEGER | FK → users.id, NN | used by BR-20 |
| submitted_at, approved_at | DATETIME | | |
| created_at, updated_at | DATETIME | NN | |

Indexes: `ix_po_status (status)`, `ix_po_vendor (vendor_id)`.

### 4.10 `purchase_order_items`

Same shape as `quotation_items` with `purchase_order_id` (FK, `ON DELETE CASCADE`), `line_no`, `description`, `quantity`, `unit_price_minor`, `line_total_minor`; `UNIQUE (purchase_order_id, line_no)`.

### 4.11 `invoices`

| Column | Type | Constraints | Notes |
|---|---|---|---|
| id | INTEGER | PK | |
| passport_id | INTEGER | FK, NN | copied from the PO |
| purchase_order_id | INTEGER | FK → purchase_orders.id, NN | selected at upload (PD-07) |
| internal_ref | TEXT | NN, UQ | `INV-2026-00001` (ZYVEX reference, not the supplier's) |
| status | TEXT | NN, default `UPLOADED`, CK in (`UPLOADED`,`EXTRACTING`,`EXTRACTION_FAILED`,`EXTRACTED`,`VERIFIED`,`EXCEPTION`,`APPROVED`,`REJECTED`,`PAYMENT_READY`) | |
| original_filename | TEXT | NN | display only |
| stored_filename | TEXT | NN, UQ | server-generated (UUID); never user-supplied |
| file_hash | TEXT | NN | SHA-256 hex |
| file_size_bytes | INTEGER | NN | |
| page_count | INTEGER | | |
| uploaded_by | INTEGER | FK → users.id, NN | used by BR-21 |
| uploaded_at | DATETIME | NN | |
| source_text | TEXT | | PyMuPDF text, for grounding (VR-02) and evidence |
| extraction_model | TEXT | | model ID actually used |
| extraction_raw_json | TEXT | | raw Gemini response, kept even if invalid |
| extraction_attempts | INTEGER | NN, default 0 | |
| extraction_error | TEXT | | last error message |
| extracted_at | DATETIME | | |
| uncertain_fields_json | TEXT | | list of fields flagged uncertain by the model |
| manually_entered_fields_json | TEXT | | list of fields filled by a user (BR-34) |
| supplier_name | TEXT | | extracted (all extracted fields are nullable) |
| supplier_tax_id | TEXT | | optional |
| invoice_number | TEXT | | as printed |
| invoice_number_normalised | TEXT | | case/space/punctuation/leading-zero normalised (BR-41) |
| invoice_date | DATE | | |
| po_reference | TEXT | | PO number printed on the invoice |
| currency | TEXT | | |
| subtotal_minor, tax_minor, total_minor | INTEGER | CK ≥ 0 | |
| verification_json | TEXT | | per-rule results (§6) |
| verified_at | DATETIME | | |
| decision_reason | TEXT | | rejection reason |
| created_at, updated_at | DATETIME | NN | |

Indexes and constraints:
- `ix_invoices_po (purchase_order_id)`, `ix_invoices_status (status)`, `ix_invoices_passport (passport_id)`.
- `ix_invoices_hash (file_hash)` – duplicate level 1.
- `ix_invoices_dup_key (invoice_number_normalised, purchase_order_id)` – duplicate level 2 (joined to the PO's vendor in the query).
- `ix_invoices_fuzzy (total_minor, invoice_date)` – duplicate level 3.
- **Idempotent upload guard:** `CREATE UNIQUE INDEX ux_invoice_po_hash ON invoices (purchase_order_id, file_hash) WHERE status <> 'REJECTED';` – the same file cannot be stored twice for the same PO unless the earlier copy was rejected (BR-31).

### 4.12 `invoice_items`

| Column | Type | Constraints |
|---|---|---|
| id | INTEGER | PK |
| invoice_id | INTEGER | FK → invoices.id, NN, `ON DELETE CASCADE` |
| line_no | INTEGER | NN |
| description | TEXT | NN |
| quantity | INTEGER | CK > 0 |
| unit_price_minor | INTEGER | CK ≥ 0 |
| line_total_minor | INTEGER | CK ≥ 0 |
| matched_po_item_id | INTEGER | FK → purchase_order_items.id (set by VR-09) |
| match_score | REAL | similarity used for the mapping (evidence only, not money) |

`UNIQUE (invoice_id, line_no)`. Quantity/price nullable because extraction may be incomplete; VR-01 then raises `MISSING_INFORMATION`.

### 4.13 `approvals`

| Column | Type | Constraints | Notes |
|---|---|---|---|
| id | INTEGER | PK | |
| passport_id | INTEGER | FK, NN | |
| approval_type | TEXT | NN, CK in (`PURCHASE_ORDER`,`INVOICE_EXCEPTIONS`) | |
| purchase_order_id | INTEGER | FK → purchase_orders.id | set iff type = `PURCHASE_ORDER` |
| invoice_id | INTEGER | FK → invoices.id | set iff type = `INVOICE_EXCEPTIONS` |
| requested_by | INTEGER | FK → users.id, NN | PO creator, or invoice uploader (the person who must answer clarifications) |
| assigned_role | TEXT | NN, default `MANAGER` | pool |
| assigned_to_user_id | INTEGER | FK → users.id | NULL = pool (BR-23) |
| status | TEXT | NN, default `PENDING`, CK in (`PENDING`,`CLARIFICATION_REQUESTED`,`APPROVED`,`REJECTED`,`CANCELLED`) | |
| decided_by | INTEGER | FK → users.id | |
| decided_at | DATETIME | | |
| decision_comment | TEXT | | mandatory for reject / approve-with-exceptions (BR-24) |
| version | INTEGER | NN, default 1 | optimistic concurrency |
| created_at, updated_at | DATETIME | NN | |

Constraints and indexes:
- `CHECK ((approval_type = 'PURCHASE_ORDER' AND purchase_order_id IS NOT NULL AND invoice_id IS NULL) OR (approval_type = 'INVOICE_EXCEPTIONS' AND invoice_id IS NOT NULL AND purchase_order_id IS NULL))`
- `CREATE UNIQUE INDEX ux_approval_open_po ON approvals (purchase_order_id) WHERE status IN ('PENDING','CLARIFICATION_REQUESTED') AND purchase_order_id IS NOT NULL;`
- `CREATE UNIQUE INDEX ux_approval_open_invoice ON approvals (invoice_id) WHERE status IN ('PENDING','CLARIFICATION_REQUESTED') AND invoice_id IS NOT NULL;`  (BR-26)
- `ix_approvals_status (status)`, `ix_approvals_assignee (assigned_to_user_id, status)`, `ix_approvals_passport (passport_id)`.

### 4.14 `approval_comments`

| Column | Type | Constraints | Notes |
|---|---|---|---|
| id | INTEGER | PK | |
| approval_id | INTEGER | FK → approvals.id, NN | |
| author_id | INTEGER | FK → users.id, NN | |
| comment_type | TEXT | NN, CK in (`CLARIFICATION_REQUEST`,`CLARIFICATION_RESPONSE`,`DECISION_NOTE`) | |
| body | TEXT | NN | |
| addressed_user_id | INTEGER | FK → users.id | optional target |
| addressed_department_id | INTEGER | FK → departments.id | optional target; drives `waiting_on_department` (BR-25) |
| created_at | DATETIME | NN | |

Index: `ix_approval_comments_approval (approval_id, created_at)`. Together with `approvals` this is the approval history.

### 4.15 `exceptions`

| Column | Type | Constraints | Notes |
|---|---|---|---|
| id | INTEGER | PK | |
| passport_id | INTEGER | FK, NN | |
| exception_no | TEXT | NN, UQ | `EXC-2026-00001` |
| invoice_id | INTEGER | FK → invoices.id | NULL only for `WORKFLOW_ERROR` not tied to an invoice |
| purchase_order_id | INTEGER | FK → purchase_orders.id | |
| approval_id | INTEGER | FK → approvals.id | set for REVIEW_REQUIRED exceptions |
| category | TEXT | NN, CK in (`INVALID_DOCUMENT`,`EXTRACTION_FAILED`,`MISSING_INFORMATION`,`UNCERTAIN_EXTRACTION`,`ARITHMETIC_INCONSISTENCY`,`CURRENCY_MISMATCH`,`PO_REFERENCE_MISMATCH`,`SUPPLIER_MISMATCH`,`AMOUNT_MISMATCH`,`TAX_MISMATCH`,`ITEM_MISMATCH`,`QUANTITY_MISMATCH`,`PRICE_MISMATCH`,`DUPLICATE_INVOICE`,`POSSIBLE_DUPLICATE_INVOICE`,`PO_ALREADY_INVOICED`,`WORKFLOW_ERROR`) | |
| rule_id | TEXT | | e.g. `VR-07` |
| severity | TEXT | NN, CK in (`LOW`,`MEDIUM`,`HIGH`) | triage hint (PD-22) |
| requires_approval | INTEGER | NN, CK (0,1) | 1 = REVIEW_REQUIRED, 0 = FIX_REQUIRED |
| status | TEXT | NN, default `OPEN`, CK in (`OPEN`,`RESOLVED`) | |
| resolution | TEXT | CK in (`APPROVED_AS_IS`,`REJECTED_INVOICE`,`FIXED`,`RETRIED_SUCCESSFULLY`,`SUPERSEDED`) | NULL while open; required when resolved |
| title | TEXT | NN | short label |
| reason | TEXT | NN | deterministic template text (BR / §13.4 of the spec) |
| evidence_json | TEXT | NN | structured supporting data (§6.2) |
| ai_summary | TEXT | | optional, non-evidential (PD-22) |
| assigned_role | TEXT | | used for FIX_REQUIRED (no approval row) |
| assigned_to_user_id | INTEGER | FK → users.id | for FIX_REQUIRED; for review items assignment lives on the approval |
| dedupe_key | TEXT | NN | e.g. `INV:12:AMOUNT_MISMATCH`, `INV:12:QUANTITY_MISMATCH:L1` |
| created_at | DATETIME | NN | |
| resolved_at | DATETIME | | |
| resolved_by | INTEGER | FK → users.id | NULL when resolved by the system |
| resolution_note | TEXT | | |

Constraints and indexes:
- `CHECK ((status = 'OPEN' AND resolution IS NULL) OR (status = 'RESOLVED' AND resolution IS NOT NULL))`
- `CREATE UNIQUE INDEX ux_exception_open_dedupe ON exceptions (dedupe_key) WHERE status = 'OPEN';` (BR-50)
- `ix_exceptions_status_category (status, category)`, `ix_exceptions_invoice (invoice_id)`, `ix_exceptions_passport (passport_id)`, `ix_exceptions_approval (approval_id)`.

### 4.16 `workflow_runs`

| Column | Type | Constraints | Notes |
|---|---|---|---|
| id | INTEGER | PK | |
| passport_id | INTEGER | FK, NN, **UQ** | one P2P run per passport |
| workflow_type | TEXT | NN, default `P2P`, CK in (`P2P`) | extensible later |
| current_step | TEXT | NN, CK in (`REQUEST_SUBMITTED`,`PROCUREMENT_REVIEW`,`PO_PREPARATION`,`PO_APPROVAL`,`AWAITING_INVOICE`,`INVOICE_PROCESSING`,`EXCEPTION_REVIEW`,`PAYMENT_READY`) | |
| status | TEXT | NN, CK in (`ACTIVE`,`WAITING_FOR_HUMAN`,`FAILED`,`COMPLETED`,`REJECTED`,`CANCELLED`) | |
| waiting_on_department_id | INTEGER | FK → departments.id | cross-department dependency (principle D) |
| waiting_reason | TEXT | | |
| retry_count | INTEGER | NN, default 0 | |
| last_error | TEXT | | |
| failed_at | DATETIME | | |
| version | INTEGER | NN, default 1 | optimistic lock (BR-53) |
| started_at | DATETIME | NN | |
| updated_at | DATETIME | NN | |
| completed_at | DATETIME | | |

Indexes: `ix_runs_status (status)`, `ix_runs_waiting_dept (waiting_on_department_id, status)`.

### 4.17 `audit_logs` (append-only)

| Column | Type | Constraints | Notes |
|---|---|---|---|
| id | INTEGER | PK | |
| passport_id | INTEGER | FK → request_passports.id | NULL for events outside a request (login, user admin) |
| actor_user_id | INTEGER | FK → users.id | NULL for system actions |
| actor_type | TEXT | NN, CK in (`USER`,`SYSTEM`) | |
| event_type | TEXT | NN | e.g. `REQUEST_CREATED`, `PO_APPROVED`, `INVOICE_EXTRACTION_FAILED`, `WORKFLOW_RETRIED` |
| entity_type | TEXT | | e.g. `PURCHASE_ORDER`, `INVOICE`, `EXCEPTION` |
| entity_id | INTEGER | | |
| summary | TEXT | NN | one human-readable line |
| details_json | TEXT | | before/after values, evidence pointers; redacted for `VIEWER` |
| created_at | DATETIME | NN | |

Indexes: `ix_audit_passport (passport_id, created_at)`, `ix_audit_event (event_type)`, `ix_audit_actor (actor_user_id)`.
Append-only: the application exposes no update/delete path. Optional hardening: SQLite triggers `BEFORE UPDATE`/`BEFORE DELETE` on `audit_logs` that `RAISE(ABORT, ...)`.

### 4.18 `payment_ready_records`

| Column | Type | Constraints | Notes |
|---|---|---|---|
| id | INTEGER | PK | |
| passport_id | INTEGER | FK, NN, **UQ** | BR-09 |
| invoice_id | INTEGER | FK → invoices.id, NN, **UQ** | BR-09 |
| purchase_order_id | INTEGER | FK → purchase_orders.id, NN | |
| vendor_id | INTEGER | FK → vendors.id, NN | |
| approval_id | INTEGER | FK → approvals.id | NULL for `AUTO_VERIFIED` |
| record_no | TEXT | NN, UQ | `PAY-2026-00001` |
| basis | TEXT | NN, CK in (`AUTO_VERIFIED`,`APPROVED_WITH_EXCEPTIONS`) | |
| approved_amount_minor | INTEGER | NN, CK ≥ 0 | invoice total approved |
| po_amount_minor | INTEGER | NN | |
| variance_minor | INTEGER | NN | `approved − po` (may be negative) |
| currency | TEXT | NN, default `INR` | |
| status | TEXT | NN, default `READY`, CK in (`READY`,`VOIDED`) | `VOIDED` reserved, unreachable in MVP |
| created_by | INTEGER | FK → users.id | NULL = system |
| created_at | DATETIME | NN | |

This table never stores bank details and nothing in the MVP reads it to move money (BR-10).

### 4.19 `idempotency_keys`

| Column | Type | Constraints | Notes |
|---|---|---|---|
| id | INTEGER | PK | |
| user_id | INTEGER | FK → users.id, NN | |
| key | TEXT | NN | client-supplied UUID from the `Idempotency-Key` header |
| method | TEXT | NN | |
| path | TEXT | NN | |
| request_hash | TEXT | NN | SHA-256 of the request body (a reused key with a different body → `422 IDEMPOTENCY_KEY_REUSED`) |
| response_status | INTEGER | | NULL while in flight |
| response_body_json | TEXT | | |
| created_at | DATETIME | NN | |

Constraint: `UNIQUE (user_id, key)`. Rows older than 24 h may be purged by a startup task.

## 5. Relationship Explanation – The Purchase-to-Payment Chain

```
request_passports (1)
   └─ purchase_requests (1) ── purchase_request_items (n)
        └─ quotations (n, via purchase_request_id) ── quotation_items (n); vendor → vendors
             └─ purchase_orders (0..1, via quotation_id; also passport_id) ── purchase_order_items (n)
                  ├─ approvals (type PURCHASE_ORDER)
                  └─ invoices (n, via purchase_order_id) ── invoice_items (n)
                       ├─ exceptions (n)
                       ├─ approvals (type INVOICE_EXCEPTIONS, 0..1 open at a time) ── approval_comments (n)
                       └─ payment_ready_records (0..1)
```

| To answer… | Follow |
|---|---|
| "Which request does this invoice belong to?" | `invoices.passport_id` → `purchase_requests.passport_id` (also `invoices.purchase_order_id` → `purchase_orders.quotation_id` → `quotations.purchase_request_id`). |
| "Everything about request X" | Filter every table by `passport_id`. |
| "Who approved the payment-ready amount?" | `payment_ready_records.approval_id` → `approvals.decided_by`. |
| "Why is Finance waiting?" | `workflow_runs.waiting_on_department_id` + `waiting_reason`. |

## 6. JSON Column Contracts

### 6.1 `invoices.verification_json`

```json
{
  "run_at": "2026-12-04T10:15:00Z",
  "phase_a_passed": true,
  "outcome": "EXCEPTIONS",
  "rules": [
    {"rule_id": "VR-07", "status": "FAILED",
     "message": "Invoice total does not match PO total",
     "inputs": {"po_total_minor": 100000000, "invoice_total_minor": 105000000}},
    {"rule_id": "VR-05", "status": "PASSED", "message": "PO reference matches", "inputs": {}}
  ]
}
```

### 6.2 `exceptions.evidence_json` (examples)

`AMOUNT_MISMATCH` (the ₹10,00,000 vs ₹10,50,000 case):

```json
{
  "rule_id": "VR-07",
  "po_number": "PO-2026-00001",
  "po_total_minor": 100000000,
  "invoice_total_minor": 105000000,
  "difference_minor": 5000000,
  "difference_percent": "5.00",
  "direction": "INVOICE_HIGHER",
  "tolerance_minor": 0
}
```

`DUPLICATE_INVOICE`:

```json
{
  "rule_id": "VR-12",
  "level": 2,
  "matched_on": ["vendor", "invoice_number_normalised"],
  "matching_invoice_ids": [7],
  "matching_internal_refs": ["INV-2026-00007"],
  "limitations": "Detection compares normalised invoice numbers; reformatted numbers may evade it."
}
```

`QUANTITY_MISMATCH`:

```json
{"rule_id": "VR-10", "line_no": 1, "po_quantity": 20, "invoice_quantity": 18, "difference": -2}
```

Evidence JSON always contains `rule_id`; money values are integer paise; percentages are strings produced from `Decimal` to avoid float output.

## 7. Example Records (the 20-laptop scenario)

| Table | Example row (abridged) |
|---|---|
| departments | (1, `PROC`, Procurement), (2, `FIN`, Finance), (3, `MGMT`, Management) |
| users | (4, priya@example.test, `FINANCE_EMPLOYEE`, dept 2), (5, rahul@example.test, `PROCUREMENT_EMPLOYEE`, dept 1), (6, meera@example.test, `MANAGER`, dept 3) |
| request_passports | (1, `ZVX-2026-000001`, "20 laptops", `COMPLETED`, created_by 4) |
| purchase_requests | (1, passport 1, `PR-2026-00001`, requested_by 4, `COMPLETED`) |
| purchase_request_items | (1, request 1, line 1, "Laptop, 16 GB RAM, 512 GB SSD", qty 20) |
| vendors | (1, Northwind Computers, `northwind computers`, `ACTIVE`) |
| quotations | (1, request 1, vendor 1, `Q-NW-01`, subtotal 100000000, tax 0, total 100000000, `SELECTED`) |
| purchase_orders | (1, passport 1, quotation 1, vendor 1, `PO-2026-00001`, total 100000000, `APPROVED`, created_by 5) |
| invoices | (1, passport 1, PO 1, `INV-2026-00001`, supplier invoice no. `NW/2026/118`, total 105000000, `PAYMENT_READY`, uploaded_by 4) |
| exceptions | (1, `EXC-2026-00001`, invoice 1, `AMOUNT_MISMATCH`, MEDIUM, requires_approval 1, `RESOLVED/APPROVED_AS_IS`, approval 1), (2, `EXC-2026-00002`, `PRICE_MISMATCH`, …) |
| approvals | (1, passport 1, `PURCHASE_ORDER`, PO 1, `APPROVED`, decided_by 6), (2, passport 1, `INVOICE_EXCEPTIONS`, invoice 1, `APPROVED`, decided_by 6) |
| workflow_runs | (1, passport 1, step `PAYMENT_READY`, `COMPLETED`, retry_count 0) |
| payment_ready_records | (1, passport 1, invoice 1, approval 2, `PAY-2026-00001`, `APPROVED_WITH_EXCEPTIONS`, approved 105000000, po 100000000, variance 5000000, `READY`) |

## 8. Status Values (summary)

Authoritative lists are in the `CHECK` constraints above and in [PROJECT_SPEC.md §11](PROJECT_SPEC.md#11-workflow-statuses-and-transitions). They must be identical in `models/enums.py`, the CHECK constraints, API schemas and the React status-badge map.

## 9. Database Initialisation Approach

1. `backend/scripts/init_db.py` imports all models and runs `Base.metadata.create_all(engine)`, then creates the partial unique indexes (declared on the models with `Index(..., sqlite_where=...)` so they are created automatically), then seeds the three departments and the first Admin user (credentials from env, never hard-coded).
2. `backend/scripts/seed_demo.py` (optional, run after init) inserts demo users (password from `DEMO_USER_PASSWORD`), vendors, and the 20-laptop request at selected stages, plus generates synthetic invoice PDFs under `backend/tests/fixtures/invoices/`. It is **idempotent**: it checks for existing records by natural keys before inserting.
3. Re-running `init_db.py` on an existing database is safe (`create_all` skips existing tables; seeds check before insert). Deleting `zyvex.db` resets the system.

## 10. Data Integrity Rules

1. `PRAGMA foreign_keys=ON` is mandatory (verified by a startup assertion and a test).
2. All multi-record changes (e.g. approve PO + update status + advance workflow + write audit) occur in **one transaction** inside the workflow engine; failure rolls everything back. The `FAILED` marker is written in a separate transaction afterwards.
3. `passport_id` consistency (BR-02) is asserted in services and covered by tests.
4. Monetary invariants (`line_total = qty × unit_price`, `subtotal = Σ lines`, `total = subtotal + tax`) are validated in services before insert for quotations and POs, and recorded as VR-03 results for invoices.
5. Status columns are changed only through the workflow/approval/exception services, never directly by routers.
6. Unique and partial unique indexes are the final safeguard against duplicate processing; services catch `IntegrityError` and convert it into an idempotent response or a `409`.
7. Uploaded files are stored outside any web-served directory, referenced by `stored_filename`; deleting a DB row never silently orphans a file because rows are not deleted.
8. Audit logs are append-only.

## 11. Duplicate Detection Strategy

Duplicate detection uses layered checks. None is sufficient alone, so a miss at one level is covered by others, and humans decide the ambiguous cases.

| Level | When | Query / key | Result |
|---|---|---|---|
| **0 – Exact repeat upload** | At upload, before storing | Partial unique `ux_invoice_po_hash (purchase_order_id, file_hash) WHERE status <> 'REJECTED'` | Idempotent: return the existing invoice, create nothing (BR-31). |
| **1 – Identical file elsewhere** | Verification (VR-12) | `file_hash` equal on another non-rejected invoice (any PO) | `DUPLICATE_INVOICE` (HIGH). |
| **2 – Same business document** | Verification (VR-12) | Same PO vendor + same `invoice_number_normalised` on another non-rejected invoice | `DUPLICATE_INVOICE` (HIGH). |
| **3 – Probable resubmission** | Verification (VR-12) | Same vendor + same `total_minor` + `invoice_date` within `POSSIBLE_DUPLICATE_DATE_WINDOW_DAYS` and a different invoice number | `POSSIBLE_DUPLICATE_INVOICE` (MEDIUM). |
| **PO-level** | Verification (VR-13) | Another active invoice already exists for the PO | `PO_ALREADY_INVOICED` (HIGH). |

**Normalising invoice numbers:** casefold; strip spaces and punctuation (`- _ / .`); remove leading zeros of digit-only segments; keep alphanumerics. `NW/2026/0118` and `nw-2026-118` normalise identically.

**Limitations (also shown to reviewers):**
1. Reformatted numbers, extraction slips (`0`/`O`, `1`/`l`) or a different numbering scheme evade level 2.
2. Re-scanned or re-exported copies of the same invoice have a different hash and evade level 1.
3. Level 3 is heuristic and can miss a duplicate whose amount or date was altered, and can flag legitimate recurring invoices.
4. The same invoice number from two different vendors is legitimate, so the vendor is part of the key.
5. Legitimate re-issues, corrected invoices and credit notes can look like duplicates – the reviewer decides.
6. A vendor mismatch (wrong supplier name on the document) prevents vendor-keyed checks; the supplier-mismatch exception covers this case.
7. Only invoices inside ZYVEX are compared; invoices processed elsewhere are invisible.

## 12. Idempotency and Retry Avoidance

| Mechanism | Where | Protects against |
|---|---|---|
| `ux_invoice_po_hash` partial unique index | invoices | repeated upload / double click |
| `Idempotency-Key` + `idempotency_keys` | create, upload, decision endpoints | client/network retries; same key + same body returns the stored response; same key + different body → `422` |
| `UNIQUE (passport_id)` on `purchase_requests`, `purchase_orders`, `workflow_runs`, `payment_ready_records`; `UNIQUE (invoice_id)` on `payment_ready_records` | those tables | duplicate request/PO/run/payment-ready creation on retry |
| Partial unique `ux_approval_open_po`, `ux_approval_open_invoice` | approvals | two open approvals for the same subject |
| Partial unique `ux_exception_open_dedupe` | exceptions | duplicate exceptions when verification is re-run or a step is retried |
| Partial unique `ux_quotation_one_selected`; `UNIQUE (purchase_request_id, vendor_id, quote_reference)` | quotations | double selection; double quotation entry |
| `workflow_runs.version`, `approvals.version` | engine / approval service | concurrent or stale transitions (`409`) |
| State checks before acting (e.g. approval must be `PENDING`) | services | second decision on the same approval |

On `IntegrityError` the service re-reads the existing record and returns it (idempotent success) when the request is equivalent, otherwise raises `409`.

## 13. Migration Considerations

- **MVP:** schema created by script; schema changes during development are applied by deleting `zyvex.db` and re-initialising (acceptable before first real data).
- **If the schema must change after data exists:** adopt **Alembic** (optional dependency, PD-23) with `render_as_batch=True`, which is needed because SQLite supports only limited `ALTER TABLE`. Add columns as nullable first, backfill, then tighten.
- **Enum changes:** `CHECK` constraints on SQLite cannot be altered in place; the batch mode table-rebuild handles this. Alternatively move enum validation to the application layer and drop the CHECK for that column.
- **PostgreSQL later:** SQLAlchemy models are portable. Replace integer paise with `NUMERIC(14,2)` only if desired; change `*_json` columns to `JSONB`; partial indexes are supported natively; use a real queue instead of background tasks. No data-model redesign is needed for this move.
- **Backups:** copy `zyvex.db` (and `storage/`) while the app is stopped, or use SQLite's online backup API.

# ZYVEX – Architecture

> Work, without the chaos. · Team TuringTesters · Track: Automation · Problem statement B1

ZYVEX is a **modular monolith**: one React single-page application talking over REST to one FastAPI process, backed by one SQLite database and a local folder for uploaded PDFs. The only external service is the Google Gemini API.

Companion documents: behaviour and rules → [PROJECT_SPEC.md](PROJECT_SPEC.md); tables → [DATABASE.md](DATABASE.md); libraries → [TECH_STACK.md](TECH_STACK.md); screens → [UI_DESIGN.md](UI_DESIGN.md); work plan → [TASKS.md](TASKS.md).

## 1. Principles and Constraints

1. **Simple over clever.** No microservices, queues, caches, agent frameworks or vector stores. Everything runs with two commands (backend, frontend).
2. **One owner for workflow state.** Only the workflow engine changes step/status; everything else asks it to.
3. **Rules are code, AI is a reader.** Gemini extracts fields. Matching, money arithmetic, duplicate detection and routing are deterministic Python.
4. **Evidence everywhere.** Every automated flag stores structured evidence and a template-generated reason.
5. **Backend enforces security.** Role checks in route dependencies, separation-of-duties checks in services.
6. **Idempotent by construction.** Database unique constraints back every retry-sensitive operation.
7. **Feasible for two people** ([§18](#18-feasibility-for-a-two-person-team)).

## 2. High-Level Architecture

```mermaid
flowchart LR
    subgraph Browser["Browser"]
        UI["React SPA - Vite, JSX"]
    end
    subgraph Backend["FastAPI modular monolith"]
        direction TB
        API["Routers - REST under /api/v1"]
        AUTH["Auth and role dependencies"]
        SVC["Domain services - procurement, invoice, approval, exception, audit, dashboard"]
        WF["Workflow engine and Request Passport"]
        EXT["Extraction service"]
        VER["Verification and rule engine"]
        ORM["SQLAlchemy models and sessions"]
        API --> AUTH --> SVC
        SVC --> WF
        SVC --> EXT
        SVC --> VER
        WF --> ORM
        SVC --> ORM
    end
    DB[("SQLite - zyvex.db")]
    FS[("Local file storage - backend/storage")]
    GEM["Google Gemini API"]
    PDF["PyMuPDF - in process"]
    UI -->|"JSON and multipart over HTTP"| API
    ORM --> DB
    EXT --> FS
    EXT --> PDF
    EXT -->|"invoice text plus JSON schema"| GEM
```

**In plain English.** The browser only ever talks to the REST API. Each request passes authentication and role checks, then reaches a domain service. Services never change workflow state directly; they call the workflow engine, which updates the database and writes the audit log in one transaction. When an invoice arrives, the extraction service stores the PDF, reads its text with PyMuPDF, and asks Gemini to return fields as JSON. The verification engine then compares those fields with the purchase order using ordinary Python code. Gemini is the only thing outside the machine, and nothing it says can approve or reject anything.

## 3. Repository Layout

(The same structure appears in [README.md](README.md); keep them identical.)

```
zyvex/
├── README.md  PROJECT_SPEC.md  FEATURES.md  TECH_STACK.md
├── ARCHITECTURE.md  DATABASE.md  UI_DESIGN.md  TASKS.md
├── .gitignore
├── backend/
│   ├── app/
│   │   ├── main.py                 # FastAPI app, CORS, router registration, startup tasks
│   │   ├── core/
│   │   │   ├── config.py           # the only place environment variables are read
│   │   │   ├── database.py         # engine, session factory, SQLite PRAGMAs
│   │   │   ├── security.py         # password hashing, JWT create/decode
│   │   │   ├── deps.py             # get_db, get_current_user, require_roles
│   │   │   ├── errors.py           # ApiError, exception handlers, error codes
│   │   │   └── logging.py
│   │   ├── models/                 # SQLAlchemy models + enums.py
│   │   ├── schemas/                # Pydantic request/response models + extraction.py
│   │   ├── routers/                # auth, users, vendors, purchase_requests, quotations,
│   │   │                           # purchase_orders, invoices, approvals, exceptions,
│   │   │                           # passports, payment_ready, audit, dashboard, health
│   │   ├── services/
│   │   │   ├── workflow_engine.py
│   │   │   ├── passport_service.py
│   │   │   ├── procurement_service.py
│   │   │   ├── invoice_service.py
│   │   │   ├── extraction_service.py
│   │   │   ├── verification_service.py
│   │   │   ├── approval_service.py
│   │   │   ├── exception_service.py
│   │   │   ├── audit_service.py
│   │   │   └── dashboard_service.py
│   │   └── utils/                  # money.py, text_normalise.py, files.py, idempotency.py
│   ├── scripts/                    # init_db.py, seed_demo.py, make_sample_invoices.py
│   ├── tests/                      # unit/, integration/, fixtures/invoices/
│   ├── storage/                    # uploaded PDFs (git-ignored)
│   ├── requirements.txt  requirements-dev.txt  .env.example
└── frontend/
    ├── src/
    │   ├── api/                    # apiClient.js (fetch wrapper) + one file per resource
    │   ├── auth/                   # AuthContext, ProtectedRoute, role helpers
    │   ├── components/             # StatusBadge, MoneyText, DataTable, EmptyState, ErrorBanner, ...
    │   ├── pages/                  # one folder per page in UI_DESIGN.md
    │   ├── hooks/                  # usePolling, useAsync
    │   ├── utils/                  # formatMoney.js, formatDate.js, statusMaps.js
    │   ├── styles/                 # tokens.css, base.css
    │   ├── App.jsx  main.jsx
    ├── index.html  package.json  vite.config.js  .env.example
```

## 4. Frontend Architecture

| Aspect | Decision |
|---|---|
| Framework | React with JSX, built by Vite (PD-19). |
| Routing | `react-router-dom`; every route except `/login` is wrapped in `ProtectedRoute`; routes list in [UI_DESIGN.md §3](UI_DESIGN.md#3-navigation-structure). |
| State | Local component state plus one `AuthContext` (current user, token). No global store library. |
| API access | `api/apiClient.js` wraps `fetch`: adds `Authorization: Bearer`, parses the standard error format, attaches an `Idempotency-Key` (a UUID per submit action) to create/upload/decision calls, and on `401` clears the session and redirects to login. |
| Server data | Loaded in page components with a small `useAsync` hook; invoice processing uses `usePolling` (every 2 s while status ∈ {`UPLOADED`,`EXTRACTING`}). |
| Role-aware UI | `can(user, action)` helper hides or disables controls. This is **usability only**; the backend is authoritative. |
| Presentation helpers | `statusMaps.js` maps every status to a label and badge tone; `formatMoney.js` converts paise to `₹10,00,000.00` using `Intl.NumberFormat('en-IN')`; no money arithmetic is performed in the browser (it displays server-computed values). |
| Forms | Controlled components with client-side checks for convenience; server validation is authoritative and field errors from `422` are displayed inline. |
| Components | Shared, small, presentational: `StatusBadge`, `MoneyText`, `DataTable`, `EvidencePanel`, `StageTracker`, `Timeline`, `EmptyState`, `LoadingState`, `ErrorBanner`, `ConfirmDialog`. |

## 5. Backend Architecture

### 5.1 Layers

| Layer | Responsibility | Must not |
|---|---|---|
| **Routers** (`routers/`) | HTTP concerns: parse input into Pydantic schemas, declare `require_roles`, call one service function, shape the response. | Contain business rules or write status fields. |
| **Services** (`services/`) | Business rules, permission checks that depend on data (separation of duties), orchestration, transactions. | Import from routers or know about HTTP. |
| **Workflow engine** | Owns `workflow_runs`, passport status, step transitions, dependency fields. | Be bypassed. |
| **Models** (`models/`) | SQLAlchemy 2.x mapped classes, constraints, indexes. | Contain logic beyond simple helpers. |
| **Schemas** (`schemas/`) | Pydantic models: API contracts and the `ExtractedInvoice` AI contract. | – |
| **Utils** | Pure functions: money (`Decimal` ↔ paise), text normalisation, file validation, idempotency helpers. | Touch the database. |

Dependency direction: `routers → services → (workflow_engine, models, utils)`. Services may call each other only in the order *procurement/invoice → verification/exception/approval → workflow engine → audit*. The audit service has no dependencies on other services.

### 5.2 Module map

| Module | Services | Tables owned |
|---|---|---|
| Identity | `security.py`, `deps.py`, users router | `users`, `departments` |
| Procurement | `procurement_service`, `passport_service` (creation) | `purchase_requests`, `purchase_request_items`, `vendors`, `quotations`, `quotation_items`, `purchase_orders`, `purchase_order_items` |
| Finance | `invoice_service`, `extraction_service`, `verification_service` | `invoices`, `invoice_items`, `payment_ready_records` |
| Shared workflow | `workflow_engine`, `passport_service` | `request_passports`, `workflow_runs` |
| Governance | `approval_service`, `exception_service`, `audit_service` | `approvals`, `approval_comments`, `exceptions`, `audit_logs` |
| Reporting | `dashboard_service` | none (read-only queries) |
| Platform | `utils/idempotency.py` | `idempotency_keys` |

## 6. Procurement Module

**Responsibilities:** purchase requests, vendors, quotations and comparison, supplier selection, PO generation, PO submission.

| Function (service) | Business rules enforced | Workflow call |
|---|---|---|
| `create_request` | items ≥ 1, quantities > 0 | `passport_service.open_passport` + `engine.start_run` → `REQUEST_SUBMITTED` |
| `accept_request` / `reject_request` | Procurement role; reason required for reject | `engine.apply(PROCUREMENT_ACCEPTED / REQUEST_REJECTED)` |
| `create_vendor` | unique normalised name (FR-VEN-02) | – |
| `add_quotation` | request in `PROCUREMENT_REVIEW`; BR-12 arithmetic; vendor `ACTIVE` | – |
| `build_comparison` | read-only; lowest total flagged | – |
| `select_quotation` | BR-14; sets others `NOT_SELECTED` | `engine.apply(SUPPLIER_SELECTED)` |
| `generate_po` | copies lines/totals from the selected quotation; one per passport | – (step is already `PO_PREPARATION`) |
| `submit_po` | PO `DRAFT`; creates approval through `approval_service` | `engine.apply(PO_SUBMITTED)` |

## 7. Finance Module

**Responsibilities:** invoice intake, extraction orchestration, verification, payment-ready record creation.

| Function (service) | Behaviour |
|---|---|
| `invoice_service.upload` | Validate file (BR-30) → compute hash → idempotency check (BR-31) → store file → create invoice `UPLOADED` → `engine.apply(INVOICE_UPLOADED)` → schedule background `process_invoice` → return `202`. |
| `invoice_service.process_invoice` (background) | Runs extraction then verification in sequence ([§9](#9-ai--document-extraction-service), [§10](#10-validation-and-rule-engine)). Uses its own DB session; never holds a write transaction during the Gemini call. |
| `invoice_service.reprocess` | Allowed for `EXTRACTION_FAILED`; increments attempts; same pipeline. |
| `invoice_service.enter_missing_fields` | BR-34: only null fields; audited; triggers re-verification. |
| `invoice_service.reject` | Marks `REJECTED`, cancels open approval, resolves exceptions `REJECTED_INVOICE`/`SUPERSEDED`, `engine.apply(INVOICE_REJECTED)`. |
| `invoice_service.finalise_payment_ready` | Single place that creates `payment_ready_records` (BR-08, BR-09). Called by the engine after clean verification or an approval. |

## 8. Shared Workflow Engine and Request Passport

The engine is a small, explicit state machine in `workflow_engine.py`. There is no generic workflow framework and no visual designer.

### 8.1 Design

- **Transition table** in code: `(current_step, event) → (next_step, run_status, waiting_on_department, waiting_reason)`, with optional guard functions. It mirrors [PROJECT_SPEC.md §11.2](PROJECT_SPEC.md#112-transition-table).
- **`apply(passport_id, event, actor, payload)`** loads the run, checks the guard and the optimistic `version`, performs the allowed side effects (status of related records, creating the next artefact), updates the run and passport, appends an audit event, and commits once.
- **Side effects live in the engine call, not in routers**, so a transition and its data change are atomic.
- **Invalid event for the current step** → `409 INVALID_TRANSITION`; nothing is written.
- **Failure handling:** if a step raises, the transaction rolls back; then a second short transaction sets `status = FAILED`, `last_error`, `failed_at` and creates a `WORKFLOW_ERROR` exception (deduplicated by key). Data from earlier committed steps (e.g., the stored PDF) is untouched.
- **Retry:** `retry(passport_id, actor)` requires `FAILED`, increments `retry_count`, sets `ACTIVE`, writes `WORKFLOW_RETRIED`, and re-invokes the failed step. Steps check existing rows first and rely on unique constraints, so repeating a step cannot create duplicates (BR-52).
- **Dependencies:** each transition sets `waiting_on_department_id` and `waiting_reason`; clarification requests override them with the addressed department until answered (BR-25).

### 8.2 Complete Procure-to-Pay workflow

```mermaid
flowchart TD
    A["Employee submits purchase request"] --> B["System creates Request Passport and workflow run"]
    B --> C{"Procurement accepts?"}
    C -->|"No"| X1["Request rejected - workflow closed"]
    C -->|"Yes"| D["Add vendors and quotations"]
    D --> E["Compare quotations and select supplier"]
    E --> F["Generate purchase order from selected quotation"]
    F --> G["Submit PO for approval"]
    G --> H{"Manager decision on PO"}
    H -->|"Reject"| F
    H -->|"Clarify"| H2["Requester or addressed department answers"]
    H2 --> H
    H -->|"Approve"| I["PO approved - waiting on Finance"]
    I --> J["Finance uploads invoice against the PO"]
    J --> K["Extract text and fields, validate schema"]
    K --> L["Verify against PO and check duplicates"]
    L --> M{"Any findings?"}
    M -->|"No"| P["Create payment-ready record - auto verified"]
    M -->|"Yes"| N["Raise exceptions and one invoice approval"]
    N --> O{"Manager decision on exceptions"}
    O -->|"Approve"| Q["Create payment-ready record - approved with exceptions"]
    O -->|"Reject"| I
    O -->|"Clarify"| N
    P --> Z["Workflow completed - no payment is executed"]
    Q --> Z
```

**In plain English.** A request enters Procurement, which gathers quotations, chooses a supplier and drafts a purchase order. A Manager must approve the order; a rejection sends it back to Procurement. After approval the workflow waits on Finance for the invoice. Finance uploads the invoice, ZYVEX reads and verifies it, and if nothing is wrong the payment-ready record is created automatically. If anything is wrong, exceptions and a single approval are raised and a Manager decides. Rejecting an invoice returns the workflow to "awaiting invoice" so a corrected invoice can be uploaded. The workflow always ends at a payment-ready record; no money moves.

### 8.3 Request Passport lifecycle

```mermaid
flowchart LR
    P(["Passport ZVX-YYYY-NNNNNN created with the request"])
    S1["REQUEST_SUBMITTED - purchase request and items"]
    S2["PROCUREMENT_REVIEW - vendors and quotations"]
    S3["PO_PREPARATION - selected quotation and draft PO"]
    S4["PO_APPROVAL - PO approval and comments"]
    S5["AWAITING_INVOICE - PO approved, waiting on Finance"]
    S6["INVOICE_PROCESSING - invoice, extraction, verification"]
    S7["EXCEPTION_REVIEW - exceptions and invoice approval"]
    S8["PAYMENT_READY - payment-ready record"]
    C(["Passport COMPLETED"])
    AL[("audit_logs")]
    P --> S1 --> S2 --> S3 --> S4 --> S5 --> S6
    S6 -->|"findings"| S7
    S6 -->|"clean"| S8
    S7 -->|"approved"| S8
    S7 -->|"invoice rejected"| S5
    S8 --> C
    AL -.->|"every event carries the passport ID"| P
```

**In plain English.** The passport is created together with the request and keeps its number forever. As the request moves through the eight workflow steps, each new record (quotations, purchase order, approvals, invoice, exceptions, payment-ready record) is stamped with the same passport ID. The passport page assembles those records and the audit log into one continuous view. The passport status changes only at the end (`COMPLETED`), or on rejection or cancellation.

### 8.4 Passport service

- `open_passport(user, title)` → inserts the passport, derives `passport_no` after flush, returns it.
- `get_passport_view(passport_no, user)` → header, stage tracker (derived from `current_step` and `status`), dependency banner, linked records (role-filtered per [PROJECT_SPEC.md §7](PROJECT_SPEC.md#7-user-roles-and-permissions)), approvals, exceptions, payment-ready record, timeline.

## 9. AI / Document Extraction Service

`extraction_service.py` has three small parts.

1. **PDF reader (PyMuPDF).** Opens the file, rejects encrypted or unparsable PDFs, returns page count and concatenated text. Fewer than `MIN_EXTRACTABLE_TEXT_CHARS` characters → `INVALID_DOCUMENT` (BR-33). OCR is not used (PD-10).
2. **Gemini client wrapper.** A single function `extract_invoice_fields(text) -> RawModelResponse`, using the official `google-genai` SDK with a JSON MIME type and a response schema, a fixed instruction, low temperature, request timeout and `GEMINI_MODEL` from configuration. The instruction states: extract only what is printed; never infer, calculate or correct; use `null` when absent; list any field you are unsure about in `uncertain_fields`. The wrapper is the only code that imports the Gemini SDK, so tests replace it with a fake.
3. **Parser/validator.** Converts the response text to the Pydantic `ExtractedInvoice` model.

`ExtractedInvoice` (schemas/extraction.py): `supplier_name`, `supplier_tax_id`, `invoice_number`, `invoice_date`, `po_reference`, `currency`, `subtotal`, `tax_amount`, `total_amount`, `line_items[]` (`description`, `quantity`, `unit_price`, `line_total`), `uncertain_fields[]`. All keys must be present but may be `null`; monetary values arrive as strings and are parsed with `Decimal`, then converted to integer paise by `utils/money.py`; dates are parsed strictly.

**Reliability handling**
- Empty/`None` response text (including output-token truncation), non-JSON, wrong types, absent keys → failure (BR-32). The raw response is stored on the invoice even when invalid.
- Retries: up to `GEMINI_MAX_RETRIES` with a short back-off; then `EXTRACTION_FAILED` exception and the run is `FAILED` (retryable).
- The Gemini call happens **outside** any open database write transaction, so SQLite is never locked during network latency.
- Invoice text is untrusted input. It may contain instructions aimed at the model; the output is only ever data validated by Pydantic and then by rules. Nothing the model returns triggers an action.
- Privacy: invoice text is sent to the Gemini API (README warns to use synthetic data).

## 10. Validation and Rule Engine

`verification_service.py` is a pure-Python pipeline over `(invoice, invoice_items, purchase_order, po_items, vendor, other_invoices)`.

- Each rule is a small function returning `RuleResult(rule_id, status, message, inputs, findings[])`. Rules and categories are in [PROJECT_SPEC.md §13.3](PROJECT_SPEC.md#133-invoice-verification-rules-rule-catalogue).
- **Phase A** (VR-01) gates **Phase B** (VR-02..VR-13). All Phase B rules run even if one fails, so the reviewer sees every finding at once.
- All arithmetic uses integers (paise) or `Decimal`. Percentages are computed with `Decimal` and stored as strings.
- Text matching uses `utils/text_normalise.py` and stdlib `difflib` (PD-16).
- Output is stored in `invoices.verification_json`; each finding is turned into an exception by `exception_service` with a template reason and `evidence_json`.

```mermaid
flowchart TD
    U["Upload PDF with selected approved PO"] --> V{"File valid - type, size, pages, encryption?"}
    V -->|"No"| R1["Reject upload with 4xx - nothing stored - audit event"]
    V -->|"Yes"| H{"Same file already uploaded for this PO?"}
    H -->|"Yes"| R2["Return existing invoice - no new record"]
    H -->|"No"| S["Store file, create invoice as UPLOADED, return 202"]
    S --> T["Background job: extract text with PyMuPDF"]
    T --> T2{"Enough text?"}
    T2 -->|"No"| E1["Exception INVALID_DOCUMENT"]
    T2 -->|"Yes"| G["Call Gemini with JSON schema"]
    G --> G2{"Valid JSON matching the Pydantic schema?"}
    G2 -->|"No - retries left"| G
    G2 -->|"No - retries exhausted"| E2["Exception EXTRACTION_FAILED - run FAILED"]
    G2 -->|"Yes"| A{"Phase A - required fields present?"}
    A -->|"No"| E3["Exception MISSING_INFORMATION"]
    A -->|"Yes"| B["Phase B - rules VR-02 to VR-13"]
    B --> C{"Any rule failed?"}
    C -->|"No"| OK["Invoice VERIFIED - payment-ready record created"]
    C -->|"Yes"| X["One exception per finding with reason and evidence"]
    X --> AP["One invoice approval created and assigned"]
    AP --> M{"Manager decision"}
    M -->|"Approve"| OK2["Exceptions resolved - payment-ready record created"]
    M -->|"Reject"| RJ["Invoice REJECTED - workflow back to AWAITING_INVOICE"]
    M -->|"Clarify"| CL["Wait for answer from addressed user or department"]
    CL --> M
    E1 --> FX["Finance rejects the invoice and uploads a replacement"]
    E2 --> FY["Finance reprocesses later"]
    FY --> T
    E3 --> FZ["Finance enters the missing fields"]
    FZ --> A
```

**In plain English.** An upload is checked before anything is stored; an exact repeat simply returns the earlier record. Processing then happens in the background: read the PDF text, ask Gemini for structured fields, and validate the answer. Problems at this stage (unreadable file, Gemini failure, missing fields) become *fix-required* exceptions that Finance can resolve without a manager. Complete data goes through the rule checks. A clean result becomes a payment-ready record automatically; any failed rule creates evidence-backed exceptions and one approval for a Manager, who approves, rejects or asks for clarification.

## 11. Governance Services

### 11.1 Approval service
- `create_po_approval(po, requested_by, assignee=None)` and `create_invoice_approval(invoice, exceptions)` insert `approvals` rows; partial unique indexes prevent a second open approval for the same subject.
- `decide(approval_id, actor, decision, comment, expected_version)`:
  1. Load approval; if not `PENDING` → idempotent return when the same decision was already recorded by the same actor, otherwise `409 APPROVAL_NOT_PENDING`.
  2. Authority check: role `MANAGER`; assignee or pool (BR-23); **separation of duties** (BR-20/21); Admin refused (BR-22). Failures raise `403` (`FORBIDDEN` or `SELF_APPROVAL_NOT_ALLOWED`) and are audited.
  3. Comment rules (BR-24).
  4. Set status/decider/time, bump `version`, write a `DECISION_NOTE`.
  5. Call `workflow_engine.apply(PO_APPROVED | PO_REJECTED | EXCEPTIONS_APPROVED | INVOICE_REJECTED, ...)` in the same transaction.
- `request_clarification(approval_id, actor, text, to_user=None, to_department=None)` → status `CLARIFICATION_REQUESTED`; the engine updates the dependency to the addressed department.
- `respond_clarification(approval_id, actor, text)` → comment of type `CLARIFICATION_RESPONSE`, status back to `PENDING`.
- Approval history = `approvals` row + ordered `approval_comments`.

### 11.2 Exception service
- `raise_findings(invoice, rule_results)` creates one exception per finding with: category, severity, `requires_approval`, deterministic `reason` from a template, `evidence_json`, `dedupe_key`; inserts are guarded by `ux_exception_open_dedupe`; an existing open exception with the same key is reused (retry safe).
- Routes assignment per [PROJECT_SPEC.md §13.4](PROJECT_SPEC.md#134-exceptions-classes-routing-severity): review-required → one invoice approval (Manager pool); fix-required → exception-level assignment (Finance or Admin pool).
- `resolve(exception, resolution, actor, note)` enforces `status/resolution` pairing.
- `assign(exception_or_approval, user_or_role)` for Admin/Manager.
- Queries for the Exception Centre (filters: status, category, severity, department, assignee).
- Reason templates live in one module so wording stays consistent and testable.
- Optional: `ai_summary` generator (off by default) clearly marked as non-evidence.

### 11.3 Audit service
- `log(event_type, passport_id, actor, entity, summary, details)` appends to `audit_logs` in the caller's transaction, so an action and its audit row succeed or fail together. Security-relevant refusals (403) are logged in a separate short transaction.
- Event types are constants (`REQUEST_CREATED`, `QUOTATION_ADDED`, `SUPPLIER_SELECTED`, `PO_SUBMITTED`, `PO_APPROVED`, `INVOICE_UPLOADED`, `INVOICE_UPLOAD_REJECTED`, `INVOICE_EXTRACTION_SUCCEEDED`, `INVOICE_EXTRACTION_FAILED`, `INVOICE_FIELD_ENTERED_MANUALLY`, `EXCEPTION_RAISED`, `EXCEPTION_RESOLVED`, `APPROVAL_DECIDED`, `CLARIFICATION_REQUESTED`, `PAYMENT_READY_CREATED`, `WORKFLOW_FAILED`, `WORKFLOW_RETRIED`, `ACCESS_DENIED`, `LOGIN_FAILED`, `USER_CREATED`, …).
- No update/delete functions exist.

### 11.4 Dashboard service
Read-only SQL aggregates, all derived from real rows (FR-DASH-02): total passports; active runs (`ACTIVE`, `WAITING_FOR_HUMAN`, `FAILED`); pending approvals (`PENDING`, `CLARIFICATION_REQUESTED`); open exceptions; completed runs; and department-wise activity = per department (a) runs currently waiting on it, (b) open exceptions/approvals assigned to roles of that department, (c) audit events in the last 7 days by its users.

## 12. Error Handling

Standard response body for every non-2xx result:

```json
{ "error": { "code": "SELF_APPROVAL_NOT_ALLOWED",
             "message": "You cannot approve a purchase order that you created.",
             "details": {}, "request_id": "b3f1..." } }
```

| HTTP | Code(s) | Meaning |
|---|---|---|
| 401 | `UNAUTHENTICATED`, `TOKEN_EXPIRED` | Missing/invalid token, inactive user |
| 403 | `FORBIDDEN`, `SELF_APPROVAL_NOT_ALLOWED` | Role or separation-of-duties violation |
| 404 | `NOT_FOUND` | Unknown ID |
| 409 | `INVALID_TRANSITION`, `APPROVAL_NOT_PENDING`, `STALE_VERSION`, `CONFLICT` | State conflict or concurrent change |
| 413 | `FILE_TOO_LARGE` | Upload larger than `MAX_UPLOAD_MB` |
| 422 | `VALIDATION_ERROR`, `FILE_INVALID`, `IDEMPOTENCY_KEY_REUSED` | Invalid input (field-level `details`) |
| 500 | `INTERNAL_ERROR` | Unexpected; message is generic, `request_id` links to the server log |

Principles: services raise `ApiError(code, message, status, details)`; one exception handler formats it; unexpected exceptions are logged with stack trace and a `request_id`; internal details and stack traces never reach the client. Background-job failures cannot return HTTP errors, so they are recorded on the invoice/run (`extraction_error`, `last_error`), raised as exceptions, and shown in the UI. Gemini errors are never surfaced to users as raw SDK messages.

## 13. Authentication and Authorisation Flow

1. `POST /auth/login` (e-mail + password). Look up the active user; verify the bcrypt hash; on failure return a generic `401` and audit `LOGIN_FAILED`.
2. Issue a signed JWT (HS256, secret from `SECRET_KEY`) with `sub` (user ID) and `exp` (`ACCESS_TOKEN_EXPIRE_MINUTES`). No refresh token (PD-12).
3. The SPA keeps the token in `sessionStorage` and sends `Authorization: Bearer <token>`.
4. `deps.get_current_user` decodes the token **and loads the user from the database on every request**, so deactivation and role changes take effect immediately; the role in the token is not trusted.
5. `deps.require_roles(*roles)` is attached to each route; mismatch → `403 FORBIDDEN` and an `ACCESS_DENIED` audit event.
6. Services perform **object-level** checks that depend on data: separation of duties (BR-20..22), assignee/pool rules (BR-23), "own request" cancellation, clarification responder rules, invoice-document visibility (§7 of the spec).
7. The invoice download endpoint streams the file only after steps 4–6; files are never exposed through a static route.
8. Optional hardening (not required): simple in-memory login-attempt throttling.

## 14. Database Interaction

- SQLAlchemy 2.x with one `SessionLocal`; a `get_db` dependency yields a session per request.
- **Unit of work:** a service function (or `engine.apply`) owns the transaction: it commits once at the end and rolls back on any exception.
- Background tasks create their own session; they re-load rows by ID rather than reusing request objects.
- SQLite PRAGMAs (`foreign_keys`, `WAL`, `busy_timeout`) are applied via an engine `connect` event.
- `IntegrityError` from unique/partial-unique indexes is caught in the service and converted into an idempotent response or `409` ([DATABASE.md §12](DATABASE.md#12-idempotency-and-retry-avoidance)).
- No raw SQL except dashboard aggregates (still parameterised).

## 15. API Communication

REST + JSON under `/api/v1`, OpenAPI docs at `/docs`. Multipart only for invoice upload. Lists support `limit`/`offset` and simple filters. Money values are integer paise (`*_minor`) with `currency`; dates are ISO 8601.

| Area | Endpoints | Roles (see spec §7) |
|---|---|---|
| Health/Auth | `GET /health` · `POST /auth/login` · `GET /auth/me` | public / public / any |
| Users | `GET/POST /users` · `PATCH /users/{id}` · `GET/POST /departments` | Admin |
| Vendors | `GET /vendors` · `POST /vendors` · `GET/PATCH /vendors/{id}` | read: any; write: Procurement, Admin |
| Requests | `POST/GET /purchase-requests` · `GET /purchase-requests/{id}` · `POST …/{id}/accept` · `…/reject` · `…/cancel` | create: Proc/Fin/Mgr; accept/reject: Procurement |
| Quotations | `POST/GET /purchase-requests/{id}/quotations` · `GET …/{id}/quotation-comparison` · `POST /quotations/{id}/select` | Procurement (write) |
| Purchase orders | `POST /purchase-requests/{id}/purchase-order` · `GET /purchase-orders` · `GET/PATCH /purchase-orders/{id}` · `POST …/{id}/submit` · `POST …/{id}/reopen` | Procurement (write) |
| Invoices | `POST /invoices` (multipart: `file`, `purchase_order_id`) · `GET /invoices` · `GET /invoices/{id}` · `GET …/{id}/file` · `POST …/{id}/reprocess` · `PATCH …/{id}/missing-fields` · `POST …/{id}/reject` | Finance (write); Manager may reject; read per §7 |
| Approvals | `GET /approvals` · `GET /approvals/{id}` · `POST …/{id}/approve` · `…/reject` · `…/request-clarification` · `…/respond-clarification` · `POST …/{id}/assign` | Manager (decide); Admin/Manager (assign); responders per §7 |
| Exceptions | `GET /exceptions` · `GET /exceptions/{id}` · `POST …/{id}/assign` | read: any (financial detail per §7); assign: Admin, Manager |
| Passports | `GET /passports` · `GET /passports/{passport_no}` · `GET …/{passport_no}/timeline` · `POST …/{passport_no}/retry` | read: any; retry: Admin / stage owner |
| Payment-ready | `GET /payment-ready-records` · `GET …/{id}` | Finance, Manager, Admin (full) |
| Audit | `GET /audit-logs` | Admin, Manager |
| Dashboard | `GET /dashboard/summary` | any |

Mutating create/upload/decision endpoints accept `Idempotency-Key`. There is **no** endpoint that executes or exports a payment.

## 16. Data Flow – Key Journeys

**Request creation.** SPA form → `POST /purchase-requests` → router validates schema → `create_request` opens passport, inserts request + items, starts run (`REQUEST_SUBMITTED`, waiting on Procurement), writes audit → commit → response with passport number.

**Invoice upload and processing.** SPA `POST /invoices` (file + PO ID) → validation, hash, idempotency check, file stored, invoice `UPLOADED`, `INVOICE_UPLOADED` transition, background task scheduled → `202` with invoice ID → SPA polls `GET /invoices/{id}` → background: PyMuPDF → Gemini → Pydantic → Phase A/B rules → exceptions/approval **or** payment-ready record, each phase committed, each with audit events → polling shows the final status.

**Approval decision.** SPA `POST /approvals/{id}/approve` with comment → `require_roles(MANAGER)` → service authority checks → status update + engine transition + audit in one transaction → response; SPA refreshes the queue and passport.

## 17. Concurrency and Background Processing

- Invoice processing uses FastAPI `BackgroundTasks` (PD-11): no queue to run. Because tasks vanish on restart, a startup routine sets invoices stuck in `EXTRACTING` beyond a timeout to `EXTRACTION_FAILED` so Finance can reprocess them.
- SQLite allows one writer at a time. Transactions are short; the Gemini call is made with no transaction open; `busy_timeout` absorbs brief contention.
- Optimistic `version` columns detect concurrent decisions/transitions; the loser receives `409 STALE_VERSION` and the UI refreshes.
- Upgrade path (not needed for MVP): a real task queue and PostgreSQL ([DATABASE.md §13](DATABASE.md#13-migration-considerations)).

## 18. Feasibility for a Two-Person Team

| Concern | Why it is manageable |
|---|---|
| Technology count | Four runtime pieces: React, FastAPI, SQLite, Gemini. Nothing to deploy beyond two processes. |
| Backend size | ~10 services, ~14 routers, 19 tables – mostly CRUD plus one state machine and one rule pipeline. |
| Hardest parts | Workflow engine transitions, verification rules, extraction reliability – all pure Python and unit-testable without the UI. |
| Parallel work | Backend and frontend separate cleanly along the API contract (see [TASKS.md §11](TASKS.md#11-suggested-work-split-for-two-members)). |
| Deferred complexity | OCR, multi-currency, partial invoices, multi-level approvals, notifications are explicitly out of scope. |

## 19. Logging and Observability (minimal)

Structured application logs (level, time, `request_id`, user ID, route, duration) to stdout; business events go to `audit_logs`; Gemini calls log model, attempt number and outcome, **never** API keys or full invoice text. No metrics stack in the MVP.

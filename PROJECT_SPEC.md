# ZYVEX – Project Specification

> **Work, without the chaos.**
> Team: **TuringTesters** · Track: **Automation** · Problem statement: **B1 – Replace a department, not a task**

This is the functional and product source of truth for ZYVEX. All other documents ([README](README.md), [FEATURES](FEATURES.md), [TECH_STACK](TECH_STACK.md), [ARCHITECTURE](ARCHITECTURE.md), [DATABASE](DATABASE.md), [UI_DESIGN](UI_DESIGN.md), [TASKS](TASKS.md)) must agree with it. If they disagree, this document wins for behaviour and [DATABASE.md](DATABASE.md) wins for exact column/enum names.

## 0. Conventions

| Convention | Meaning |
|---|---|
| **MUST / MUST NOT** | Mandatory for the MVP. |
| **SHOULD** | Expected, but may be deferred if time runs out (see [FEATURES.md](FEATURES.md)). |
| **MAY** | Optional. |
| **[PD-nn]** | A *proposed decision* made by the documentation author because the brief did not specify it. It is **not confirmed** by the team. All are listed in [§20](#20-proposed-decisions-register-and-open-questions). |
| **FR-xxx / BR-xxx / VR-xx / AC-xx / TS-xx** | Functional requirement / business rule / verification rule / acceptance criterion / test scenario IDs. These IDs are reused by [TASKS.md](TASKS.md) and by tests. |
| Money | Rupees (INR) in the UI, stored as integer paise [PD-01]. Example: ₹10,00,000.00 = `100000000` paise. |
| Time | All timestamps stored in UTC; rendered in the user's local time zone by the frontend. |

---

## 1. Project Background

Many organisations run departmental work on spreadsheets, e-mail threads, manually keyed documents and disconnected tools. The result is repeated data entry, delayed approvals, scattered information and little visibility of who is waiting on whom.

ZYVEX is an AI-assisted departmental workflow automation platform. Instead of automating one isolated task (for example "read an invoice"), ZYVEX automates a **complete cross-department process** – from the first request to a verified, approved outcome – and involves humans only where judgment, clarification or approval is genuinely required.

The first implementation connects two departments, **Procurement** and **Finance**, through the **Procure-to-Pay (P2P)** workflow. HR, IT, Legal and Customer Support are future scope and MUST NOT leak into the MVP.

## 2. Problem Statement and Alignment with B1

**Problem.** In a typical P2P cycle, a purchase request is raised in one place, quotations live in e-mail, the purchase order is a spreadsheet, the supplier invoice arrives as a PDF, and Finance re-keys the invoice and manually compares it against the order. Discrepancies are found late, approvals are chased by e-mail, and nobody can see the whole story of a request.

**B1 – "Replace a department, not a task."** ZYVEX is aligned with B1 because:

1. It automates the *chain* of work across two departments (request → sourcing → order → invoice → verification → payment-ready), not a single step.
2. Routine cases (a clean invoice that matches its approved purchase order) progress with **no manual data entry and no manual comparison**.
3. Humans handle only what rules cannot decide: sourcing decisions, purchase-order approval, and exceptions.
4. Every request carries a **Request Passport**, so the two departments work from one connected record instead of separate files.

> ZYVEX does **not** claim to eliminate departments or staff. "Replace a department" is interpreted as *replacing the department's manual, repetitive coordination and checking work*, while keeping people for judgment and approval.

## 3. Target Users

| User | Typical job in ZYVEX | System role |
|---|---|---|
| Employee raising a need | Submits a purchase request, tracks it, answers clarification questions | Procurement Employee / Finance Employee / Manager [PD-03] |
| Procurement officer | Registers suppliers, records quotations, selects a supplier, prepares and submits purchase orders | `PROCUREMENT_EMPLOYEE` |
| Finance clerk / accountant | Uploads supplier invoices, fixes missing data, monitors verification | `FINANCE_EMPLOYEE` |
| Department manager / approver | Approves purchase orders, reviews invoice exceptions | `MANAGER` |
| Platform administrator | Manages users and configuration, retries failed workflows | `ADMIN` |
| Auditor / observer | Reads status and history without changing anything | `VIEWER` |

## 4. Project Objectives

1. Demonstrate one **connected** Procurement → Finance workflow, end to end, on a single request.
2. Eliminate manual invoice data entry using Gemini-based extraction, while keeping all validation and money logic deterministic.
3. Make every automated decision **explainable with evidence** (PO amount, invoice amount, difference, rule that fired).
4. Route only exceptional cases to the right human, with the evidence needed to decide quickly.
5. Give every request a unique, permanent identifier (**Request Passport**) that links all related documents, approvals, exceptions and events.
6. Make cross-department dependencies visible ("Finance is waiting on Procurement").
7. Remain buildable by a two-person team.

No efficiency, accuracy or time-saving figures are claimed anywhere in the project. They must be **measured after implementation**.

## 5. MVP Scope

### 5.1 In scope

- Authentication and backend-enforced role-based access (5 roles).
- Purchase requests with line items; tracking.
- Vendor (supplier) management; quotations with line items; side-by-side comparison; supplier selection.
- Purchase order generation from the selected quotation; submission for approval; approval/rejection.
- Invoice PDF upload and validation; text extraction (PyMuPDF); field extraction (Gemini); schema validation (Pydantic).
- Deterministic invoice verification against the purchase order, including duplicate detection.
- Exception creation with reasons and evidence; assignment; human review.
- Unified Approval Centre; Exception Centre.
- Payment-ready record (a verified, approved record **only**).
- Request Passport, workflow engine, audit log, dashboard with live statistics.
- Workflow retry that does not create duplicate records.

### 5.2 Explicitly excluded from the MVP

| Excluded | Notes |
|---|---|
| **Actual payment execution** (bank transfers, payment gateways, UPI, payment files) | The workflow ends at a payment-ready record. |
| HR, IT, Legal, Customer Support workflows | Future scope. |
| OCR for scanned/image invoices | Scanned PDFs are reported as unreadable (INVALID_DOCUMENT). OCR is optional future work. |
| Multiple AI providers, agent frameworks, vector databases | Gemini only. |
| Visual workflow designer / configurable workflow builder | The P2P workflow is defined in code. |
| Partial/multiple invoices per PO, credit notes, goods-receipt (3-way) matching | Future scope [PD-08]. |
| Multi-level / amount-threshold approval chains | Single-level approval [PD-25]. |
| Multi-currency | INR only [PD-24]. |
| E-mail ingestion, e-mail notifications, ERP/accounting integrations | Future scope. |
| Real-time collaboration, websockets | Polling is used where needed. |
| Budget management, supplier portal, contract management | Future scope. |

## 6. Product Principles and How They Become Requirements

| Principle | Binding behaviour |
|---|---|
| **A. Request Passport** | Every request gets a unique `passport_no` (e.g. `ZVX-2026-000001`) at creation. Every PO, quotation, invoice, approval, exception, workflow run, audit event and payment-ready record carries the passport ID. A single page (Passport view) shows the whole lifecycle ([§14](#14-request-passport-behaviour)). |
| **B. Exception-First Automation** | Clean cases advance automatically by rule. Anything unusual, missing, mismatched or uncertain becomes an *exception* routed to a human. The system MUST NOT auto-approve a questionable transaction. |
| **C. Evidence-Backed Decisions** | Every exception stores structured `evidence_json` and a deterministic `reason` generated by Python. AI text MUST NOT replace this evidence. |
| **D. Cross-Department Coordination** | The workflow run records `waiting_on_department` and `waiting_reason`; they are shown on the dashboard, passport and lists. |

---

## 7. User Roles and Permissions

Role codes: `ADMIN`, `PROCUREMENT_EMPLOYEE`, `FINANCE_EMPLOYEE`, `MANAGER`, `VIEWER`.

**Enforcement.** Permissions are enforced in backend route dependencies (`require_roles(...)`) and in service-layer object-level checks (separation of duties). Hiding a button in React is *never* sufficient. Unauthorised calls return `403` with an error code (see [ARCHITECTURE.md §12](ARCHITECTURE.md#12-error-handling)).

| Capability | Admin | Procurement | Finance | Manager | Viewer |
|---|:-:|:-:|:-:|:-:|:-:|
| Log in, view own profile | ✓ | ✓ | ✓ | ✓ | ✓ |
| Manage users and departments, view configuration status | ✓ | – | – | – | – |
| Create a purchase request [PD-03] | – | ✓ | ✓ | ✓ | – |
| View requests, POs, quotations, vendors, Request Passport, dashboard | ✓ | ✓ | ✓ | ✓ | ✓ |
| Cancel a request (own request, before PO approval) | ✓ (any) | own | own | own | – |
| Accept / reject a request for procurement | – | ✓ | – | – | – |
| Create/edit vendors | ✓ | ✓ | – | – | – |
| Add quotations, compare, select supplier | – | ✓ | – | – | – |
| Generate/edit PO (while `DRAFT`), submit for approval, reopen a rejected PO | – | ✓ | – | – | – |
| **Approve / reject / request clarification on a PO** | – | – | – | ✓ | – |
| Upload an invoice | – | – | ✓ | – | – |
| View invoice details, extracted data, verification results | ✓ | summary only | ✓ | ✓ | summary only |
| Download the invoice file | ✓ | – | ✓ | ✓ | – |
| Reprocess extraction, enter *missing* fields, reject an unusable invoice | – | – | ✓ | reject only | – |
| **Approve / reject / request clarification on invoice exceptions** | – | – | – | ✓ | – |
| Respond to a clarification request | – | ✓ (if addressed/requester) | ✓ (if addressed/requester) | ✓ (if requester) | – |
| Assign / re-assign exceptions and approvals | ✓ | – | – | ✓ | – |
| Retry a failed workflow | ✓ | own stage | own stage | – | – |
| View payment-ready records (full) | ✓ | status only | ✓ | ✓ | status only |
| View global audit log | ✓ | – | – | ✓ | – |
| View Request Passport timeline | ✓ | ✓ | ✓ | ✓ | ✓ (financial details in events redacted) |

"Summary only" = status badges and the verification outcome (e.g. "Matched", "2 exceptions") without extracted values or the file. "Own stage" = Procurement Employees for procurement steps, Finance Employees for invoice steps [PD-21].

**Separation of duties (BR-20..22).**
- A user MUST NOT approve a PO if they created that PO or raised the underlying purchase request.
- A user MUST NOT decide an invoice-exception approval if they uploaded the invoice or raised the underlying request.
- `ADMIN` has no approval authority [PD-13].

---

## 8. Detailed Procurement Workflow

| # | Step | Actor | System behaviour |
|---|---|---|---|
| P1 | **Submit purchase request** | Requester | Validates fields; creates Request Passport (`ZVX-YYYY-NNNNNN`), purchase request (`PR-YYYY-NNNNN`) with line items, and a workflow run at `REQUEST_SUBMITTED`; sets `waiting_on = Procurement`; writes audit event. |
| P2 | **Accept for procurement** | Procurement Employee | Request → `IN_PROCUREMENT`; step → `PROCUREMENT_REVIEW`. (Alternative: reject with mandatory reason → request `REJECTED`, workflow `REJECTED`.) |
| P3 | **Register suppliers** | Procurement Employee | Create/select vendors. Vendor names are normalised and must be unique. |
| P4 | **Record quotations** | Procurement Employee | Add quotation per vendor with line items, totals, validity date. Totals are verified arithmetically (BR-12). |
| P5 | **Compare quotations** | Procurement Employee | System shows a comparison table (total, unit prices, delivery days, terms, lowest total highlighted). |
| P6 | **Select supplier** | Procurement Employee | Marks one quotation `SELECTED`, others `NOT_SELECTED`. Requires ≥ 2 quotations, or a written justification (BR-14) [PD-15]. Step → `PO_PREPARATION`. |
| P7 | **Generate purchase order** | Procurement Employee | Creates PO (`PO-YYYY-NNNNN`, status `DRAFT`) by copying lines and totals from the selected quotation. May edit payment/delivery terms and notes; amounts and lines are copied, not retyped. |
| P8 | **Submit PO for approval** | Procurement Employee | PO → `PENDING_APPROVAL` (locked); creates a `PURCHASE_ORDER` approval; step → `PO_APPROVAL`; `waiting_on = Management`. |
| P9 | **Approve PO** | Manager | Approve → PO `APPROVED` (final/issued), request `ORDERED`, step → `AWAITING_INVOICE`, `waiting_on = Finance`. Reject → PO `REJECTED`; step back to `PO_PREPARATION`; Procurement may reopen it to `DRAFT`. Request clarification → approval `CLARIFICATION_REQUESTED`. |

## 9. Detailed Finance Workflow

| # | Step | Actor | System behaviour |
|---|---|---|---|
| F1 | **Upload invoice** | Finance Employee | Selects an `APPROVED` PO and uploads a PDF [PD-07]. System validates the file (type, magic bytes, size, page count, encryption), computes SHA-256, stores the file under a generated name, creates the invoice (`UPLOADED`), and returns immediately. |
| F2 | **Extract text** | System | PyMuPDF extracts text. If there is too little text (scanned image) or the PDF cannot be parsed → `INVALID_DOCUMENT` exception. |
| F3 | **Extract fields with Gemini** | System | Sends the text to Gemini with a fixed instruction and JSON schema. Response is parsed and validated by Pydantic. Failures are retried a limited number of times, then become an `EXTRACTION_FAILED` exception. Invoice → `EXTRACTED` on success. |
| F4 | **Completeness gate (VR-01)** | System | If required fields are missing → `MISSING_INFORMATION` exception (Finance Employee fixes), verification stops until fixed. |
| F5 | **Verify against PO (VR-02..VR-13)** | System | Deterministic Python rules compare the invoice with the PO and look for duplicates. Results stored in `verification_json`. |
| F6a | **No findings** | System | Invoice → `VERIFIED` → payment-ready record created, invoice → `PAYMENT_READY`, workflow `COMPLETED` [PD-06]. |
| F6b | **Findings** | System | One `exception` per finding (with reason + evidence). One invoice-level approval is created and assigned (Manager). Invoice → `EXCEPTION`; step → `EXCEPTION_REVIEW`. |
| F7 | **Human review** | Manager | Approve (accept the discrepancies as-is, with mandatory comment), reject (invoice `REJECTED`, workflow returns to `AWAITING_INVOICE`), or request clarification from a user/department. |
| F8 | **Complete** | System | After approval: invoice `APPROVED` → payment-ready record (basis `APPROVED_WITH_EXCEPTIONS`) → `PAYMENT_READY`; workflow `COMPLETED`. |

## 10. End-to-End Procure-to-Pay Workflow (Worked Example)

**Scenario: purchase 20 laptops.** (Demo numbers keep tax at ₹0.00 so the figures from the brief are exact; test fixtures include a separate GST case.)

1. *Priya (Finance Employee, requester)* submits a request for 20 laptops → Passport `ZVX-2026-000001`, request `PR-2026-00001`, `waiting_on = Procurement`.
2. *Rahul (Procurement Employee)* accepts it, adds quotations from three suppliers, compares, and selects "Northwind Computers" at 20 × ₹50,000.00 = **₹10,00,000.00**.
3. Rahul generates PO `PO-2026-00001` (₹10,00,000.00) and submits it. `waiting_on = Management`.
4. *Meera (Manager)* approves. PO is `APPROVED`; `waiting_on = Finance`, reason "Awaiting supplier invoice".
5. The supplier invoices **₹10,50,000.00** (20 × ₹52,500.00). *Priya (Finance)* uploads the PDF against `PO-2026-00001`.
6. ZYVEX extracts the fields with Gemini and validates the JSON against the schema.
7. Verification finds: `AMOUNT_MISMATCH` (+₹50,000.00, +5.00 %) and `PRICE_MISMATCH` (₹52,500.00 vs ₹50,000.00, line 1). Two exceptions, one approval, assigned to the Manager pool. Workflow: `EXCEPTION_REVIEW`.
8. Each exception states, in plain language generated from rules, *why* it exists and shows PO amount, invoice amount and the calculated difference. Gemini is **not** asked to decide anything.
9. *Meera (Manager)* reviews. She is not Priya (uploader) and not the requester, so separation of duties allows her to decide. She approves with a comment (or rejects, or asks Procurement for clarification, in which case `waiting_on = Procurement`).
10. ZYVEX creates payment-ready record `PAY-2026-00001` (approved amount ₹10,50,000.00, PO amount ₹10,00,000.00, variance ₹50,000.00, links to the approval). Workflow `COMPLETED`. **No payment is executed.**

Clean-path variant: if the invoice were ₹10,00,000.00 with matching lines, steps 7–9 are skipped; ZYVEX creates the payment-ready record automatically (basis `AUTO_VERIFIED`).

---

## 11. Workflow Statuses and Transitions

### 11.1 Workflow run (`workflow_runs`)

**Steps** (`current_step`): `REQUEST_SUBMITTED` → `PROCUREMENT_REVIEW` → `PO_PREPARATION` → `PO_APPROVAL` → `AWAITING_INVOICE` → `INVOICE_PROCESSING` → `EXCEPTION_REVIEW` → `PAYMENT_READY`.

**Run status** (`status`): `ACTIVE` (system is working), `WAITING_FOR_HUMAN`, `FAILED` (technical failure, retryable), `COMPLETED`, `REJECTED`, `CANCELLED`.

| Step | Typical run status | `waiting_on_department` | Example `waiting_reason` |
|---|---|---|---|
| REQUEST_SUBMITTED | WAITING_FOR_HUMAN | Procurement | Awaiting procurement acceptance |
| PROCUREMENT_REVIEW | WAITING_FOR_HUMAN | Procurement | Quotations being collected / supplier not selected |
| PO_PREPARATION | WAITING_FOR_HUMAN | Procurement | Purchase order not yet submitted |
| PO_APPROVAL | WAITING_FOR_HUMAN | Management | Awaiting PO approval |
| AWAITING_INVOICE | WAITING_FOR_HUMAN | Finance | Awaiting supplier invoice upload |
| INVOICE_PROCESSING | ACTIVE (or FAILED) | – | Extraction/verification in progress |
| EXCEPTION_REVIEW | WAITING_FOR_HUMAN | Management, Finance, or the department addressed by a clarification | Awaiting exception decision / clarification from Procurement |
| PAYMENT_READY | COMPLETED | – | – |

### 11.2 Transition table

| Event | From step | To step | Guard conditions | Actor |
|---|---|---|---|---|
| `REQUEST_CREATED` | – | REQUEST_SUBMITTED | valid items | Requester |
| `PROCUREMENT_ACCEPTED` | REQUEST_SUBMITTED | PROCUREMENT_REVIEW | – | Procurement |
| `REQUEST_REJECTED` | REQUEST_SUBMITTED / PROCUREMENT_REVIEW | – (run `REJECTED`) | reason required | Procurement |
| `SUPPLIER_SELECTED` | PROCUREMENT_REVIEW | PO_PREPARATION | BR-14 | Procurement |
| `PO_SUBMITTED` | PO_PREPARATION | PO_APPROVAL | PO `DRAFT`, totals consistent | Procurement |
| `PO_APPROVED` | PO_APPROVAL | AWAITING_INVOICE | SoD (BR-20) | Manager |
| `PO_REJECTED` | PO_APPROVAL | PO_PREPARATION | comment required | Manager |
| `INVOICE_UPLOADED` | AWAITING_INVOICE | INVOICE_PROCESSING | PO `APPROVED`, file valid | Finance |
| `INVOICE_VERIFIED_CLEAN` | INVOICE_PROCESSING | PAYMENT_READY (run `COMPLETED`) | zero findings | System |
| `EXCEPTIONS_RAISED` | INVOICE_PROCESSING | EXCEPTION_REVIEW | ≥ 1 finding | System |
| `EXCEPTIONS_APPROVED` | EXCEPTION_REVIEW | PAYMENT_READY (run `COMPLETED`) | SoD (BR-21), comment required | Manager |
| `INVOICE_REJECTED` | INVOICE_PROCESSING / EXCEPTION_REVIEW | AWAITING_INVOICE | comment required | Manager / Finance |
| `FIX_APPLIED` (missing fields entered / reprocessed) | EXCEPTION_REVIEW or INVOICE_PROCESSING | INVOICE_PROCESSING | – | Finance |
| `STEP_FAILED` | any automated step | same step (run `FAILED`) | – | System |
| `WORKFLOW_RETRIED` | same step (run `FAILED`) | same step (run `ACTIVE`) | caller authorised | Admin / stage owner |
| `REQUEST_CANCELLED` | before `AWAITING_INVOICE` completes | – (run `CANCELLED`) | requester/Admin | Requester / Admin |

Any transition not listed is invalid and MUST return `409 INVALID_TRANSITION` without changing data.

```mermaid
stateDiagram-v2
    [*] --> REQUEST_SUBMITTED
    REQUEST_SUBMITTED --> PROCUREMENT_REVIEW: accepted
    REQUEST_SUBMITTED --> REJECTED: rejected
    PROCUREMENT_REVIEW --> PO_PREPARATION: supplier selected
    PO_PREPARATION --> PO_APPROVAL: PO submitted
    PO_APPROVAL --> AWAITING_INVOICE: PO approved
    PO_APPROVAL --> PO_PREPARATION: PO rejected
    AWAITING_INVOICE --> INVOICE_PROCESSING: invoice uploaded
    INVOICE_PROCESSING --> PAYMENT_READY: clean verification
    INVOICE_PROCESSING --> EXCEPTION_REVIEW: findings raised
    EXCEPTION_REVIEW --> PAYMENT_READY: exceptions approved
    EXCEPTION_REVIEW --> AWAITING_INVOICE: invoice rejected
    EXCEPTION_REVIEW --> INVOICE_PROCESSING: fix applied
    PAYMENT_READY --> [*]
    REJECTED --> [*]
```

### 11.3 Entity statuses

| Entity | Statuses | Notes |
|---|---|---|
| Request passport | `OPEN`, `COMPLETED`, `REJECTED`, `CANCELLED` | Updated only by the workflow engine, in the same transaction as the run. |
| Purchase request | `SUBMITTED`, `IN_PROCUREMENT`, `ORDERED`, `COMPLETED`, `REJECTED`, `CANCELLED` | `ORDERED` = PO approved; `COMPLETED` = payment-ready record created. |
| Vendor | `ACTIVE`, `INACTIVE` | Inactive vendors cannot receive new quotations. |
| Quotation | `RECEIVED`, `SELECTED`, `NOT_SELECTED` | At most one `SELECTED` per request. |
| Purchase order | `DRAFT`, `PENDING_APPROVAL`, `APPROVED`, `REJECTED`, `CANCELLED` | `REJECTED` → `DRAFT` via "reopen". |
| Invoice | `UPLOADED`, `EXTRACTING`, `EXTRACTION_FAILED`, `EXTRACTED`, `VERIFIED`, `EXCEPTION`, `APPROVED`, `REJECTED`, `PAYMENT_READY` | `VERIFIED` and `APPROVED` are short-lived; both lead to `PAYMENT_READY`. |
| Approval | `PENDING`, `CLARIFICATION_REQUESTED`, `APPROVED`, `REJECTED`, `CANCELLED` | `CLARIFICATION_REQUESTED` → `PENDING` when answered. |
| Exception | `OPEN`, `RESOLVED` + `resolution` ∈ {`APPROVED_AS_IS`, `REJECTED_INVOICE`, `FIXED`, `RETRIED_SUCCESSFULLY`, `SUPERSEDED`} | "Awaiting clarification" is derived from the linked approval. |
| Workflow run | see §11.1 | – |
| Payment-ready record | `READY` | `VOIDED` is reserved, unreachable in the MVP. |

---

## 12. Functional Requirements

### 12.1 Authentication and administration
- **FR-AUTH-01** The system MUST authenticate users by e-mail and password and issue a signed access token [PD-12].
- **FR-AUTH-02** All endpoints except `POST /auth/login` and `GET /health` MUST require a valid token.
- **FR-AUTH-03** Admin MUST be able to create users, assign role and department, and deactivate users. Deactivated users MUST be unable to log in or use an existing token.
- **FR-AUTH-04** Passwords MUST be stored only as salted hashes. Password hashes MUST never be returned by any API.

### 12.2 Purchase requests
- **FR-PR-01** A permitted user can create a request with title, justification, requesting department, needed-by date (optional), priority, and ≥ 1 line item (description, quantity ≥ 1, optional estimated unit price).
- **FR-PR-02** Creation MUST atomically create passport, request, items, workflow run and audit event.
- **FR-PR-03** Users can list (filter by status, department, requester, text) and view requests. The detail view links to the passport.
- **FR-PR-04** Procurement can accept or reject (with reason). Requester/Admin can cancel before the PO is approved.

### 12.3 Vendors and quotations
- **FR-VEN-01** Procurement/Admin can create, edit, deactivate vendors (name, optional tax ID, contacts, address).
- **FR-VEN-02** Vendor names MUST be unique after normalisation (case, spacing, punctuation, common company suffixes).
- **FR-QUO-01** Procurement can add quotations (vendor, quote reference, dates, line items, tax, total, delivery days, payment terms) only for requests in `PROCUREMENT_REVIEW`.
- **FR-QUO-02** The system MUST verify line totals, subtotal and total arithmetic (BR-12) and reject inconsistent quotations with field-level messages.
- **FR-QUO-03** The system MUST show a comparison view with the lowest total highlighted.
- **FR-QUO-04** Selecting a supplier MUST follow BR-14 and set the other quotations to `NOT_SELECTED`.

### 12.4 Purchase orders
- **FR-PO-01** PO generation MUST copy vendor, lines, quantities, unit prices, tax and total from the selected quotation. One PO per request [PD-08].
- **FR-PO-02** Only `DRAFT` POs are editable, and only for terms, delivery date and notes. Lines and amounts are copied from the selected quotation and are not editable in the MVP. If they are wrong, the request is cancelled (PO becomes `CANCELLED`) and re-raised. Re-selecting a quotation after PO generation is future scope.
- **FR-PO-03** Submitting creates one open approval and locks the PO.
- **FR-PO-04** PO status history MUST be visible (audit events).

### 12.5 Invoices and extraction
- **FR-INV-01** Finance can upload a PDF invoice for an `APPROVED` PO. The file MUST be validated (BR-30) before storage.
- **FR-INV-02** Upload MUST be idempotent: re-uploading the identical file for the same PO returns the existing invoice and creates no new record (BR-31).
- **FR-INV-03** Processing MUST run after the HTTP response (background task); the UI polls for status.
- **FR-INV-04** The system MUST extract: supplier name, invoice number, invoice date, PO reference, line items (description, quantity, unit price, line total), tax amount, subtotal and total amount (and optionally supplier tax ID, currency).
- **FR-INV-05** Gemini output MUST be parsed with Pydantic; malformed/partial output MUST NOT be stored as valid data (BR-32).
- **FR-INV-06** The raw model response and the source text MUST be stored for evidence; the original file MUST be kept.
- **FR-INV-07** Finance can reprocess a failed extraction, and can fill **only fields that are missing** (BR-34). Each manual entry is audited and flagged.
- **FR-INV-08** The invoice detail MUST show verification results per rule (passed/failed/not evaluated) with evidence.

### 12.6 Verification and exceptions
- **FR-VER-01** Verification MUST run the rules VR-01..VR-13 in the order given in §13.2, using only deterministic code for comparisons and money arithmetic.
- **FR-VER-02** Duplicate detection MUST apply the three levels in BR-40..42 and MUST document its limitations to the reviewer.
- **FR-EXC-01** Each failed rule MUST create an exception with category, severity, reason, structured evidence, and routing (§13.4).
- **FR-EXC-02** The Exception Centre MUST list open exceptions with filters by category, severity, department/assignee and status, and link to evidence.
- **FR-EXC-03** Raising the same exception twice (retry) MUST NOT create a duplicate (BR-50).
- **FR-EXC-04** Admin/Manager can assign exceptions/approvals to a user or role pool.

### 12.7 Approval Centre
- **FR-APR-01** Show pending approvals (PO and invoice-exception types) visible to the current user, with the context needed to decide (amounts, vendor, evidence, requester, age).
- **FR-APR-02** Authorised reviewers can approve, reject (comment mandatory) or request clarification addressed to a user or department.
- **FR-APR-03** Approval history MUST be retained and shown.
- **FR-APR-04** The backend MUST block self-approval (BR-20..22) and decisions on non-pending approvals (`409`).
- **FR-APR-05** A decision MUST be idempotent: repeating the same decision returns the existing result, and a conflicting second decision returns `409`.

### 12.8 Workflow engine and Request Passport
- **FR-WF-01** The engine owns all step transitions; routers and services request events and never write step/status fields directly.
- **FR-WF-02** Each transition MUST be atomic with its data changes and audit event.
- **FR-WF-03** The engine MUST maintain `waiting_on_department` and `waiting_reason`.
- **FR-WF-04** A failed step MUST be recorded (`FAILED`, `last_error`) without losing data, and be retryable without duplicates.
- **FR-WF-05** The Passport API returns header, stage tracker, linked records, dependency, and timeline.

### 12.9 Audit
- **FR-AUD-01** Important events (login failures, creates, status changes, decisions, uploads, extraction results, exceptions, retries, manual field entries, user changes) MUST be written to an append-only audit log.
- **FR-AUD-02** The audit API MUST NOT expose update or delete operations.

### 12.10 Dashboard
- **FR-DASH-01** Show: total requests, active workflows, pending approvals, open exceptions, completed workflows, and department-wise activity.
- **FR-DASH-02** All numbers MUST come from database queries. Hard-coded numbers are prohibited. An empty database shows zeros.

---

## 13. Business Rules

### 13.1 General

| ID | Rule |
|---|---|
| BR-01 | Every request creates exactly one passport; the passport ID is immutable and copied onto every related record. |
| BR-02 | A related record's `passport_id` MUST equal that of its parent (checked by services and tests). |
| BR-03 | Money is INR integer paise in storage; all arithmetic uses Python `Decimal`/integers. Floats MUST NOT be used for money [PD-01]. |
| BR-04 | Quantities are positive whole numbers [PD-02]. |
| BR-05 | A PO can be created only from a `SELECTED` quotation, and only one PO exists per request. |
| BR-06 | An invoice can only be uploaded against an `APPROVED` PO [PD-07]. |
| BR-07 | AI output is never a decision. AI MAY extract fields; it MUST NOT approve, reject, match, or calculate. |
| BR-08 | A payment-ready record MUST NOT exist unless the invoice is `VERIFIED` (clean) or `APPROVED` (human-approved), the PO is `APPROVED`, and no exception is `OPEN`. |
| BR-09 | At most one payment-ready record per passport and per invoice. |
| BR-10 | The MVP never executes, initiates, or exports payments. |

### 13.2 Quotations and PO

| ID | Rule |
|---|---|
| BR-12 | For quotations/POs: `line_total = quantity × unit_price`; `subtotal = Σ line_total`; `total = subtotal + tax`. Mismatches are rejected on input. |
| BR-14 | Supplier selection requires ≥ 2 quotations, **or** a justification; a justification is also required if the selected quotation is not the lowest total [PD-15]. |
| BR-15 | A rejected PO can be reopened to `DRAFT` by Procurement; the rejection comment is retained in history. |

### 13.3 Invoice verification rules (rule catalogue)

Verification runs in two phases. **Phase A** (VR-01) is a completeness gate. If it fails, only `MISSING_INFORMATION` is raised and Phase B is skipped until the data is fixed. **Phase B** (VR-02..VR-13) runs on complete data and records *every* rule outcome.

| Rule | Check | Exception category on failure | Evidence stored |
|---|---|---|---|
| VR-01 | Required fields present: supplier name, invoice number, invoice date, PO reference, total, ≥ 1 line item each with description, quantity and unit price | `MISSING_INFORMATION` | list of missing fields |
| VR-02 | Source-text grounding: invoice number and total (digits only, separators stripped) occur in the extracted PDF text; model-reported uncertain fields are empty | `UNCERTAIN_EXTRACTION` | ungrounded fields, uncertain fields |
| VR-03 | Arithmetic: `qty × unit price = line total`; `Σ lines = subtotal`; `subtotal + tax = total` | `ARITHMETIC_INCONSISTENCY` | computed vs stated values |
| VR-04 | Currency equals PO currency (INR) | `CURRENCY_MISMATCH` | invoice vs PO currency |
| VR-05 | Invoice PO reference equals the selected PO number (normalised) | `PO_REFERENCE_MISMATCH` | extracted vs expected |
| VR-06 | Supplier matches PO vendor (normalised name equality; or equal tax ID when both present) | `SUPPLIER_MISMATCH` | extracted name, PO vendor, tax IDs |
| VR-07 | Invoice total equals PO total within `AMOUNT_TOLERANCE_MINOR` (default 0) [PD-09] | `AMOUNT_MISMATCH` | PO total, invoice total, difference, difference % |
| VR-08 | Invoice tax equals PO tax within tolerance | `TAX_MISMATCH` | PO tax, invoice tax, difference |
| VR-09 | Every invoice line maps to exactly one PO line (normalised description; similarity ≥ `ITEM_MATCH_THRESHOLD`) and every PO line is invoiced [PD-16] | `ITEM_MISMATCH` | unmatched invoice lines / PO lines, similarity scores |
| VR-10 | Mapped line quantities are equal | `QUANTITY_MISMATCH` | per line PO qty, invoice qty, difference |
| VR-11 | Mapped line unit prices equal within tolerance | `PRICE_MISMATCH` | per line PO price, invoice price, difference |
| VR-12 | Duplicate detection (BR-40..42) | `DUPLICATE_INVOICE` / `POSSIBLE_DUPLICATE_INVOICE` | matched invoice ID(s), matching keys, which level matched |
| VR-13 | The PO has no other active (non-rejected) invoice that is `VERIFIED`, `APPROVED` or `PAYMENT_READY`, or open in `EXCEPTION` [PD-08] | `PO_ALREADY_INVOICED` | other invoice IDs |

Each rule outcome has `status` ∈ {`PASSED`, `FAILED`, `NOT_EVALUATED`} with `rule_id`, `inputs`, and `message`.

### 13.4 Exceptions: classes, routing, severity

Exceptions have two classes (stored in `requires_approval`):

| Class | Categories | Resolved by | Goes to Approval Centre? |
|---|---|---|---|
| **FIX_REQUIRED** | `INVALID_DOCUMENT`, `EXTRACTION_FAILED`, `MISSING_INFORMATION`, `WORKFLOW_ERROR` | Fix action (reprocess, enter missing fields, reject/re-upload, workflow retry) | No – assigned directly |
| **REVIEW_REQUIRED** | `UNCERTAIN_EXTRACTION`, `ARITHMETIC_INCONSISTENCY`, `CURRENCY_MISMATCH`, `PO_REFERENCE_MISMATCH`, `SUPPLIER_MISMATCH`, `AMOUNT_MISMATCH`, `TAX_MISMATCH`, `ITEM_MISMATCH`, `QUANTITY_MISMATCH`, `PRICE_MISMATCH`, `DUPLICATE_INVOICE`, `POSSIBLE_DUPLICATE_INVOICE`, `PO_ALREADY_INVOICED` | Human decision on the invoice-level approval | Yes |

| Category | Default assignee | Severity (triage hint only) [PD-22] |
|---|---|---|
| `DUPLICATE_INVOICE`, `SUPPLIER_MISMATCH`, `PO_ALREADY_INVOICED` | Manager pool | HIGH |
| `AMOUNT_MISMATCH`, `TAX_MISMATCH`, `ITEM_MISMATCH`, `QUANTITY_MISMATCH`, `PRICE_MISMATCH`, `PO_REFERENCE_MISMATCH`, `CURRENCY_MISMATCH`, `ARITHMETIC_INCONSISTENCY`, `POSSIBLE_DUPLICATE_INVOICE` | Manager pool | MEDIUM |
| `UNCERTAIN_EXTRACTION` | Manager pool | MEDIUM |
| `MISSING_INFORMATION`, `EXTRACTION_FAILED`, `INVALID_DOCUMENT` | Finance Employee pool | LOW |
| `WORKFLOW_ERROR` | Admin pool | HIGH |

**Consolidation rule.** All REVIEW_REQUIRED exceptions raised by one verification run share **one** invoice-level approval. The reviewer sees every finding with its evidence, then decides once. Findings remain separate rows so that they can be categorised, filtered and counted.

**Reason text.** `reason` is generated from a fixed template using computed values. Example for `AMOUNT_MISMATCH`: *"Invoice total ₹10,50,000.00 does not match purchase order total ₹10,00,000.00. Difference: +₹50,000.00 (5.00% above PO)."* An optional Gemini-written summary MAY be stored in `ai_summary`, labelled "AI-generated, not evidence", and never displayed instead of the reason/evidence [PD-22].

### 13.5 Approval and separation-of-duties rules

| ID | Rule |
|---|---|
| BR-20 | PO approver ≠ PO creator and ≠ original requester. |
| BR-21 | Invoice-exception approver ≠ invoice uploader and ≠ original requester. |
| BR-22 | Admin cannot approve [PD-13]. |
| BR-23 | An approval is assigned either to a specific Manager or to the Manager pool. Only the assignee (or any Manager for the pool) may decide. |
| BR-24 | Reject and approve-with-exceptions decisions require a non-empty comment. |
| BR-25 | A clarification request names a target user or department. Until answered, the approval is `CLARIFICATION_REQUESTED` and the workflow shows `waiting_on` the addressed department. Answering returns it to `PENDING`. |
| BR-26 | Only one open (`PENDING` or `CLARIFICATION_REQUESTED`) approval per PO and per invoice (enforced by a database partial unique index). |
| BR-27 | Approving invoice exceptions marks all linked open exceptions `RESOLVED / APPROVED_AS_IS`. Rejecting marks them `RESOLVED / REJECTED_INVOICE` and rejects the invoice. |

### 13.6 Uploads, extraction and duplicate rules

| ID | Rule |
|---|---|
| BR-30 | Upload validation: extension `.pdf`; declared MIME `application/pdf`; first bytes `%PDF-`; size ≤ `MAX_UPLOAD_MB` (10); not empty; PyMuPDF opens it; not encrypted; pages ≤ `MAX_PDF_PAGES` (20). Failure → `4xx`, nothing stored, event `INVOICE_UPLOAD_REJECTED` logged. Files are stored under server-generated names, never user-supplied names. |
| BR-31 | **Exact repeat**: same PO + same SHA-256 hash (among non-rejected invoices) → return existing invoice (`200`, `already_exists: true`); no new row, no Gemini call. |
| BR-32 | Gemini response MUST validate against the `ExtractedInvoice` Pydantic model; invalid JSON, wrong types, missing required keys, truncated output (no text returned) → treated as failure and retried up to `GEMINI_MAX_RETRIES`, then `EXTRACTION_FAILED`. |
| BR-33 | Fewer than `MIN_EXTRACTABLE_TEXT_CHARS` characters of text → `INVALID_DOCUMENT` (no Gemini call). |
| BR-34 | Manual entry is allowed only for fields that are null/missing after extraction; existing extracted values cannot be overwritten. Original raw extraction remains stored. |
| BR-40 | **Level 1 – identical file:** same SHA-256 on another invoice (any PO, non-rejected) → `DUPLICATE_INVOICE`. |
| BR-41 | **Level 2 – same business document:** same PO vendor + same normalised invoice number (case, spaces, punctuation, leading zeros removed) on another non-rejected invoice → `DUPLICATE_INVOICE`. |
| BR-42 | **Level 3 – probable resubmission:** same vendor + same total + invoice date within `POSSIBLE_DUPLICATE_DATE_WINDOW_DAYS` (7) but a different invoice number → `POSSIBLE_DUPLICATE_INVOICE`. |
| BR-43 | Limitations (shown in docs and, briefly, in the exception): number re-formatting/OCR slips can evade L2; same number from different vendors is legitimate; legitimate re-issues/credit notes look like duplicates; different file content for the same invoice evades L1; amount edits evade L3. Duplicate detection is a *screen*, not proof; humans make the final call. |

### 13.7 Idempotency and retries

| ID | Rule |
|---|---|
| BR-50 | Exceptions have a `dedupe_key`; a partial unique index prevents two `OPEN` exceptions with the same key. |
| BR-51 | Mutating create endpoints accept an optional `Idempotency-Key` header; same user + key returns the stored response instead of repeating the action [PD-17]. |
| BR-52 | Workflow steps are idempotent: they check current state and existing records first, and database unique constraints (one PO per passport, one payment-ready record per passport/invoice, one open approval per subject) are the final safeguard. |
| BR-53 | Workflow transitions use an optimistic `version` on `workflow_runs`; a stale version fails with `409` and is retried by the caller. |
| BR-54 | Retry of a `FAILED` run resumes at the failed step, increments `retry_count`, and writes `WORKFLOW_RETRIED`. |
| BR-55 | On startup, invoices stuck in `EXTRACTING` longer than a timeout are set to `EXTRACTION_FAILED` so they can be reprocessed (background tasks do not survive restarts) [PD-11]. |

---

## 14. Request Passport Behaviour

1. **Creation.** Created together with the purchase request. `passport_no = ZVX-<year>-<6-digit id>` [PD-14].
2. **Linking.** All related records store `passport_id`. Parent/child links are explicit (quotation → request; PO → quotation; invoice → PO).
3. **Lifecycle view.** The passport page shows: header (number, title, requester, status, age); the **stage tracker** (8 steps with done/current/pending/blocked); the **dependency banner** ("Waiting on Finance – awaiting supplier invoice"); linked records with statuses; the approval history; open and resolved exceptions; the payment-ready record; the full timeline from the audit log.
4. **Immutability.** Passport number and `created_at` never change. The passport is never deleted (cancel/reject only).
5. **Access.** Visible to all authenticated roles; financial detail inside events is redacted for `VIEWER`.
6. **Search.** Users can open a passport by number from a global search box.

## 15. Non-Functional Requirements

| ID | Requirement |
|---|---|
| NFR-01 | **Security.** Secrets only in environment variables; `.env` is git-ignored; permission checks server-side; uploaded files are never served statically and are only downloadable via an authorised endpoint; passwords hashed; JWT secret ≥ 32 random bytes. |
| NFR-02 | **Reliability.** No silent data loss: uploaded files and raw AI responses are kept even on failure. Status changes are transactional. |
| NFR-03 | **Auditability.** Every state-changing action has an audit event with actor, time and entity. Audit rows are append-only. |
| NFR-04 | **Explainability.** Every exception has a reason and structured evidence. |
| NFR-05 | **Usability.** Clear statuses, loading, empty and error states on every page ([UI_DESIGN.md](UI_DESIGN.md)); keyboard-accessible controls; readable contrast. |
| NFR-06 | **Maintainability.** Modular monolith; service layer holds business rules; routers are thin; single config module; type-checked request/response schemas. |
| NFR-07 | **Portability.** Runs locally with SQLite and no external services except the Gemini API. |
| NFR-08 | **Testability.** Money, matching and duplicate logic are pure functions tested without Gemini or HTTP; the Gemini client is mockable. |
| NFR-09 | **Performance.** No numeric performance claims are made. Targets (if any) must be agreed and then measured after implementation. Invoice processing is asynchronous so the UI never blocks on Gemini. |
| NFR-10 | **Data protection.** Invoice text may contain business-confidential data and is sent to the Gemini API; this MUST be stated in the README. Use synthetic data for demos. |
| NFR-11 | **Compatibility.** Current evergreen desktop browsers; layout usable on tablet widths. |

## 16. Development Guidelines Made Explicit

### 16.1 AI reliability
- AI MUST NOT approve financial transactions or decide matches.
- Gemini is called with structured-output settings (JSON MIME type + response schema) **and** the result is re-validated with Pydantic; never trust the SDK's parsing alone.
- Truncated, empty, non-JSON or schema-violating responses are failures (BR-32). Output-token truncation is explicitly handled.
- All monetary comparison is Python integer/`Decimal` logic.
- Uncertain cases (VR-02) go to a human.

### 16.2 Security
Keys in env; no secrets in Git; backend-enforced permissions; upload validation (BR-30); restricted access to financial documents (§7); no self-approval (BR-20..22).

### 16.3 Reliability
No duplicate processing (§13.7); handled Gemini/API failures; clear error messages (`code`, `message`, `details`); important events logged to the audit table and application log; consistent status changes (single engine); no silent loss of data.

## 17. Expected System Behaviour (Summary)

| Situation | Expected behaviour |
|---|---|
| Clean invoice | Auto-verified; payment-ready record created; no human step. |
| Any rule fails | Exception(s) with reason + evidence; one approval; workflow `EXCEPTION_REVIEW`. |
| Gemini unavailable | Retries, then `EXTRACTION_FAILED` exception; file kept; Finance can reprocess later. |
| User lacks permission | `403`; no data changes; attempt audited. |
| Same operation retried | Existing result returned or no-op; no duplicates. |
| Invalid transition | `409 INVALID_TRANSITION`. |
| Empty database | Dashboard zeros; empty-state messages; no fake data. |

## 18. Synthetic Test Scenarios and Expected Outcomes

Test data is synthetic. **No results, accuracy or timing figures are recorded in this document;** they are produced by running the tests.

| ID | Scenario | Setup | Expected outcome |
|---|---|---|---|
| TS-01 | Correct invoice matches PO | PO 20 × ₹50,000 = ₹10,00,000; invoice identical, PO ref correct | All VR rules `PASSED`; invoice `VERIFIED` → `PAYMENT_READY`; payment-ready record (`AUTO_VERIFIED`) exists; run `COMPLETED`; no exceptions/approvals; audit shows each step. |
| TS-02 | Invoice amount mismatch | Invoice total ₹10,50,000 vs PO ₹10,00,000 | `AMOUNT_MISMATCH` with PO total, invoice total, difference ₹50,000 (5.00%); reason text generated; one approval to Manager pool; invoice `EXCEPTION`; step `EXCEPTION_REVIEW`; no payment-ready record. |
| TS-03 | Quantity mismatch | Invoice qty 18, unit price ₹50,000 (total ₹9,00,000) | `QUANTITY_MISMATCH` (line 1: PO 20, invoice 18, diff −2) and `AMOUNT_MISMATCH` (−₹1,00,000); exceptions grouped under one approval. |
| TS-04 | Duplicate invoice | Second invoice from same vendor with same normalised invoice number | `DUPLICATE_INVOICE` (HIGH) citing the first invoice; also `PO_ALREADY_INVOICED` if the first is active; no payment-ready record for the second. |
| TS-05 | Missing information | PDF lacks invoice number | `MISSING_INFORMATION` (FIX_REQUIRED, Finance pool) listing the field; verification Phase B skipped; after Finance enters the number and re-verification runs, the invoice proceeds. |
| TS-06 | Invalid or unreadable PDF | (a) text file renamed `.pdf`; (b) valid PDF with only a scanned image | (a) rejected at upload (`422`, nothing stored, upload-rejected event); (b) stored, `INVALID_DOCUMENT` exception, no Gemini call, Finance can reject/re-upload. |
| TS-07 | Gemini API failure | Gemini client mocked to raise/timeout/return malformed JSON | Retries ≤ `GEMINI_MAX_RETRIES`; invoice `EXTRACTION_FAILED`; `EXTRACTION_FAILED` exception; run `FAILED` with `last_error`; file and raw response retained; reprocess later succeeds and resolves the exception (`RETRIED_SUCCESSFULLY`). |
| TS-08 | Unauthorised approval | (a) Uploader tries to approve own invoice exceptions; (b) PO creator approves own PO; (c) Finance Employee/Viewer/Admin calls approve | `403` with a specific code; approval unchanged; attempt in audit log. |
| TS-09 | Repeated invoice upload | Same file uploaded twice (also double-click / same `Idempotency-Key`) | Second call returns the existing invoice (`already_exists: true`); one invoice row; one Gemini call; no extra exceptions or approvals. |
| TS-10 | Workflow retry after error | Inject failure during verification, then retry | Run `FAILED` then `ACTIVE` after retry; `retry_count = 1`; exactly one set of exceptions/approval (no duplicates); `WORKFLOW_RETRIED` event; workflow continues correctly. |

Additional scenarios the test suite SHOULD cover: GST-inclusive matching, supplier mismatch, PO reference mismatch, non-lowest quotation selection without justification, clarification round-trip, rejection of invoice and re-upload, deactivated user token, dashboard counts vs seeded records.

## 19. Acceptance Criteria

| ID | Criterion | Verified by |
|---|---|---|
| AC-01 | A user with a permitted role can create a request and receives a unique passport number; the request appears in lists and the dashboard. | TS (functional) |
| AC-02 | Procurement can complete quotation entry, comparison, selection, PO generation and submission for a request. | Functional |
| AC-03 | A Manager can approve a PO; the PO becomes `APPROVED` and the passport shows `waiting_on = Finance`. | Functional |
| AC-04 | A Finance user can upload a PDF invoice; the UI shows processing status and then extracted fields. | Functional |
| AC-05 | TS-01 through TS-10 produce the expected outcomes above. | Automated + manual |
| AC-06 | Every exception displays a reason and evidence containing the PO value, invoice value and difference where applicable. | TS-02, TS-03 |
| AC-07 | All money comparisons use integer/Decimal logic; no float arithmetic is used for money (code review + unit tests). | Unit tests |
| AC-08 | Role restrictions are enforced by the API: calling restricted endpoints directly with the wrong role returns `403`. | Integration tests |
| AC-09 | Self-approval is blocked by the API (BR-20..22). | TS-08 |
| AC-10 | Retrying uploads, decisions and workflow steps never creates duplicate invoices, exceptions, approvals, POs or payment-ready records. | TS-09, TS-10 |
| AC-11 | Dashboard values equal counts computed directly from database records; empty DB shows zeros. | Integration tests |
| AC-12 | The Request Passport page shows all linked records, the stage tracker, current dependency and a complete timeline. | Functional |
| AC-13 | No code path executes or exports a payment. | Code review |
| AC-14 | The application starts from a clean clone by following README.md only. | Manual verification |
| AC-15 | No secrets are committed; `.env.example` lists every variable. | Repo check |

---

## 20. Proposed Decisions Register and Open Questions

### 20.1 Proposed decisions (need team confirmation)

| ID | Decision | Rationale |
|---|---|---|
| PD-01 | Store money as integer paise; compute with `Decimal`. | SQLite has no exact decimal type; avoids float rounding. |
| PD-02 | Quantities are whole numbers in the MVP. | Simplifies matching. Fractional units are future scope. |
| PD-03 | Procurement, Finance and Manager roles can create purchase requests; Admin and Viewer cannot. | Keeps the five specified roles without inventing a sixth. |
| PD-04 | The PO is the only item that needs approval before issue; there is no separate approval of the purchase request (Procurement accepts or rejects it). | Matches "approval before the PO is finalised". |
| PD-05 | Invoice exceptions use one invoice-level approval covering all review-required findings. | Avoids approval noise from correlated findings. |
| PD-06 | A clean, rule-verified invoice produces a payment-ready record automatically. | Exception-first automation. Team should confirm whether Finance wants a final sign-off. |
| PD-07 | Invoices are uploaded against a selected `APPROVED` PO; the extracted PO reference is cross-checked. | Keeps every invoice attached to one passport. Auto-linking by extracted PO number is future scope. |
| PD-08 | One PO per request; one active invoice per PO. Partial/multiple invoices, credit notes and 3-way matching are future scope. | Scope control. |
| PD-09 | Default tolerance is zero for totals, tax and unit prices; configurable via env. | Conservative. |
| PD-10 | Text-first extraction: PyMuPDF text → Gemini JSON; no OCR; plus a source-text grounding check. | Brief requires PyMuPDF; OCR optional. |
| PD-11 | Invoice processing runs as a FastAPI background task, UI polls, stale `EXTRACTING` rows recovered on startup. | No queue infrastructure. |
| PD-12 | JWT bearer access tokens (no refresh tokens), bcrypt-hashed passwords, token kept in `sessionStorage`. | Simple, adequate for MVP. |
| PD-13 | Admin cannot approve or perform business actions. | Separation of duties. |
| PD-14 | Human-readable numbers (`ZVX-YYYY-NNNNNN`, `PR-`, `PO-`, `EXC-`, `PAY-`) derive from the row ID and year. | Unique, simple, race-safe. |
| PD-15 | Selection needs ≥ 2 quotations or a justification (also if not lowest total). | Basic procurement control. |
| PD-16 | Line mapping uses normalised description with `difflib` similarity ≥ 0.85. | No extra dependency. |
| PD-17 | `Idempotency-Key` header supported on create/upload/decision endpoints; natural unique constraints are the backstop. | Handles retries and double clicks. |
| PD-18 | Manual correction only fills missing fields. | Prevents editing amounts to dodge exceptions. |
| PD-19 | Vite + plain CSS with design tokens; no component library; Tailwind optional. | Fewer dependencies. |
| PD-20 | Seed departments: Procurement, Finance, Management. | Needed for dependency display and manager routing. |
| PD-21 | All roles can read requests/POs/passports; invoice files and extracted values are restricted (§7); retry rights follow stage ownership. | "Restrict access to financial documents." |
| PD-22 | Exception severity is a sorting hint only; Gemini narrative summary is optional and never replaces evidence. | Evidence-backed decisions. |
| PD-23 | SQLAlchemy 2.x is used (mandatory); Alembic is optional; the MVP creates tables with a script. | Clean constraints/relations without migration overhead. |
| PD-24 | INR is the only currency. | Scope control. |
| PD-25 | Single-level approval, no amount thresholds. | Scope control. |

### 20.2 Conflicts and ambiguities found in the brief, and how they are resolved

1. **"Approval Centre … approve or reject requests" vs "approval obtained before PO finalised".** Resolved by PD-04: PO approval and invoice-exception approval appear in the Approval Centre; purchase requests are accepted/rejected by Procurement.
2. **"The system must explain why the exception was created" vs "AI explanations must not replace evidence".** Resolved: deterministic reason + evidence are mandatory; optional AI summary is supplementary (PD-22).
3. **OCR is "optional" but scanned invoices exist.** Resolved: scanned PDFs are flagged `INVALID_DOCUMENT`; OCR is future/optional.
4. **"Invoice uploaded after purchase" with no link to PO.** Resolved by PD-07.
5. **Role list has no "requester" role though "an employee submits a request".** Resolved by PD-03; flagged for confirmation.

### 20.3 Open questions for the team

1. Should clean invoices require a final Finance sign-off before the payment-ready record (PD-06)?
2. Is zero tolerance acceptable, or should the demo use a small rounding tolerance (PD-09)?
3. Should Procurement Employees see invoice extracted values for their own requests (currently summary only)?
4. Which Gemini model ID will be used (to be chosen from current Gemini docs at implementation time)?
5. Will demos use real-looking supplier PDFs created by the team (recommended: synthetic, generated by script)?

# ZYVEX – Feature Inventory

> Work, without the chaos. · Team TuringTesters · Track: Automation · Problem statement B1

A prioritised list of everything ZYVEX could do, with a hard **MVP boundary** so that optional and future items never become accidental requirements. Behaviour is defined in [PROJECT_SPEC.md](PROJECT_SPEC.md); the matching work items are in [TASKS.md](TASKS.md).

**Priority labels:** `P0` Core / Must Have · `P1` Important / Should Have · `P2` Optional / Nice to Have · `F` Future Scope.
**Modules:** IDN identity & admin · PRC procurement · FIN finance · WFE workflow engine & Request Passport · GOV approvals/exceptions/audit · RPT reporting & dashboard · PLT platform · UI frontend-only.

## 1. MVP Boundary

> **The MVP is exactly the `P0` features below.** `P1` features are built only after every `P0` feature works end to end. `P2` and `F` items must not be started before that, and must never be referenced as requirements by other documents.

| Rule | Meaning |
|---|---|
| Single workflow | Procure-to-Pay between Procurement and Finance only. |
| No payments | The workflow ends at a payment-ready record. No payment execution, export or bank integration at any priority level before `F`. |
| One provider | Gemini only. |
| Deterministic decisions | Rules in Python; AI extracts fields only. |
| Demo path | The demo must be able to show TS-01 (clean), TS-02 (amount mismatch, human approval), TS-07 (Gemini failure handling), TS-08 (blocked self-approval) and TS-09 (repeat upload) using `P0` features only. |

**If time runs short, cut in this order:** all `P2` → `P1` items from the bottom of §3 upward → never `P0`.

## 2. Core / Must Have (`P0`) – the MVP

| ID | Feature | Description | User benefit | Module | Dependencies |
|---|---|---|---|---|---|
| F-01 | Authentication and role-based access | Login with e-mail/password; JWT; five roles; `require_roles` on routes; user reloaded on every request. | Only the right people can act; protects financial data. | IDN | – |
| F-02 | Basic user and department administration | Admin creates users, assigns role/department, deactivates users; three seeded departments. | Platform can be set up without editing the database. | IDN | F-01 |
| F-03 | Purchase requests | Create with line items; list/filter; detail view; Procurement accepts or rejects; requester cancels. | One place to raise and follow a need. | PRC | F-01, F-04 |
| F-04 | Request Passport | Unique `ZVX-YYYY-NNNNNN` per request; `passport_id` on every related record; passport view with stage tracker, linked records and timeline. | One continuous story per request across departments. | WFE | F-05, F-19 |
| F-05 | Workflow engine | Explicit state machine (8 steps), run statuses, transition guards, atomic transitions, `waiting_on_department` and reason. | Next step triggers itself; dependencies are visible. | WFE | – |
| F-06 | Vendor management | Create/edit/deactivate; unique normalised names; optional tax ID. | Clean supplier master data; powers supplier matching. | PRC | F-01 |
| F-07 | Quotations and comparison | Add quotations with line items; arithmetic validation; side-by-side comparison with lowest total highlighted. | Fast, fair supplier comparison. | PRC | F-03, F-06 |
| F-08 | Supplier selection | Select one quotation; ≥ 2 quotations or justification (BR-14). | Auditable sourcing decision. | PRC | F-07, F-05 |
| F-09 | Purchase order generation and submission | PO created from the selected quotation (no retyping); edit terms while `DRAFT`; submit for approval. | No re-keying; consistent PO figures. | PRC | F-08 |
| F-10 | PO approval with separation of duties | Manager approves/rejects PO; creator/requester/Admin blocked by the backend; comment rules. | Required approval before the PO is final; no self-approval. | GOV | F-09, F-01 |
| F-11 | Invoice upload with file validation | Upload PDF against an approved PO; type/signature/size/page/encryption checks; SHA-256; safe storage; `202` response; status polling. | Finance uploads once; unsafe files stopped. | FIN | F-10 |
| F-12 | PDF text extraction | PyMuPDF text; unreadable/scanned → `INVALID_DOCUMENT`. | Machine-readable input for extraction; clear failure mode. | FIN | F-11 |
| F-13 | Gemini field extraction with schema validation | Structured-output call; Pydantic validation; retries; raw response stored; failures → `EXTRACTION_FAILED`. | No manual invoice data entry. | FIN | F-12 |
| F-14 | Deterministic invoice verification | Rules VR-01…VR-11 and VR-13 incl. completeness gate, grounding, arithmetic, supplier, PO reference, total, tax, lines, quantity, price. | Automatic matching with explainable results. | FIN | F-13 |
| F-15 | Duplicate detection (levels 0–2) | Exact-repeat idempotency (L0), identical file (L1), same vendor + normalised invoice number (L2); PO already invoiced. | Stops double payment from repeats. | FIN | F-14 |
| F-16 | Exceptions with reason and evidence | One exception per finding; category, severity, template reason, structured evidence; dedupe key. | Reviewers see *why* and the numbers (e.g. ₹50,000 difference). | GOV | F-14 |
| F-17 | Invoice-exception approval | One invoice-level approval; Manager approves (with comment) or rejects; backend blocks uploader/requester/Admin. | Questionable invoices are never auto-approved. | GOV | F-16, F-10 |
| F-18 | Payment-ready record | Created automatically for clean invoices or after approval; links PO, invoice, approval; **no payment executed**. | Verified, approved handoff to payment. | FIN | F-14, F-17 |
| F-19 | Audit logging | Append-only events for all important actions, including access denials. | Traceability and accountability. | GOV | – |
| F-20 | Approval Centre (PO + invoice exceptions) | Unified queue with context, filters, approve/reject, history. | One inbox for decisions. | GOV / UI | F-10, F-17 |
| F-21 | Exception Centre | List of open exceptions with filters, reason, evidence, status, assignee. | Fast triage of what needs attention. | GOV / UI | F-16 |
| F-22 | Dashboard with real statistics | Totals, active workflows, pending approvals, open exceptions, completed workflows, department-wise activity from DB queries. | At-a-glance status; no fake numbers. | RPT / UI | F-05, F-16 |
| F-23 | Idempotency and retry safety | DB unique/partial-unique constraints; idempotent upload; idempotent decisions; workflow `FAILED` state and retry endpoint without duplicates. | Retries never duplicate records. | WFE / PLT | F-05 |
| F-24 | Backend-enforced security basics | Server-side RBAC, upload validation, no secrets in Git, restricted invoice document access. | Safe handling of financial documents. | PLT | F-01 |
| F-25 | Core frontend pages | Login, Dashboard, Procurement workspace, Request details, Quotation comparison, PO details, Finance workspace, Invoice upload/processing, Invoice details/verification, Approval Centre, Exception Centre, Passport view. | Usable end-to-end demo. | UI | matching APIs |

## 3. Important / Should Have (`P1`)

Ordered from most to least important (cut from the bottom).

| ID | Feature | Description | User benefit | Module | Dependencies |
|---|---|---|---|---|---|
| F-30 | Missing-field entry and reprocess | Finance fills **only** missing fields (BR-34) and reprocesses failed extractions; audited; re-verifies. | Resolves fix-required exceptions without a manager. | FIN | F-14 |
| F-31 | Clarification round-trip | Reviewer requests clarification from a user or department; requester answers; approval returns to `PENDING`; dependency shown as waiting on that department. | Fewer unnecessary rejections; visible cross-department dependency. | GOV | F-17 |
| F-32 | Cross-department dependency display | Banner on passport and lists ("Waiting on Finance – awaiting invoice"); department-wise dashboard cards. | Principle D made visible. | WFE / UI | F-05, F-22 |
| F-33 | Duplicate detection level 3 | Same vendor + total + date window with different invoice number → `POSSIBLE_DUPLICATE_INVOICE`. | Catches probable resubmissions. | FIN | F-15 |
| F-34 | `Idempotency-Key` header support | Key table and middleware/helper for create, upload and decision endpoints. | Double-clicks and network retries are safe. | PLT | F-23 |
| F-35 | Assignment and re-assignment | Admin/Manager assign approvals/exceptions to a user or pool. | Right reviewer, balanced workload. | GOV | F-17 |
| F-36 | Invoice PDF preview next to extracted values | Authorised inline PDF view beside fields and verification results. | Reviewers can check evidence without leaving the page. | UI | F-13 |
| F-37 | Global search and list filters/pagination | Search by passport/PO/invoice number; filters and `limit/offset` lists. | Find things quickly. | UI / PLT | – |
| F-38 | Demo seed and synthetic invoice generator | `seed_demo.py` and `make_sample_invoices.py` (PyMuPDF) covering TS-01…TS-10. | Repeatable demo and tests. | PLT | F-14 |
| F-39 | Consistent loading / empty / error states | Shared components on every page ([UI_DESIGN.md](UI_DESIGN.md)). | Clear feedback. | UI | F-25 |
| F-40 | Workflow History page and timeline filters | Cross-request history list with event filters. | Easier audit review. | UI / GOV | F-19 |
| F-41 | Integration and failure-scenario test suite | Automated tests for TS-01…TS-10 plus extras listed in the spec. | Confidence in reliability. | PLT | F-14, F-23 |
| F-42 | Startup recovery of stuck extractions | Mark long-running `EXTRACTING` invoices as failed so they can be reprocessed (BR-55). | No invoice stuck forever after a restart. | FIN | F-13 |

## 4. Optional / Nice to Have (`P2`) – only after all `P0` and `P1` work

| ID | Feature | Description | Module |
|---|---|---|---|
| F-50 | AI-written exception summary | Optional `ai_summary`, labelled "AI-generated, not evidence"; never replaces reason/evidence. | GOV |
| F-51 | Append-only DB triggers on `audit_logs` | `BEFORE UPDATE/DELETE` triggers that abort. | PLT |
| F-52 | Login throttling | Simple in-memory attempt limiter. | IDN |
| F-53 | CSV export of lists | Export requests, exceptions, payment-ready records (view-only data). | RPT |
| F-54 | Simple dashboard bars | CSS bar charts for department activity. | UI |
| F-55 | Alembic migrations | Adopt when data must survive schema changes. | PLT |
| F-56 | Component tests (Vitest) | Frontend tests for key components. | UI |
| F-57 | Docker / docker-compose | Convenience packaging. | PLT |
| F-58 | Dark theme | Token-based theme switch. | UI |
| F-59 | Scanned-invoice fallback | Optional OCR or multimodal reading for image-only PDFs (not a mandatory dependency). | FIN |
| F-60 | Vendor CSV import | Bulk vendor creation. | PRC |

## 5. Future Scope (`F`) – explicitly not in the MVP

| Area | Possible expansion |
|---|---|
| Other departments | HR (onboarding/leave), IT (access/asset requests), Legal (contract review), Customer Support (ticket triage). Each would reuse the Request Passport, workflow engine, approvals, exceptions and audit services. |
| Procurement depth | Goods-receipt (3-way) matching, partial deliveries and partial invoices, credit notes, blanket POs, supplier portal, budget checks, contract management. |
| Finance depth | Multi-currency, tax-rule engine, payment scheduling, **payment execution/bank integration** (never in the MVP), ERP/accounting integration. |
| Approvals | Multi-level and amount-threshold chains, delegation, escalation timers, final Finance sign-off on clean invoices (open question in the spec). |
| Intake | E-mail ingestion of invoices, auto-linking invoices to POs by extracted PO number, image/scanned invoice support. |
| Notifications | E-mail/Slack/Teams alerts, reminders for overdue approvals. |
| Platform | PostgreSQL, task queue, object storage, SSO, HttpOnly-cookie sessions, role/permission editor, tamper-evident (hash-chained) audit log, multi-tenant support. |
| Analytics | Cycle-time and exception-rate reporting – to be **measured after implementation**, never assumed. |
| Configuration | Rule/tolerance configuration UI, configurable workflows. (A visual workflow designer is out of scope.) |

## 6. Traceability: Principles → Features

| Principle | Features |
|---|---|
| A. Request Passport | F-04, F-05, F-19, F-25 |
| B. Exception-First Automation | F-14, F-15, F-16, F-17, F-18, F-33 |
| C. Evidence-Backed Decisions | F-14, F-16, F-21, F-36 |
| D. Cross-Department Coordination | F-05, F-22, F-31, F-32 |

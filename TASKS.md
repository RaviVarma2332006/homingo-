# ZYVEX – Development Tasks

> Work, without the chaos. · Team TuringTesters · Track: Automation · Problem statement B1

The implementation roadmap. No deadlines are set and **no task is marked complete**; tick a box only when the expected outcome is verified. Behaviour: [PROJECT_SPEC.md](PROJECT_SPEC.md) · Features/priorities: [FEATURES.md](FEATURES.md) · Design: [ARCHITECTURE.md](ARCHITECTURE.md), [DATABASE.md](DATABASE.md), [UI_DESIGN.md](UI_DESIGN.md).

## 1. Conventions

- **ID format:** `P<phase>-B<nn>` backend, `P<phase>-F<nn>` frontend, `P<phase>-X<nn>` shared/other.
- **Priority:** `P0` Must · `P1` Should · `P2` Optional (same meaning as [FEATURES.md](FEATURES.md)). Do not start `P2` before all `P0`/`P1` tasks are done.
- **Feature refs:** F-xx from FEATURES.md. **Test refs:** TS-xx from the spec.
- Work on feature branches; merge by pull request reviewed by the other member.
- Never implement anything excluded in [PROJECT_SPEC.md §5.2](PROJECT_SPEC.md#52-explicitly-excluded-from-the-mvp). No payment execution.

---

## 2. Phase 1 – Project Foundation

| ID | Description | Pri | Depends on | Expected outcome | Done |
|---|---|---|---|---|---|
| P1-X01 | Create GitHub repository `zyvex`, add the eight docs, `.gitignore` (`.env`, `*.db`, `backend/storage/`, `.venv/`, `node_modules/`, `dist/`, caches). | P0 | – | Repo exists; secrets and data files are ignored. | [ ] |
| P1-B01 | Create `backend/` skeleton per [ARCHITECTURE.md §3](ARCHITECTURE.md#3-repository-layout) (`app/core`, `models`, `schemas`, `routers`, `services`, `utils`, `scripts`, `tests`). | P0 | P1-X01 | Folders and empty modules in place. | [ ] |
| P1-B02 | Create virtual environment, `requirements.txt`, `requirements-dev.txt` from [TECH_STACK.md §3](TECH_STACK.md#3-backend). | P0 | P1-B01 | `pip install -r requirements-dev.txt` succeeds. | [ ] |
| P1-B03 | `core/config.py` (pydantic-settings) reading every variable in [TECH_STACK.md §12](TECH_STACK.md#12-environment-variables); `.env.example` with placeholders only. | P0 | P1-B02 | App fails fast with a clear message if `SECRET_KEY` is missing; no secret in repo. | [ ] |
| P1-B04 | `main.py` with FastAPI app, CORS from config, `/api/v1` prefix, `GET /health`. | P0 | P1-B03 | `uvicorn app.main:app` serves `/health` and `/docs`. | [ ] |
| P1-B05 | `core/errors.py`: `ApiError`, handlers, standard error body, `request_id` middleware. | P0 | P1-B04 | A test route returns the standard error format. | [ ] |
| P1-F01 | Create Vite React (JSX) app in `frontend/`; add `react-router-dom`; `.env.example` with `VITE_API_BASE_URL`. | P0 | P1-X01 | `npm run dev` shows a placeholder page on port 5173. | [ ] |
| P1-F02 | Folder structure (`api`, `auth`, `components`, `pages`, `hooks`, `utils`, `styles`); `tokens.css` and `base.css`. | P0 | P1-F01 | Structure matches ARCHITECTURE.md. | [ ] |
| P1-F03 | `AppShell` (sidebar, topbar), route skeleton with placeholder pages for all 14 pages. | P0 | P1-F02 | Navigation between empty pages works. | [ ] |
| P1-X02 | CI-free quality baseline: optional `ruff`/`eslint` config; pytest runs an empty test. | P2 | P1-B02, P1-F01 | `pytest` and `npm run build` run. | [ ] |

## 3. Phase 2 – Database and Backend Foundation

| ID | Description | Pri | Depends on | Expected outcome | Done |
|---|---|---|---|---|---|
| P2-B01 | `core/database.py`: engine, `SessionLocal`, `get_db`, SQLite PRAGMAs (`foreign_keys`, WAL, `busy_timeout`) via connect event. | P0 | P1-B03 | Test asserts `PRAGMA foreign_keys` returns 1. | [ ] |
| P2-B02 | `models/enums.py` with every enum from [DATABASE.md](DATABASE.md) (roles, statuses, categories, steps, etc.). | P0 | P2-B01 | Enum values identical to CHECK lists. | [ ] |
| P2-B03 | Models: departments, users, request_passports, purchase_requests (+items), vendors, quotations (+items), purchase_orders (+items). | P0 | P2-B02 | Tables created with constraints and indexes. | [ ] |
| P2-B04 | Models: invoices (+items), approvals, approval_comments, exceptions, workflow_runs, audit_logs, payment_ready_records, idempotency_keys, including all partial unique indexes (`sqlite_where`). | P0 | P2-B02 | Schema equals DATABASE.md; test inserts violating each unique/partial/CHECK constraint fail. | [ ] |
| P2-B05 | `scripts/init_db.py`: `create_all`, seed three departments, create first Admin from `ADMIN_EMAIL`/`ADMIN_PASSWORD`; safe to re-run. | P0 | P2-B04 | Fresh DB initialises; second run changes nothing. | [ ] |
| P2-B06 | `utils/money.py` (Decimal ↔ paise, formatting helpers, percentage as string) and `utils/text_normalise.py` (names, invoice numbers, descriptions). | P0 | P1-B02 | Unit tests for rounding, lakh-style input (`10,50,000.00`), normalisation examples. | [ ] |
| P2-B07 | `core/security.py` (bcrypt hash/verify; JWT create/decode) and `core/deps.py` (`get_current_user` reloading the user, `require_roles`). | P0 | P2-B04 | Inactive user token rejected; wrong role → 403. | [ ] |
| P2-B08 | Auth router: `POST /auth/login`, `GET /auth/me`; audit `LOGIN_FAILED`. | P0 | P2-B07, P2-B09 | Login works; generic failure message. | [ ] |
| P2-B09 | `audit_service.log` (append-only) and event-type constants. | P0 | P2-B04 | Audit rows written in caller's transaction. | [ ] |
| P2-B10 | Users and departments routers (Admin only): create, list, update role/department, activate/deactivate. | P0 | P2-B08 | Non-admin gets 403 on every endpoint (test). | [ ] |
| P2-B11 | Pydantic response schemas that never expose `password_hash`. | P0 | P2-B10 | Test checks absence of the field. | [ ] |
| P2-B12 | Test fixtures: temp SQLite DB per test session, users for each role, authenticated client helper. | P0 | P2-B05 | Reusable pytest fixtures. | [ ] |
| P2-B13 | `utils/idempotency.py` and `Idempotency-Key` dependency (store/replay response; key reuse with different body → 422). | P1 | P2-B04 | Same key twice returns the same response with one side effect. | [ ] |
| P2-B14 | Optional: append-only SQLite triggers on `audit_logs`; login throttling. | P2 | P2-B09 | UPDATE/DELETE on audit rows aborts. | [ ] |
| P2-F01 | `api/apiClient.js` (bearer header, standard error parsing, `Idempotency-Key`, 401 handling) and `auth/AuthContext`, `ProtectedRoute`. | P0 | P1-F03 | Protected routes redirect to login. | [ ] |
| P2-F02 | Login page (4.1). | P0 | P2-F01, P2-B08 | Sign in/out works against the API. | [ ] |
| P2-F03 | `statusMaps.js`, `StatusBadge`, `MoneyText` (`formatMoney` paise → `₹10,00,000.00`), `EmptyState`, `LoadingState`, `ErrorBanner`, `Toast`. | P0 | P1-F02 | Components render every status/money example. | [ ] |

## 4. Phase 3 – Procurement Module

| ID | Description | Pri | Depends on | Expected outcome | Done |
|---|---|---|---|---|---|
| P3-B01 | `passport_service.open_passport` (derives `passport_no`) and number generators for PR/PO/EXC/PAY/INV refs. | P0 | P2-B04 | Unique formatted numbers, race-safe within a transaction. | [ ] |
| P3-B02 | Purchase request service + router: create (passport + request + items + audit), list/filter, detail, cancel. (Workflow start wired in Phase 5.) | P0 | P3-B01, P2-B10 | Request created with passport number; Viewer/Admin cannot create. | [ ] |
| P3-B03 | Vendor service + router with normalised-name uniqueness. | P0 | P2-B06 | Duplicate vendor name (different case/suffix) rejected. | [ ] |
| P3-B04 | Quotation service + router: add (BR-12 arithmetic), list, comparison endpoint (lowest total flag, differences). | P0 | P3-B02, P3-B03 | Inconsistent totals rejected with field errors. | [ ] |
| P3-B05 | Supplier selection (BR-14 justification rule; sets others `NOT_SELECTED`; partial unique index respected). | P0 | P3-B04 | Selecting a second quotation fails cleanly; justification enforced. | [ ] |
| P3-B06 | PO service: generate from selected quotation (copy lines/totals), edit terms while `DRAFT`, one PO per passport. | P0 | P3-B05 | Duplicate generate returns existing PO / 409; amounts not editable. | [ ] |
| P3-B07 | `approval_service`: create PO approval; `decide` (approve/reject) with authority checks and separation of duties (BR-20, BR-22, BR-23, BR-24); idempotent repeat; `409` on non-pending. | P0 | P3-B06, P2-B09 | TS-08(b),(c) pass for POs. | [ ] |
| P3-B08 | PO submit/reopen endpoints; approvals list/detail endpoints (filters: status, type, assignee). | P0 | P3-B07 | Submit locks PO; reopen returns rejected PO to `DRAFT`. | [ ] |
| P3-B09 | Clarification: `request_clarification`, `respond_clarification`, `approval_comments`, addressed department (BR-25). | P1 | P3-B07 | Round-trip returns approval to `PENDING`. | [ ] |
| P3-B10 | Assign/re-assign approvals (Admin/Manager). | P1 | P3-B07 | Assigned approval only decidable by assignee. | [ ] |
| P3-B11 | Unit/integration tests for procurement rules and permissions. | P0 | P3-B07 | Tests green. | [ ] |
| P3-F01 | Procurement Workspace (4.3) with tabs, filters, table. | P0 | P3-B02, P2-F03 | Lists real requests; empty state works. | [ ] |
| P3-F02 | New Purchase Request form with line items and validation display. | P0 | P3-B02 | Creates request; shows passport number. | [ ] |
| P3-F03 | Purchase Request Details (4.4) with action bar (accept/reject/cancel). | P0 | P3-B02 | Actions respect role and status. | [ ] |
| P3-F04 | Vendor drawer and Quotation entry + Comparison page (4.5). | P0 | P3-B04, P3-B05 | Comparison highlights lowest; justification field appears when required. | [ ] |
| P3-F05 | PO Details page (4.6) with approval panel and comments. | P0 | P3-B08 | Submit/approve/reject usable; self-approval buttons disabled with reason. | [ ] |
| P3-F06 | Approval Centre (4.10) – PO items first; drawer, decisions, history. | P0 | P3-B08 | Manager can approve a PO from the centre. | [ ] |
| P3-F07 | Clarification UI (request/respond; user or department target). | P1 | P3-B09 | Visible round-trip. | [ ] |

## 5. Phase 4 – Finance Module

| ID | Description | Pri | Depends on | Expected outcome | Done |
|---|---|---|---|---|---|
| P4-B01 | `utils/files.py`: upload validation (BR-30), SHA-256, generated storage names, safe path handling. | P0 | P1-B03 | Wrong type/size/signature/encrypted rejected (TS-06a); nothing stored. | [ ] |
| P4-B02 | `invoice_service.upload`: validate, idempotency (BR-31, `ux_invoice_po_hash`), store, create invoice `UPLOADED`, schedule background job, return `202`; only `APPROVED` POs. | P0 | P4-B01, P3-B07 | TS-09 passes (one row, one stored file). | [ ] |
| P4-B03 | `extraction_service` – PyMuPDF reader (text, pages, encrypted/corrupt detection, `MIN_EXTRACTABLE_TEXT_CHARS`). | P0 | P4-B01 | Scanned/empty PDF → `INVALID_DOCUMENT` without calling Gemini (TS-06b). | [ ] |
| P4-B04 | `schemas/extraction.py` – `ExtractedInvoice` Pydantic model (keys required, values nullable, `Decimal` parsing, strict dates). | P0 | P2-B06 | Valid/invalid/partial payload tests. | [ ] |
| P4-B05 | Gemini wrapper using `google-genai`: structured-output config, fixed instruction, timeout, retries/back-off, empty/truncated/non-JSON handling, raw response stored; fakeable. | P0 | P4-B04 | TS-07 passes with a fake client (failure, timeout, malformed JSON). | [ ] |
| P4-B06 | `process_invoice` background pipeline: extract → persist fields/items/raw/attempts → statuses; own DB session; no transaction open during Gemini call. | P0 | P4-B03, P4-B05 | Invoice reaches `EXTRACTED` or `EXTRACTION_FAILED`. | [ ] |
| P4-B07 | `verification_service` Phase A (VR-01) and Phase B rules VR-02…VR-11, VR-13 as pure functions; `verification_json`. | P0 | P4-B06, P2-B06 | Unit tests for each rule incl. TS-01, TS-02, TS-03, TS-05. | [ ] |
| P4-B08 | Duplicate detection VR-12 levels 1–2 (hash; vendor + normalised invoice number) and PO-already-invoiced. | P0 | P4-B07 | TS-04 passes; limitations documented in evidence. | [ ] |
| P4-B09 | Duplicate detection level 3 (vendor + total + date window). | P1 | P4-B08 | `POSSIBLE_DUPLICATE_INVOICE` raised in test. | [ ] |
| P4-B10 | `exception_service`: category/severity/class mapping, template reasons, `evidence_json`, `dedupe_key`, routing, resolve. | P0 | P4-B07 | Re-running verification creates no duplicate open exceptions. | [ ] |
| P4-B11 | Invoice-exception approval: one approval per invoice (BR-26, BR-27), authority checks (BR-21, BR-22). | P0 | P4-B10, P3-B07 | TS-08(a) passes. | [ ] |
| P4-B12 | `invoice_service.finalise_payment_ready` (BR-08/09) – creates `payment_ready_records` with variance fields; no payment code anywhere. | P0 | P4-B11 | One record per passport/invoice; both bases tested. | [ ] |
| P4-B13 | Invoice endpoints: list, detail (role-filtered fields), authorised file download, reject. | P0 | P4-B02 | Procurement/Viewer get summary only; download 403 for them. | [ ] |
| P4-B14 | Fix actions: reprocess (`EXTRACTION_FAILED`) and missing-field entry (BR-34) with audit and re-verification. | P1 | P4-B07 | TS-05 recovery and TS-07 recovery pass. | [ ] |
| P4-B15 | Startup recovery of stale `EXTRACTING` invoices (BR-55). | P1 | P4-B06 | Test with an old `EXTRACTING` row. | [ ] |
| P4-B16 | Exceptions endpoints: list/filter, detail, assign; payment-ready endpoints. | P0 | P4-B10, P4-B12 | Filters by status/category/severity work. | [ ] |
| P4-B17 | Optional: AI summary for exceptions (`ai_summary`, labelled non-evidence). | P2 | P4-B10 | Off by default; never replaces reason/evidence. | [ ] |
| P4-F01 | Finance Workspace (4.7) with tabs and role-limited columns. | P0 | P4-B13 | Lists invoices; Procurement/Viewer see status only. | [ ] |
| P4-F02 | Invoice Upload and Processing page (4.8) with PO selector, dropzone, polling progress panel, all error/info states. | P0 | P4-B02 | Upload → live status → result. | [ ] |
| P4-F03 | Invoice Details and Verification (4.9): extracted data, rule list, exceptions with `EvidencePanel`, history; PDF preview. | P0 | P4-B13, P4-B10 | Shows PO vs invoice vs difference for TS-02. | [ ] |
| P4-F04 | Fix actions UI: Reprocess, Enter missing fields (blank fields only), Reject invoice. | P1 | P4-B14 | Works for TS-05/TS-07. | [ ] |
| P4-F05 | Approval Centre: invoice-exception items, evidence in drawer, decisions. | P0 | P4-B11, P3-F06 | Manager approves/rejects invoice exceptions. | [ ] |
| P4-F06 | Exception Centre (4.11) with filters, drawer, assign. | P0 | P4-B16 | Open exceptions listed with reasons and evidence. | [ ] |

## 6. Phase 5 – Workflow Engine

| ID | Description | Pri | Depends on | Expected outcome | Done |
|---|---|---|---|---|---|
| P5-B01 | `workflow_engine`: transition table, guards, `apply()` with optimistic `version`, atomic side effects, passport status updates, `waiting_on_department`/reason, audit. | P0 | P2-B04, P3-B01 | Every transition in [spec §11.2](PROJECT_SPEC.md#112-transition-table) tested; invalid → `409 INVALID_TRANSITION`. | [ ] |
| P5-B02 | Wire Phase 3 and 4 services to the engine (request created, accepted/rejected, supplier selected, PO submitted/approved/rejected, invoice uploaded/verified/rejected, exceptions raised/approved, cancelled). | P0 | P5-B01 | Full P2P path advances only via the engine; no direct status writes in routers. | [ ] |
| P5-B03 | Failure handling: rollback, separate transaction to set run `FAILED`, `last_error`, `WORKFLOW_ERROR` exception (deduplicated). | P0 | P5-B01, P4-B10 | Injected failure leaves run `FAILED` and data intact. | [ ] |
| P5-B04 | Retry: `POST /passports/{no}/retry` (Admin/stage owner), increments `retry_count`, resumes failed step idempotently. | P0 | P5-B03 | TS-10 passes with no duplicates. | [ ] |
| P5-B05 | Passport endpoints: list, view (header, stage tracker, dependency, linked records, role redaction), timeline. | P0 | P5-B02 | Passport view returns all linked records for the demo request. | [ ] |
| P5-B06 | Dashboard service + `GET /dashboard/summary` from real queries including department-wise activity. | P0 | P5-B02 | Counts equal direct DB counts; empty DB → zeros (AC-11). | [ ] |
| P5-B07 | Global audit endpoint (Admin/Manager) with filters. | P0 | P2-B09 | Filters by passport/event/actor. | [ ] |
| P5-B08 | `passport_id` consistency tests (BR-02) across all related tables. | P0 | P5-B02 | Test fails if any child has a different passport ID. | [ ] |

## 7. Phase 6 – Frontend Development

(Page tasks already listed in Phases 3–4 are not repeated.)

| ID | Description | Pri | Depends on | Expected outcome | Done |
|---|---|---|---|---|---|
| P6-F01 | Main Dashboard (4.2): stat cards, attention list, department panel, recent activity. | P0 | P5-B06 | All numbers from the API; zeros when empty. | [ ] |
| P6-F02 | Request Passport view (4.12): `StageTracker`, `DependencyBanner`, linked-record cards, `Timeline`, retry button. | P0 | P5-B05 | Whole lifecycle visible on one page. | [ ] |
| P6-F03 | Workflow History page (4.13) with filters. | P1 | P5-B07 | Filterable event table. | [ ] |
| P6-F04 | Admin / User Management page (4.14). | P0 | P2-B10 | Admin creates/deactivates users. | [ ] |
| P6-F05 | Global search box (passport/PO/invoice numbers) and list pagination/filters. | P1 | P5-B05 | Search opens the right passport. | [ ] |
| P6-F06 | Consistent loading/empty/error/conflict states on every page ([UI_DESIGN.md §2](UI_DESIGN.md#2-loading-error-empty-and-success-states-apply-everywhere)). | P1 | all pages | Checklist per page ticked. | [ ] |
| P6-F07 | Responsive pass and keyboard/focus check. | P1 | P6-F06 | Usable at tablet width; focus visible. | [ ] |
| P6-F08 | Optional: CSS bar chart for department activity, dark theme, CSV export. | P2 | P6-F01 | – | [ ] |

## 8. Phase 7 – Integration

| ID | Description | Pri | Depends on | Expected outcome | Done |
|---|---|---|---|---|---|
| P7-X01 | Run backend + frontend together; fix CORS, base URL, error-format handling. | P0 | Phases 1–6 | SPA calls the API without browser errors. | [ ] |
| P7-X02 | Walk the **clean path** (TS-01) from the UI with a real Gemini key and a synthetic invoice. | P0 | P7-X01 | Payment-ready record visible on passport. | [ ] |
| P7-X03 | Walk the **exception path** (TS-02): reviewer sees ₹10,00,000 vs ₹10,50,000 and ₹50,000 difference; approve; payment-ready record. | P0 | P7-X02 | Evidence matches database values. | [ ] |
| P7-X04 | Verify role restrictions by calling restricted endpoints directly (curl/Swagger) with each role. | P0 | P7-X01 | Every restricted call returns 403 (AC-08). | [ ] |
| P7-X05 | Verify Gemini real-world behaviour on varied synthetic invoices; tune the instruction/schema (not the rules) if extraction is unreliable; record observations. | P0 | P7-X02 | Observations noted; no accuracy claims made without measurement. | [ ] |
| P7-X06 | Verify polling, background processing and the stale-`EXTRACTING` recovery by restarting the server mid-processing. | P1 | P4-B15 | Invoice recovers to a reprocessable state. | [ ] |

## 9. Phase 8 – Testing and Reliability

| ID | Description | Pri | Depends on | Expected outcome | Done |
|---|---|---|---|---|---|
| P8-B01 | Synthetic invoice generator `scripts/make_sample_invoices.py` using PyMuPDF (clean, amount mismatch, quantity mismatch, duplicate, missing number, scanned-image-only, corrupt, GST case). | P0 | P4-B03 | Fixtures created reproducibly. | [ ] |
| P8-B02 | Unit tests: money, normalisation, each verification rule, duplicate levels, schema parsing. | P0 | P4-B08 | Green. | [ ] |
| P8-B03 | Integration tests for **TS-01 … TS-10** with fake Gemini client. | P0 | P5-B04, P8-B01 | Each scenario meets the expected outcome in the spec. | [ ] |
| P8-B04 | Additional tests: supplier mismatch, PO reference mismatch, non-lowest quotation without justification, clarification round-trip, invoice rejection and re-upload, deactivated-user token, dashboard counts. | P1 | P8-B03 | Green. | [ ] |
| P8-B05 | Concurrency tests: two simultaneous approvals; double-click upload; stale `version`. | P1 | P8-B03 | Exactly one succeeds; others `409`/idempotent. | [ ] |
| P8-B06 | Code review checklist: no float money, no payment code, no secrets, no direct status writes outside services/engine. | P0 | P8-B03 | Checklist signed off (AC-07, AC-13, AC-15). | [ ] |
| P8-B07 | Run the full workflow manually per spec §10 and record discrepancies. | P0 | P7-X03 | Issues logged and fixed. | [ ] |
| P8-F01 | Optional frontend component tests (Vitest). | P2 | P6-F06 | – | [ ] |
| P8-X01 | Measure, do not assume: if any performance/time/accuracy statement is wanted for the presentation, measure it now and store the method with the result. | P1 | P8-B03 | Only measured numbers appear in slides. | [ ] |

## 10. Phase 9 – Finalisation

| ID | Description | Pri | Depends on | Expected outcome | Done |
|---|---|---|---|---|---|
| P9-X01 | `seed_demo.py`: demo users (password from `DEMO_USER_PASSWORD`), vendors, the 20-laptop request at several stages; idempotent. | P1 | P8-B01 | One command prepares a demo database. | [ ] |
| P9-X02 | Demo script: clean path, ₹50,000 mismatch with human approval, duplicate invoice, Gemini failure + retry, blocked self-approval, repeated upload. | P0 | P9-X01 | Rehearsed sequence uses only `P0`/`P1` features. | [ ] |
| P9-X03 | Validate README from a clean clone on a second machine (AC-14); fix any step that fails. | P0 | P9-X01 | Setup works using README only. | [ ] |
| P9-X04 | Final consistency pass over the eight documents versus the code (names, statuses, endpoints, folders). | P0 | P8-B07 | Docs match implementation; update docs, not memory. | [ ] |
| P9-X05 | Secret scan of Git history; rotate any exposed key. | P0 | – | No secrets committed (AC-15). | [ ] |
| P9-X06 | Prepare presentation: problem (B1), the four principles, live demo, limitations, future scope; no unmeasured claims. | P0 | P9-X02 | Slides ready. | [ ] |
| P9-X07 | Deployment preparation (optional): production build, reverse-proxy notes, persistent volume notes. | P2 | P9-X03 | Notes verified or removed. | [ ] |
| P9-X08 | Optional: Docker packaging, Alembic baseline. | P2 | P9-X03 | – | [ ] |

---

## 11. Suggested Work Split for Two Members

A proposed split – adjust to actual skills. Names are placeholders: **Member A** (backend and AI lead) and **Member B** (full-stack: procurement backend and frontend lead). Agree the API contract (OpenAPI at `/docs`) at the end of Phase 2 so both can work in parallel.

| Area | Member A | Member B |
|---|---|---|
| Phase 1 | Backend skeleton, config, errors (P1-B01…B05) | Repo, frontend skeleton, shell (P1-X01, P1-F01…F03) |
| Phase 2 | DB layer, models, init script, security, audit, users API (P2-B01…B11) | Money/text utils tests, fixtures, API client, login, shared components (P2-B06, P2-B12, P2-F01…F03) |
| Phase 3 | Approval service and separation of duties (P3-B07…B10) | Requests, vendors, quotations, PO services + procurement pages (P3-B01…B06, P3-F01…F07) |
| Phase 4 | Extraction, Gemini wrapper, verification rules, duplicates, exceptions, payment-ready (P4-B01…B12, B14…B16) | Finance and exception pages (P4-F01…F06); invoice endpoints (P4-B13) |
| Phase 5 | Workflow engine, failure/retry, passport API (P5-B01…B05, B08) | Dashboard and audit endpoints (P5-B06, B07) |
| Phase 6 | – (support) | Dashboard, Passport page, History, Admin (P6-F01…F08) |
| Phase 7 | Real Gemini runs, rule tuning (P7-X02, X03, X05) | UI walkthrough, role checks (P7-X01, X04, X06) |
| Phase 8 | TS-01…TS-10 integration tests, concurrency (P8-B02, B03, B05) | Fixtures/generator, extra tests, review checklist (P8-B01, B04, B06, B07) |
| Phase 9 | Secret scan, deployment notes (P9-X05, X07) | Seed, demo script, README validation, slides (P9-X01…X04, X06) |

**Working agreements:** one owner per task; pull requests reviewed by the other member; the OpenAPI schema is the contract; status/enum changes are made in `models/enums.py`, `DATABASE.md`, `statusMaps.js` and the spec together; update the docs in the same pull request as behaviour changes.

## 12. Definition of Done (MVP)

- [ ] All `P0` tasks ticked and verified.
- [ ] Acceptance criteria AC-01…AC-15 in [PROJECT_SPEC.md §19](PROJECT_SPEC.md#19-acceptance-criteria) met.
- [ ] Test scenarios TS-01…TS-10 pass.
- [ ] No payment execution anywhere; no secrets committed; README verified from a clean clone.
- [ ] Documents updated to match the implementation.

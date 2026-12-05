# ZYVEX

### Work, without the chaos.

**Team:** TuringTesters · **Hackathon track:** Automation · **Problem statement:** B1 – *Replace a department, not a task*

> **Status:** this repository currently contains the project blueprint (eight Markdown documents). The application code described below is built from these documents; commands in this README describe the intended setup and must be verified once the code exists (task P9-X03 in [TASKS.md](TASKS.md)).

---

## 1. Overview

ZYVEX is an AI-assisted departmental workflow automation platform. It connects work that normally lives in spreadsheets, e-mail and disconnected tools, and carries each request from the first request to a verified outcome, involving people only when judgment, clarification or approval is needed.

The first version connects **Procurement** and **Finance** through the **Procure-to-Pay (P2P)** workflow: *purchase request → quotations → purchase order → approval → supplier invoice → AI extraction → automatic verification → exception review → payment-ready record.*

## 2. Problem Being Solved

In many companies a purchase request is raised in one tool, quotations sit in inboxes, the order is a spreadsheet, and the supplier invoice arrives as a PDF that someone re-types and manually compares with the order. Discrepancies surface late, approvals are chased by e-mail, and nobody can see the whole story of a request.

## 3. Alignment with B1 – "Replace a department, not a task"

ZYVEX automates a **chain of work across two departments**, not a single step:

- clean cases (an invoice that matches its approved purchase order) need **no manual data entry and no manual comparison**;
- people handle only what rules cannot decide – sourcing, purchase-order approval, and exceptions;
- every request has a **Request Passport**, so Procurement and Finance work on one connected record.

ZYVEX replaces the department's *manual coordination and checking*, not its people or its judgment.

## 4. Main Features

| Area | Highlights |
|---|---|
| Procurement | Purchase requests, vendors, quotations with comparison, supplier selection, purchase orders, PO approval |
| Finance | Invoice PDF upload, Gemini field extraction, schema validation, invoice-to-PO matching, duplicate detection, payment-ready records |
| Workflow engine | Request lifecycle, statuses, automatic next step, visible cross-department dependencies, safe retries |
| Approval Centre | One queue for PO approvals and invoice-exception approvals; clarification requests; approval history; no self-approval |
| Exception Centre | Categorised exceptions with a plain-language reason and supporting evidence (e.g. PO ₹10,00,000.00 vs invoice ₹10,50,000.00 → difference ₹50,000.00) |
| Audit | Request Passport timeline and an append-only audit log |
| Dashboard | Live statistics from the database (never hard-coded) |
| Security | Five roles enforced in the backend; validated uploads; secrets only in environment variables |

**Four principles:** **Request Passport** · **Exception-First Automation** · **Evidence-Backed Decisions** · **Cross-Department Coordination**.

**Important:** ZYVEX does **not** execute payments. The workflow ends at a verified, approved *payment-ready record*. AI only reads invoices; matching, money arithmetic and routing are deterministic code, and AI never approves anything.

## 5. Technology Stack

| Layer | Technology |
|---|---|
| Frontend | React (JavaScript/JSX), Vite, `react-router-dom` |
| Backend | Python, FastAPI, Uvicorn |
| AI | Google Gemini API (`google-genai` SDK) |
| Database | SQLite (via SQLAlchemy 2.x) |
| PDF text | PyMuPDF |
| Validation | Pydantic v2 |
| Version control | Git and GitHub |

Details and the full dependency list: [TECH_STACK.md](TECH_STACK.md).

## 6. Architecture Overview

A **modular monolith**: the React single-page app calls a FastAPI REST API; services hold business rules; one workflow engine owns request state; SQLite stores data; uploaded PDFs live in a local folder; Gemini is the only external service. See [ARCHITECTURE.md](ARCHITECTURE.md) for diagrams.

## 7. Documentation Map

| Document | Contents |
|---|---|
| [README.md](README.md) | This guide |
| [PROJECT_SPEC.md](PROJECT_SPEC.md) | Functional specification, rules, statuses, test scenarios, acceptance criteria |
| [FEATURES.md](FEATURES.md) | Prioritised features and the MVP boundary |
| [TECH_STACK.md](TECH_STACK.md) | Technologies, dependencies, environment variables, security |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Modules, workflow engine, diagrams, API |
| [DATABASE.md](DATABASE.md) | Tables, constraints, ER diagram, duplicate detection |
| [UI_DESIGN.md](UI_DESIGN.md) | Pages, navigation, states |
| [TASKS.md](TASKS.md) | Phased development checklist and work split |

## 8. Folder Structure

```
zyvex/
├── README.md  PROJECT_SPEC.md  FEATURES.md  TECH_STACK.md
├── ARCHITECTURE.md  DATABASE.md  UI_DESIGN.md  TASKS.md
├── .gitignore
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── core/        # config, database, security, deps, errors, logging
│   │   ├── models/      # SQLAlchemy models + enums
│   │   ├── schemas/     # Pydantic schemas (incl. extraction)
│   │   ├── routers/     # REST endpoints
│   │   ├── services/    # workflow engine, procurement, invoice, extraction,
│   │   │                # verification, approval, exception, audit, dashboard
│   │   └── utils/       # money, text normalisation, files, idempotency
│   ├── scripts/         # init_db.py, seed_demo.py, make_sample_invoices.py
│   ├── tests/           # unit/, integration/, fixtures/invoices/
│   ├── storage/         # uploaded PDFs (git-ignored)
│   ├── requirements.txt  requirements-dev.txt  .env.example
└── frontend/
    ├── src/             # api/, auth/, components/, pages/, hooks/, utils/, styles/
    ├── index.html  package.json  vite.config.js  .env.example
```

## 9. Prerequisites

- **Python 3.11+** and `pip`
- **Node.js 20 LTS+** and `npm`
- **Git**
- A **Gemini API key** from Google AI Studio
- (Optional) a SQLite viewer such as DB Browser for SQLite

## 10. Environment Setup

```bash
git clone <your-repository-url> zyvex
cd zyvex
```

Create the backend environment file and edit it:

```bash
cd backend
cp .env.example .env          # Windows PowerShell: Copy-Item .env.example .env
```

Set at least these values in `backend/.env` (never commit this file):

| Variable | Notes |
|---|---|
| `SECRET_KEY` | Long random string, e.g. `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
| `GEMINI_API_KEY` | Your Gemini key |
| `GEMINI_MODEL` | A current Gemini model ID chosen from Google's model list |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD` | First administrator account |
| `DEMO_USER_PASSWORD` | Password for demo users (only if you run the demo seed) |

All variables are documented in [TECH_STACK.md §12](TECH_STACK.md#12-environment-variables). Frontend: `frontend/.env.example` → `frontend/.env` with `VITE_API_BASE_URL=http://localhost:8000/api/v1`.

## 11. Backend Setup

```bash
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
```

## 12. Database Initialisation

SQLite needs no server. From `backend/` with the virtual environment active:

```bash
python -m scripts.init_db          # creates zyvex.db, tables, departments, first admin
python -m scripts.seed_demo        # optional: demo users, vendors and the 20-laptop request
```

Both scripts are safe to re-run. To reset everything, stop the backend and delete `backend/zyvex.db` and `backend/storage/`.

## 13. Frontend Setup

```bash
cd frontend
npm install
cp .env.example .env               # Windows PowerShell: Copy-Item .env.example .env
```

## 14. Running Locally

Terminal 1 – backend (from `backend/`, virtual environment active):

```bash
uvicorn app.main:app --reload --port 8000
```

Terminal 2 – frontend (from `frontend/`):

```bash
npm run dev
```

| What | URL |
|---|---|
| App | http://localhost:5173 |
| API | http://localhost:8000/api/v1 |
| API docs (Swagger) | http://localhost:8000/docs |
| Health check | http://localhost:8000/api/v1/health |

Run tests: `cd backend && pytest`.

## 15. Gemini API Configuration

1. Create a key in Google AI Studio and put it in `backend/.env` as `GEMINI_API_KEY`. Never commit it; if it leaks, revoke it.
2. Choose a current Gemini model from Google's documentation and set `GEMINI_MODEL`.
3. Gemini is used **only** to extract invoice fields into a fixed JSON schema; responses are re-validated with Pydantic, and failures become reviewable exceptions rather than silent errors.
4. **Data notice:** invoice text is sent to Google's Gemini API. Check the current terms for your plan and use **synthetic invoices** for demos (`python -m scripts.make_sample_invoices` generates them).
5. Automated tests use a fake Gemini client and need no key.

## 16. Sample / Demo Workflow – Purchasing 20 Laptops

The demo seed uses tax-free amounts so the headline numbers are exact. Seeded users: a Finance Employee (requester/uploader), a Procurement Employee, and a Manager.

1. **Request.** The requester submits "20 laptops". ZYVEX assigns a Request Passport (e.g. `ZVX-2026-000001`); status shows *Waiting on Procurement*.
2. **Procurement.** Accept the request, add quotations from several suppliers, compare, select one (20 × ₹50,000.00 = ₹10,00,000.00), generate the purchase order, submit it.
3. **Approval.** The Manager (who did not create the PO) approves it in the Approval Centre. The passport shows *Waiting on Finance – awaiting supplier invoice*.
4. **Invoice.** The Finance Employee uploads a sample invoice PDF for ₹10,50,000.00 against the PO.
5. **Extraction and verification.** Gemini extracts the fields; ZYVEX validates them and compares with the PO.
6. **Exception.** ZYVEX raises an amount-mismatch exception showing PO ₹10,00,000.00, invoice ₹10,50,000.00, difference ₹50,000.00, and explains why. Workflow: *Exception review*.
7. **Human decision.** The Manager (not the uploader or requester) approves with a comment, rejects, or requests clarification from Procurement.
8. **Completion.** After approval ZYVEX creates a **payment-ready record** and marks the workflow complete. **No payment is made.**

Also try: a matching invoice (fully automatic), a duplicate invoice, a repeated upload, an unreadable PDF, and an attempt to approve your own request.

## 17. Known Limitations

- **No payment execution** – by design.
- Invoices must be uploaded against a selected, approved PO; automatic linking is not included.
- One PO per request and one active invoice per PO; no partial invoices, credit notes or goods-receipt matching.
- INR only; whole-number quantities; single-level approval.
- Text-based PDFs only; **scanned/image PDFs are not read** (no OCR) and are reported as unreadable.
- Duplicate detection is a screen with documented limits, not proof ([DATABASE.md §11](DATABASE.md#11-duplicate-detection-strategy)).
- Extraction quality depends on Gemini and invoice layout; low-confidence or inconsistent results are routed to humans, but no accuracy figure is claimed – it must be **measured**.
- SQLite allows one writer at a time; background processing runs inside the API process and is recovered after restart only by the stale-job sweep.
- No e-mail notifications; sessions use a single access token without refresh.
- Several rules are *proposed decisions* awaiting team confirmation ([PROJECT_SPEC.md §20](PROJECT_SPEC.md#20-proposed-decisions-register-and-open-questions)).

## 18. Future Scope

Other departments (HR, IT, Legal, Customer Support) reusing the passport, workflow, approval and audit services; partial deliveries/invoices and three-way matching; multi-level approvals; e-mail invoice ingestion and automatic PO linking; OCR for scanned invoices; notifications; PostgreSQL and a task queue; SSO; ERP integration; and – only as a separate, carefully controlled project – payment execution. See [FEATURES.md §5](FEATURES.md#5-future-scope-f--explicitly-not-in-the-mvp).

---

*ZYVEX – Work, without the chaos. Built by TuringTesters.*

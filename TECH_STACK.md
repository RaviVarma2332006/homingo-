# ZYVEX – Technology Stack and Dependencies

> Work, without the chaos. · Team TuringTesters · Track: Automation · Problem statement B1

This document lists every technology and library ZYVEX uses, why, and whether it is **mandatory** or **optional**. The guiding rule from the brief: *do not add unnecessary libraries*. Anything not listed here needs a written justification before it is added.

Version policy: no version numbers are fixed in these documents because they age quickly. On first successful install, freeze exact versions (`pip freeze > requirements.txt`; commit `package-lock.json`). Proposed runtime baselines: **Python 3.11+** and **Node.js 20 LTS+** (proposed, confirm).

## 1. Summary

| Area | Technology | Status |
|---|---|---|
| Frontend | React | Mandatory |
| Frontend language | JavaScript (JSX) | Mandatory |
| Frontend build tool | Vite | Mandatory (proposed, PD-19) |
| Backend language | Python | Mandatory |
| Backend framework | FastAPI (served by Uvicorn) | Mandatory |
| AI integration | Google Gemini API via the official `google-genai` SDK | Mandatory |
| Database | SQLite | Mandatory |
| ORM | SQLAlchemy 2.x | Mandatory (proposed, PD-23) |
| PDF text extraction | PyMuPDF | Mandatory |
| Data validation | Pydantic v2 | Mandatory |
| API style | REST + JSON, OpenAPI docs from FastAPI | Mandatory |
| Version control | Git and GitHub | Mandatory |
| OCR | – | Optional / future, **not** part of the MVP |

## 2. Frontend

| Item | Purpose | Status |
|---|---|---|
| `react`, `react-dom` | UI library | Mandatory |
| `react-router-dom` | Client-side routing (14 pages) | Mandatory |
| `vite`, `@vitejs/plugin-react` | Dev server, bundling, JSX transform | Mandatory |
| Browser `fetch` (wrapped in `api/apiClient.js`) | HTTP calls | Mandatory – no library needed |
| Plain CSS with design tokens (`styles/tokens.css`) | Styling | Mandatory (no component library) |
| `tailwindcss` | Utility-class styling | Optional – only if the team prefers it over plain CSS |
| `@tanstack/react-query` | Server-state caching | Optional – only if hand-written `useAsync` becomes painful |
| `eslint`, `prettier` | Linting/formatting | Optional, recommended |
| `vitest`, `@testing-library/react` | Component tests | Optional (backend tests are the priority) |
| `axios` | HTTP | **Not used** – `fetch` is sufficient |
| Charting library | Dashboard charts | **Not used** – dashboard uses number cards and CSS bars |

TypeScript is intentionally not used (brief specifies JSX).

## 3. Backend

### 3.1 Mandatory runtime dependencies

| Package | Purpose |
|---|---|
| `fastapi` | Web framework, routing, dependency injection, OpenAPI |
| `uvicorn[standard]` | ASGI server |
| `sqlalchemy` (2.x) | ORM, constraints, partial indexes, transactions |
| `pydantic` (v2) | Request/response schemas **and** the `ExtractedInvoice` AI contract |
| `pydantic-settings` | Typed configuration from environment/`.env` (used only in `core/config.py`) |
| `python-multipart` | Multipart form parsing for invoice upload (required by FastAPI file uploads) |
| `email-validator` | E-mail validation for Pydantic `EmailStr` |
| `PyMuPDF` | PDF validation and text extraction |
| `google-genai` | Official Google Gen AI SDK for the Gemini API (structured JSON output) |
| `PyJWT` | Signing and verifying access tokens |
| `bcrypt` | Password hashing (used directly; fewer moving parts than a wrapper library) |

### 3.2 Development/test dependencies (`requirements-dev.txt`)

| Package | Purpose | Status |
|---|---|---|
| `pytest` | Test runner | Mandatory for dev |
| `httpx` | Required by FastAPI `TestClient` | Mandatory for dev |
| `pytest-cov` | Coverage report | Optional |
| `ruff` | Lint + format | Optional, recommended |

Synthetic invoice PDFs for tests/demos are generated with **PyMuPDF itself** (`scripts/make_sample_invoices.py`), so no PDF-generation library is added.

### 3.3 Optional / deliberately excluded

| Item | Decision |
|---|---|
| `alembic` | Optional. Adopt only when schema changes must preserve existing data (PD-23). |
| OCR (e.g., Tesseract or a cloud OCR) | Optional future. Scanned PDFs are flagged `INVALID_DOCUMENT` in the MVP (PD-10). |
| `passlib`, `python-jose`, `python-dotenv`, `requests` | Not needed (bcrypt direct, PyJWT, pydantic-settings, `httpx`/SDK). |
| Celery, Redis, RabbitMQ, Kafka | **Excluded.** `BackgroundTasks` is enough (PD-11). |
| LangChain, CrewAI, vector databases, multi-agent frameworks, multiple AI providers | **Excluded.** One provider, one prompt, one schema. |
| Kubernetes, microservices | **Excluded.** Modular monolith. |

### 3.4 Illustrative `requirements.txt` (unpinned names – freeze after first install)

```text
fastapi
uvicorn[standard]
sqlalchemy
pydantic
pydantic-settings
python-multipart
email-validator
PyMuPDF
google-genai
PyJWT
bcrypt
```

`requirements-dev.txt`:

```text
-r requirements.txt
pytest
httpx
pytest-cov
ruff
```

## 4. Database

**SQLite** with SQLAlchemy 2.x. Required PRAGMAs (`foreign_keys=ON`, `journal_mode=WAL`, `busy_timeout`) are set on every connection. Money is stored as integer paise. Full design in [DATABASE.md](DATABASE.md). Path comes from `DATABASE_URL` (default `sqlite:///./zyvex.db`, relative to `backend/`).

## 5. AI Integration (Gemini)

| Aspect | Decision |
|---|---|
| Provider/SDK | Google Gemini API through the official `google-genai` Python SDK. |
| Role | **Extraction only** – read invoice text and return fields as JSON. Never approves, matches, calculates or decides (BR-07). |
| Output control | JSON MIME type + response schema in the request, **and** re-validation with Pydantic after the response (the SDK's own parsing is not trusted). |
| Model ID | Set by `GEMINI_MODEL`. The exact model is **not fixed here**: choose a current, cost-appropriate Gemini model from the official model list at implementation time and record it in `.env.example`. |
| Reliability | Timeout, limited retries with back-off, handling of empty/truncated/non-JSON output, raw response stored (BR-32). |
| Key | `GEMINI_API_KEY` from Google AI Studio; read only in `core/config.py`; never committed. |
| Data handling | Invoice text is sent to Google's API. Check the current Gemini API terms for how submitted content may be used on your plan, and use synthetic data for demos. |
| Testing | The Gemini wrapper is the only module importing the SDK and is replaced by a fake in tests; no test needs a real key. |

## 6. Document Processing

| Item | Detail |
|---|---|
| PyMuPDF | Opens the PDF, detects encryption/corruption, counts pages, extracts text. |
| File validation | Extension, MIME type, `%PDF-` signature, size, page limit (BR-30), implemented in `utils/files.py`. |
| Scanned PDFs | No OCR in the MVP → `INVALID_DOCUMENT`. Optional future: OCR fallback, or sending page images to a multimodal model. |

## 7. Validation Libraries

| Layer | Tool |
|---|---|
| API inputs/outputs | Pydantic schemas in `schemas/` |
| AI output | `ExtractedInvoice` Pydantic model (strict dates, `Decimal` parsing) |
| Money | `utils/money.py` using `decimal.Decimal` and integer paise |
| Text matching | `utils/text_normalise.py` + stdlib `difflib` (no fuzzy-matching package) |
| Database | `CHECK`, `UNIQUE`, partial unique indexes ([DATABASE.md](DATABASE.md)) |

## 8. API Approach

REST over HTTP, JSON bodies, `/api/v1` prefix, OpenAPI at `/docs`, standard error body ([ARCHITECTURE.md §12](ARCHITECTURE.md#12-error-handling)), pagination by `limit`/`offset`, `Idempotency-Key` on create/upload/decision calls. CORS allows only the configured frontend origin(s).

## 9. Authentication and Authorisation

| Aspect | Decision (PD-12) |
|---|---|
| Authentication | E-mail + password, bcrypt hashes, JWT access token (HS256), expiry from `ACCESS_TOKEN_EXPIRE_MINUTES`; no refresh tokens in the MVP. |
| Token storage | Browser `sessionStorage`. (Trade-off: readable by injected scripts; mitigated by not rendering untrusted HTML and by short expiry. HttpOnly cookies are a possible future improvement.) |
| Authorisation | Role-based via `require_roles(...)` route dependencies, plus object-level checks (separation of duties) in services. User is reloaded from the database on every request. |
| First admin | Created by `init_db.py` from environment variables; demo users by `seed_demo.py` using `DEMO_USER_PASSWORD`. No default credentials are committed. |

## 10. Development Tools

| Tool | Use |
|---|---|
| Git + GitHub | Version control; feature branches; pull requests between the two members |
| VS Code (or any editor) | – |
| Postman / Swagger UI (`/docs`) | Manual API testing |
| DB Browser for SQLite (optional) | Inspecting `zyvex.db` |
| `pytest` | Unit and integration tests |
| `ruff`, `eslint`, `prettier` | Optional code quality |

`.gitignore` MUST include: `.env`, `*.db`, `backend/storage/`, `.venv/`, `node_modules/`, `dist/`, `__pycache__/`, `.pytest_cache/`.

## 11. Deployment Possibilities (beyond the hackathon demo; all optional)

| Option | Notes |
|---|---|
| **Local demo (default)** | `uvicorn` on port 8000 + `npm run dev` on port 5173. This is the supported path. |
| Single virtual machine | `uvicorn` behind a reverse proxy (Nginx/Caddy) with HTTPS; `npm run build` output served as static files; persistent disk for `zyvex.db` and `storage/`. |
| PaaS (Render, Railway, Fly.io, etc.) | Possible; SQLite and uploaded files **require a persistent volume**, otherwise data is lost on redeploy. |
| Docker / docker-compose | Optional convenience; not required and not part of the MVP task list. |
| Production hardening (future) | PostgreSQL, a task queue, object storage for PDFs, HttpOnly-cookie sessions, rate limiting, central logging. |

## 12. Environment Variables

Defined once in `backend/.env.example` and read only in `core/config.py`.

| Variable | Purpose | Example / default |
|---|---|---|
| `ZYVEX_ENV` | `development` / `production` | `development` |
| `SECRET_KEY` | JWT signing secret (≥ 32 random bytes) | *(generate; never commit)* |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Token lifetime | `60` |
| `DATABASE_URL` | SQLite path | `sqlite:///./zyvex.db` |
| `STORAGE_DIR` | Uploaded PDFs | `./storage` |
| `CORS_ORIGINS` | Allowed frontend origins | `http://localhost:5173` |
| `GEMINI_API_KEY` | Gemini credential | *(from Google AI Studio)* |
| `GEMINI_MODEL` | Model ID | *(choose from current Gemini docs)* |
| `GEMINI_TIMEOUT_SECONDS` | Per-call timeout | `60` |
| `GEMINI_MAX_RETRIES` | Extra attempts after the first | `2` |
| `MAX_UPLOAD_MB` | Upload size limit | `10` |
| `MAX_PDF_PAGES` | Page limit | `20` |
| `MIN_EXTRACTABLE_TEXT_CHARS` | Below this → `INVALID_DOCUMENT` | `50` |
| `DEFAULT_CURRENCY` | Currency | `INR` |
| `AMOUNT_TOLERANCE_MINOR` | Allowed total/tax difference in paise | `0` |
| `PRICE_TOLERANCE_MINOR` | Allowed unit-price difference in paise | `0` |
| `ITEM_MATCH_THRESHOLD` | Line-description similarity (0–1) | `0.85` |
| `POSSIBLE_DUPLICATE_DATE_WINDOW_DAYS` | Level-3 duplicate window | `7` |
| `EXTRACTING_STALE_MINUTES` | When a stuck `EXTRACTING` invoice is recovered | `10` |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD` | First admin created by `init_db.py` | *(set locally)* |
| `DEMO_USER_PASSWORD` | Password for demo users created by `seed_demo.py` | *(set locally)* |

Frontend `frontend/.env.example`: `VITE_API_BASE_URL=http://localhost:8000/api/v1`. (Vite exposes only variables prefixed `VITE_`; never place secrets there.)

## 13. Installation Commands

```bash
# Backend (from zyvex/backend)
python -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt

# Frontend (from zyvex/frontend)
npm install
```

Frontend project creation (done once by the team, then committed):

```bash
npm create vite@latest frontend -- --template react
cd frontend
npm install react-router-dom
```

## 14. Security Considerations

1. **Secrets:** only in environment variables; `.env` ignored by Git; `.env.example` has placeholders only. If a key is ever committed, revoke it immediately.
2. **Authorisation is server-side.** Frontend hiding is cosmetic. Separation-of-duties is enforced in services.
3. **Uploads:** validate extension, MIME, magic bytes, size, pages, encryption; store under generated names outside any static path; serve only through an authorised endpoint; never execute or render uploaded content.
4. **Prompt injection:** invoice text is untrusted; model output is data validated by Pydantic and rules; no tool use or actions are granted to the model.
5. **Passwords/tokens:** bcrypt hashes; strong `SECRET_KEY`; short token lifetime; user reloaded on each request; HTTPS in any non-local deployment.
6. **SQL injection:** parameterised ORM queries only.
7. **Data minimisation and logging:** never log API keys, tokens, passwords or full invoice text; audit events store summaries and evidence, not file contents.
8. **CORS:** restrict to configured origins; no wildcard with credentials.
9. **Dependencies:** minimal list; review additions; run `pip list --outdated` / `npm audit` before the demo.
10. **Third-party data flow:** invoice text goes to the Gemini API; use synthetic data for demonstrations and disclose this in the README.

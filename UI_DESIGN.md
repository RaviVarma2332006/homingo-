# ZYVEX – UI Design Specification

> Work, without the chaos. · Team TuringTesters · Track: Automation · Problem statement B1

The frontend is a React (JSX) single-page app. Priority: **clarity and usability over visual complexity**. Role-based hiding of controls is cosmetic only; the backend enforces permissions ([PROJECT_SPEC.md §7](PROJECT_SPEC.md#7-user-roles-and-permissions)). This is a design specification, not an implementation.

## 1. Overall Design

| Aspect | Specification |
|---|---|
| Style | Modern enterprise dashboard: left sidebar, top bar, content area on a light neutral background, white cards, generous whitespace. |
| Typography | One system sans-serif stack; sizes from a fixed scale (12/14/16/20/24/32 px); tabular numerals for money; headings semibold, body regular. |
| Spacing and layout | 4 px base unit; spacing tokens (4, 8, 12, 16, 24, 32); max content width ~1280 px; cards with 16–24 px padding. |
| Colour tokens | Defined in `styles/tokens.css`: neutral greys, one primary accent, and four semantic tones – success, warning, danger, info. Text/background pairs meet readable contrast. Colour is never the only status signal (badges also carry text/icon). |
| Money | Always `₹10,00,000.00` (Indian grouping) in tabular numerals, right-aligned in tables; differences shown with sign and colour plus text ("+₹50,000.00"). |
| Dates | Local time zone, `04 Dec 2026, 10:15`; relative age ("2 h ago") with the exact time on hover. |
| Responsive | Desktop first; tables scroll horizontally inside their container; sidebar collapses to a hamburger menu below ~900 px; forms stack to one column on narrow widths. |
| Accessibility | Keyboard-reachable controls, visible focus ring, labelled inputs, `aria-live` region for toasts/status changes, dialogs trap focus. |
| Branding | "ZYVEX" wordmark with tagline "Work, without the chaos." on the login page and in the page title. |

### 1.1 Status badges (single source: `utils/statusMaps.js`)

| Tone | Used for |
|---|---|
| Neutral (grey) | `SUBMITTED`, `DRAFT`, `UPLOADED`, `RECEIVED`, `NOT_SELECTED`, `INACTIVE`, `CANCELLED` |
| Info (blue) | `IN_PROCUREMENT`, `EXTRACTING`, `EXTRACTED`, `ACTIVE`, `PENDING`, `PENDING_APPROVAL`, `OPEN` (passport) |
| Warning (amber) | `WAITING_FOR_HUMAN`, `CLARIFICATION_REQUESTED`, `EXCEPTION`, open exceptions (MEDIUM/LOW) |
| Danger (red) | `FAILED`, `EXTRACTION_FAILED`, `REJECTED`, open HIGH exceptions |
| Success (green) | `APPROVED`, `ORDERED`, `VERIFIED`, `PAYMENT_READY`, `COMPLETED`, `READY`, `RESOLVED`, `SELECTED` |

Every badge shows the human label (e.g. "Awaiting invoice") with the raw status in a tooltip.

### 1.2 Shared components

`AppShell` (sidebar + topbar + global passport search) · `StatusBadge` · `MoneyText` · `DataTable` (sort, filter row, pagination) · `EvidencePanel` (label/value grid with PO vs invoice vs difference) · `StageTracker` (8 steps) · `DependencyBanner` · `Timeline` · `EmptyState` · `LoadingState` · `ErrorBanner` · `ConfirmDialog` · `Toast` · `FileDropzone` · `RoleGate` (cosmetic).

## 2. Loading, Error, Empty and Success States (apply everywhere)

| State | What the user sees |
|---|---|
| **Loading (page/list)** | Skeleton rows or a spinner with text ("Loading purchase requests…"). Layout does not jump when data arrives. |
| **Loading (action)** | The clicked button shows a spinner and is disabled to prevent double submission; every submit also sends an `Idempotency-Key`. |
| **Processing (invoice)** | A progress panel with steps – Uploaded → Reading PDF → Extracting fields → Verifying → Result – polling every 2 s; the user may leave the page and return. |
| **Empty** | Illustration-free message plus the next action: "No purchase requests yet. Create the first request." (Action hidden if the role cannot create.) Dashboard shows zeros, never sample numbers. |
| **Error (page)** | `ErrorBanner` with the server's `message`, the `request_id` in small text, and a Retry button. |
| **Error (field)** | Inline message under the field from `422 details`; focus moves to the first invalid field. |
| **Forbidden (403)** | "You don't have permission to do this" with the reason from the server; page remains usable. |
| **Conflict (409)** | "This item changed while you were working" – content refreshes automatically; the user reapplies the action. |
| **Session expired (401)** | Redirect to login with a message; return to the original page after sign-in. |
| **Success** | Toast (e.g. "Purchase order submitted for approval") and the page updates in place; creation redirects to the new record's detail page showing the **passport number**. |
| **Idempotent repeat** | If an upload returns `already_exists`, an info message: "This file was already uploaded for this purchase order" and the existing invoice opens. |

## 3. Navigation Structure

Sidebar (items hidden when the role has no access; the Viewer sees read-only versions):

| Group | Item | Route | Roles |
|---|---|---|---|
| – | Dashboard | `/dashboard` | all |
| Procurement | Procurement Workspace | `/procurement` | all (write: Procurement) |
| | New Purchase Request | `/requests/new` | Procurement, Finance, Manager |
| Finance | Finance Workspace | `/finance` | all (limited for Procurement/Viewer) |
| | Upload Invoice | `/invoices/upload` | Finance |
| Governance | Approval Centre | `/approvals` | Manager (decide); others view own submissions |
| | Exception Centre | `/exceptions` | all (detail per role) |
| | Workflow History | `/history` | all |
| Administration | Users and Departments | `/admin/users` | Admin |

Other routes (reached from links): `/login`, `/requests/:id`, `/requests/:id/quotations`, `/purchase-orders/:id`, `/invoices/:id`, `/passports/:passportNo`.

Top bar: global search (passport/PO/invoice number → opens the passport), current user + role badge, sign out. Breadcrumbs on detail pages; every record shows a link to its **Passport**.

```
Dashboard ─┬─ Procurement Workspace ── Request Details ─┬─ Quotation Comparison
           │                                             └─ PO Details ── Approval Centre
           ├─ Finance Workspace ── Invoice Upload ── Invoice Details ── Exception Centre / Approval Centre
           ├─ Approval Centre ── (PO | Invoice exceptions) detail
           ├─ Exception Centre ── Exception detail ── Invoice Details
           ├─ Workflow History ── Passport view
           └─ Admin / Users
(Every record ── Passport view)
```

## 4. Pages

Each page lists purpose, main components, displayed information, actions, status indicators and navigation.

### 4.1 Login
- **Purpose:** authenticate.
- **Components:** wordmark + tagline, e-mail and password fields, Sign in button, error banner.
- **Information:** none beyond the form; generic failure message ("Incorrect e-mail or password").
- **Actions:** sign in. No self-registration.
- **States:** loading on submit; disabled-account message; session-expired notice.
- **Navigation:** success → `/dashboard` (or the originally requested page).

### 4.2 Main Dashboard
- **Purpose:** at-a-glance status.
- **Components:** six stat cards; "Needs my attention" list; department activity panel; recent activity feed.
- **Information:** total requests, active workflows, pending approvals, open exceptions, completed workflows (all from `GET /dashboard/summary`); per department: workflows waiting on it, open items assigned to its roles, events in last 7 days; the current user's pending approvals/exceptions.
- **Actions:** click a card to open the filtered list (e.g. open exceptions); open items from the attention list.
- **Status indicators:** badges in lists; cards turn warning tone only when > 0 for approvals/exceptions.
- **Navigation:** to Approval Centre, Exception Centre, Procurement/Finance Workspaces, Passport view.
- **Empty:** all zeros with a "Create the first request" call to action.

### 4.3 Procurement Workspace
- **Purpose:** Procurement's work queue.
- **Components:** tabs (To accept · In procurement · PO preparation · Awaiting PO approval · All), filter bar (status, department, requester, text), `DataTable`, "New request" button.
- **Information per row:** passport number, request number, title, requester, requesting department, priority, status badge, age, "waiting on".
- **Actions:** open request; accept/reject (Procurement) from row menu; create request.
- **Navigation:** row → Request Details; passport number → Passport view.

### 4.4 Purchase Request Details
- **Purpose:** view and act on one request.
- **Components:** header (passport no., request no., status, priority), `StageTracker`, `DependencyBanner`, line-items table, justification, linked-records panel (quotations count, PO, invoices, payment-ready), action bar.
- **Information:** requester, department, needed-by date, estimated total, status history (last events).
- **Actions:** Procurement: Accept, Reject (reason dialog), Add quotations, Generate PO; requester/Admin: Cancel (confirm dialog).
- **Status indicators:** request badge; workflow run badge; waiting-on department.
- **Navigation:** → Quotation Comparison, PO Details, Invoice Details, Passport view.

### 4.5 Vendor and Quotation Comparison
- **Purpose:** manage vendors, record and compare quotations, select a supplier.
- **Components:** vendor picker with "Add vendor" drawer (name, tax ID, contacts); "Add quotation" form with line-item grid and live arithmetic check display; **comparison table** – one column per quotation: vendor, reference, subtotal, tax, total, delivery days, payment terms, validity, per-line unit prices; lowest total highlighted with text "Lowest total".
- **Information:** difference vs lowest (+₹…); selection justification field appears and is required when BR-14 applies (fewer than two quotations or not the lowest).
- **Actions:** add/edit vendor; add quotation; Select supplier (confirm dialog); Generate PO after selection.
- **Status indicators:** quotation badges `RECEIVED` / `SELECTED` / `NOT_SELECTED`; vendor `ACTIVE`/`INACTIVE`.
- **Navigation:** back to Request Details; Generate PO → PO Details.

### 4.6 Purchase Order Details
- **Purpose:** review a PO and drive it through approval.
- **Components:** PO header (PO number – shown prominently because suppliers must quote it on invoices), vendor card, line items and totals, terms/notes (editable while `DRAFT`), approval panel with history and comments, `StageTracker`.
- **Actions:** Procurement: Edit terms, Submit for approval (optional named approver or "Any manager"), Reopen after rejection. Manager (not creator/requester): Approve, Reject (comment required), Request clarification. Requester: answer clarification.
- **Status indicators:** PO badge, approval badge, waiting-on.
- **Navigation:** → Request Details, Approval Centre item, Passport view, linked invoices.

### 4.7 Finance Workspace
- **Purpose:** Finance's work queue.
- **Components:** tabs (Awaiting invoice · Processing · Needs fixing · In exception review · Payment-ready · All); `DataTable`; "Upload invoice" button.
- **Information per row:** passport no., PO number, vendor, PO total, invoice status badge, verification outcome ("Matched" / "2 exceptions"), waiting-on, age. Procurement and Viewer see status only (no values).
- **Actions:** open invoice; upload; reprocess failed ones.
- **Navigation:** → Invoice Details, Invoice Upload, PO Details, Passport view.

### 4.8 Invoice Upload and Processing
- **Purpose:** upload and watch processing.
- **Components:** PO selector (only `APPROVED` POs without an active invoice, with PO number, vendor, total), `FileDropzone` (PDF only, shows size limit), upload button, then a **processing panel** with the step list and live status.
- **Information:** file name/size, upload time, current step, result summary (verified / n exceptions / failed with reason).
- **Actions:** choose PO and file; upload; view result; "Upload another".
- **Status indicators:** invoice status badge; step indicators.
- **States:** client-side type/size hint; server rejection (invalid PDF) shown as an error with the specific reason and nothing stored; "already uploaded" info message; Gemini failure shows "Extraction failed – the file is safe. You can retry from the invoice page."
- **Navigation:** on completion → Invoice Details.

### 4.9 Invoice Details and Verification
- **Purpose:** show extracted data, rule results and evidence; take fix actions.
- **Layout:** left: PDF preview (inline, authorised); right: tabs.
- **Tabs:** *Extracted data* (supplier, invoice no., date, PO ref, currency, line items, subtotal, tax, total; manually entered and uncertain fields flagged) · *Verification* (every rule VR-01…VR-13 as Passed / Failed / Not evaluated with the inputs) · *Exceptions* (list with reason + `EvidencePanel`) · *History* (events for this invoice).
- **Evidence example (amount mismatch):** `PO total ₹10,00,000.00 | Invoice total ₹10,50,000.00 | Difference +₹50,000.00 (5.00% above PO)` plus the plain-language reason.
- **Actions:** Finance: Reprocess (failed), Enter missing fields (only blank fields editable), Reject invoice (reason); Manager: Reject; decision buttons for approvals appear in the Approval Centre and in a panel here when the user is the authorised reviewer.
- **Status indicators:** invoice badge, per-rule icons with text, exception severity.
- **Navigation:** → PO Details, Passport view, Approval Centre item, Exception detail.

### 4.10 Unified Approval Centre
- **Purpose:** one queue for PO approvals and invoice-exception approvals.
- **Components:** tabs (Pending for me · All pending · Clarification · Decided), type filter (PO / Invoice exceptions), `DataTable`, detail drawer.
- **Information per row:** type, passport no., subject (PO number or invoice ref), vendor, amount, "n exceptions" (for invoices), requester, assignee/pool, status, age.
- **Drawer content:** summary of the subject; for invoices the exception list with `EvidencePanel`; comment thread (clarifications and decision notes); approval history.
- **Actions:** Approve, Reject (comment required), Request clarification (choose user or department + text), Respond to clarification (for the addressed person/requester), Assign (Admin/Manager). Buttons are disabled with an explanatory tooltip when the user is the creator/uploader/requester ("You cannot approve your own request").
- **Status indicators:** approval badge, age highlighting for old items, severity of the worst exception.
- **Navigation:** → PO Details, Invoice Details, Passport view.

### 4.11 Exception Centre
- **Purpose:** see and triage every exception.
- **Components:** filters (status default Open, category, severity, department/assignee, text), summary chips by category, `DataTable`, detail drawer.
- **Information per row:** exception number, category label, severity, passport no., invoice ref, short reason, class (Needs review / Needs fix), assignee, status, age; "Awaiting clarification from Procurement" derived from the approval.
- **Drawer content:** full reason, `EvidencePanel` (PO value, invoice value, difference, rule ID), duplicate matches with links and the documented limitation note, related approval status.
- **Actions:** Assign (Admin/Manager); open the invoice; fix actions for Finance on fix-required items (Reprocess / Enter missing fields / Reject and re-upload); Admin: Retry workflow for `WORKFLOW_ERROR`.
- **Navigation:** → Invoice Details, Approval Centre item, Passport view.
- **Empty:** "No open exceptions."

### 4.12 Request Passport / Workflow Details
- **Purpose:** the continuous lifecycle view of one request.
- **Components:** header (passport number, title, requester, status, age), `StageTracker` (done/current/pending/blocked), `DependencyBanner` ("Waiting on Finance – awaiting supplier invoice"), linked records cards (Request, Quotations with selected one, PO, Invoices, Approvals, Exceptions, Payment-ready record), `Timeline` with actor, time and summary.
- **Information:** all linked record numbers with statuses and (role-permitting) amounts; financial detail in events is redacted for Viewer.
- **Actions:** Retry workflow (Admin/stage owner, visible only when `FAILED`); jump to any linked record.
- **Status indicators:** workflow run badge, failure message with `last_error` summary and retry count.
- **Navigation:** to every linked record; from everywhere via passport number or global search.

### 4.13 Workflow History
- **Purpose:** browse activity across requests.
- **Components:** filters (date range, event type, passport, actor, department), event table, export disabled in MVP.
- **Information:** time, passport number, event type, summary, actor (USER/SYSTEM), entity link. Global audit visibility for Admin/Manager; other roles see events of requests they can view, with redaction for Viewer.
- **Actions:** filter, open passport/entity.
- **States:** empty ("No events match the filters").

### 4.14 Admin / User Management
- **Purpose:** manage users and departments (Admin only).
- **Components:** user table, "Add user" form (name, e-mail, role, department, initial password), edit drawer (role, department, active toggle), departments list (seeded Procurement, Finance, Management).
- **Information:** role, department, active status, last login.
- **Actions:** create user, change role/department, deactivate/reactivate, reset password. Admins cannot delete users; the system keeps history.
- **Status indicators:** Active/Inactive badge; role badge.
- **Navigation:** none beyond the sidebar.

## 5. Role-Specific Notes

| Role | Experience |
|---|---|
| Admin | Sees all pages; no approve buttons; admin page; retry actions. |
| Procurement Employee | Procurement workspace actions; finance pages show statuses only. |
| Finance Employee | Finance workspace actions; upload; fix actions. |
| Manager | Approval Centre decisions; invoice details and downloads. |
| Viewer | All pages read-only; no buttons for changes; financial values in invoices/events hidden. |

## 6. Key User Flows (for usability testing)

1. **Raise request:** New Request → submit → redirected to Request Details with passport number and "Waiting on Procurement".
2. **Source and order:** Accept → add vendors/quotations → compare → select → Generate PO → Submit.
3. **Approve PO:** Approval Centre → open item → Approve → passport shows "Waiting on Finance".
4. **Process invoice:** Upload → watch processing → Invoice Details (clean: payment-ready) or exceptions.
5. **Resolve exception:** Exception Centre → open ₹50,000 mismatch → read evidence → Approval Centre → Approve with comment → payment-ready record appears on the passport.
6. **Failure:** upload with Gemini unavailable → "Extraction failed" → Reprocess later → success.

Usability findings from such tests are to be recorded after implementation; none are claimed here.

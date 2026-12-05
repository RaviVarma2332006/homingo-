# ZYVEX checkpoint

## Run on Windows PowerShell

From the workspace root, start the API in one terminal. Use Python 3.11 or later.

```powershell
Set-Location backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:DEMO_USER_PASSWORD = 'ZyvexDemo!2026'
$env:SECRET_KEY = .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
.\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000
```

From the workspace root, start the UI in a second terminal. Use Node.js 20.19+ or 22.12+.

```powershell
Set-Location frontend
npm.cmd ci
npm.cmd run dev
```

Open [ZYVEX](http://127.0.0.1:5173/) or the [API docs](http://127.0.0.1:8000/docs).
The first API startup creates the three accounts using the demo password above. Subsequent starts retain the existing accounts and requests in `backend/zyvex.db`. Generating a new secret on restart requires signing in again.

## Demo logins

All three accounts use `ZyvexDemo!2026` with the commands above.

| Role | Email |
| --- | --- |
| Finance | `finance@zyvex.demo` |
| Procurement | `procurement@zyvex.demo` |
| Manager | `manager@zyvex.demo` |

All three can create and read requests under the role matrix in PROJECT_SPEC.md section 7.

## Milestone 1 verification

- Passed in Edge. Finance signed in and submitted a request with one line item. Passport `ZVX-2026-000003` showed Request submitted, Waiting on Procurement, and the Request created audit event attributed to Priya.
- Passed in Edge. A full page reload retained the Passport ID, line item, workflow step, waiting department, and audit event. The request appeared in the request list.
- Passed against the running API. Procurement, Manager, and a temporary Viewer fixture could read the Passport. The Viewer received HTTP 403 `FORBIDDEN` on submission, an unauthenticated submission received HTTP 401, and the denied request was absent from the list. The Viewer fixture was removed.
- Passed `npm.cmd run build`.

## Procurement and PO approval verification

Use the same Windows commands above. Startup adds the quote and purchase-order tables to the existing SQLite database. Finance, Procurement, and Manager can follow the same Passport through the handoffs.

- In Edge, Procurement accepted Finance request `ZVX-2026-000004`, recorded two distinct supplier quotes, compared totals and commercial terms, selected a supplier, generated a draft PO, and submitted it on the Passport page. Selection requires two suppliers for this demo, and choosing a higher total requires a reason.
- The draft copied the selected quote's 12 units at 175,099 paise each, 900 paise tax, and 2,102,088 paise total. The original request quantity was 10. The PO also carried the selected supplier, item description, delivery days, and payment terms.
- The API rejected premature approval, duplicate generation, repeat approval, supplier selection with one quote, a duplicate supplier, and higher-priced selection without a reason with HTTP 409. Simultaneous acceptance produced one success and one HTTP 409.
- Finance and Procurement received HTTP 403 when attempting approval. The API also blocked a Manager who raised the request and a PO creator temporarily reassigned to Manager in the verification database. The denied approval left the PO pending with Management and added no audit event.
- The Passport waited on Procurement through draft generation and on Management after submission. Eligible Manager approval alone moved it to `AWAITING_INVOICE` and Finance. The approved PO, approver, handoff, and all eight audit events survived a full browser reload.
- The Vite production build passed. Workflow verification ran on a copy of the existing demo database.

## Invoice and payment-ready verification

Install the updated backend requirements using the Windows commands above. Startup adds the invoice, review, evidence, and payment-ready tables to the existing database.

The Passport identifies extraction as **Local demo parser (labelled text PDF)**. Use the synthetic text PDFs in `fixtures`: `matching-invoice.pdf` references `PO-2026-00004` and `higher-price-invoice.pdf` references `PO-2026-00005`. Their baseline quote is Contoso, 12 units at 175,099 paise with 900 paise tax. The higher-price fixture adds 2,500 paise per unit. To generate the pair for other approved POs, run from `backend` and substitute the actual PO numbers. The generator also accepts supplier, quantity, price, tax, and increase options.

```powershell
.\.venv\Scripts\python.exe make_invoice_fixtures.py --matching-po PO-2026-00004 --higher-price-po PO-2026-00005 --output ..\fixtures\regenerated
```

- In Edge, Finance uploaded the matching fixture to `ZVX-2026-000004`. All five fields matched. The Passport created `PAY-2026-00004` automatically for 2,102,088 paise with no Manager review. The record survived a full reload.
- In Edge, Finance uploaded the higher-price fixture to `ZVX-2026-000005`. One Manager review opened and the comparison showed unit price 175,099 vs 177,599 paise and total 2,102,088 vs 2,132,088 paise. No payment-ready record existed while the review was pending. Manager approval with a comment created `PAY-2026-00005` for 2,132,088 paise. The record, evidence, and approval comment survived a full reload.
- The API returned HTTP 409 on repeat approval. The Passport response was unchanged and SQLite still contained exactly one payment-ready record for this request. A Finance decision returned HTTP 403, and a blank Manager comment returned HTTP 422.
- On separate Passport `ZVX-2026-000006`, rejection with a comment returned the request to Finance with no payment-ready record. Finance uploaded a corrected invoice, and the Passport retained the rejected invoice and decision in its history.
- The API rejected upload before PO approval, upload by a Manager, and an invalid PDF. A comparison check also verified supplier, PO reference, and quantity mismatches. The production build passed. Verification used a copy of the demo database.

## Fresh laptop demo verification

Follow [DEMO.md](DEMO.md) for fresh PowerShell startup, laptop PDF fixtures, and the exact clicks. Both paths passed end to end in Edge from a fresh SQLite database with only the three seeded demo accounts. The existing database was preserved.

- Mismatch Passport `ZVX-2026-000001` showed 20 laptops, a ₹10,00,000 PO, a ₹10,50,000 invoice, and **₹50,000 (5%)** total variance before Manager approval. The Passport waited on Management and had no payment-ready record at that point. After approval with a comment it showed `PAY-2026-00001` for ₹10,50,000 and all 12 audit events.
- Matching Passport `ZVX-2026-000002` produced `PAY-2026-00002` automatically for ₹10,00,000 and showed all 11 audit events. Both Passports and their full timelines survived a browser reload. A direct SQLite check confirmed exactly one payment-ready row per Passport.
- Added percentage formatting to the comparison variance, payment-ready summary, and timeline evidence. The production build passed. No demo blockers remain.

## Identical PDF duplicate verification

Verification used a fresh temporary SQLite database and generated PDFs. The existing demo databases were left untouched. The fix uses the stored invoice SHA-256 and the existing SQLite write transaction, so it requires no schema migration.

- The matching invoice on `ZVX-2026-000001` created exactly one automatically verified payment-ready record for ₹10,00,000.
- Uploading the same PDF to the second approved PO flagged `DUPLICATE_INVOICE` and cited `DEMO-MATCH-001`, `PO-2026-00001`, and `ZVX-2026-000001`. A direct Manager approval returned HTTP 409 and created no payment-ready row. The same check passed for a simulated pre-fix pending invoice with no stored duplicate finding. Rejecting the duplicate retained its invoice and finding in history.
- The distinct higher-price invoice on `ZVX-2026-000003` created exactly one payment-ready record for ₹10,50,000 after Manager approval.
- Concurrent uploads of the same PDF to two other approved POs resulted in one payment-ready row for that SHA-256. A direct Manager approval of the other upload returned HTTP 409. A SQLite query confirmed no SHA-256 was linked to multiple payment-ready rows.
- Headless Chrome showed the original invoice, PO, and Passport reference after reload and offered rejection for the duplicate. The Vite production build passed.

## Price fields, Manager comments, and favicon verification

The Vite production build passed. Headless Chrome ran the built frontend against a fresh temporary SQLite demo database.

- Estimated unit price on the request form and Unit price on the supplier quote form each accepted `10000000.00` and saved it successfully. Both fields blocked `10000000.01`, displayed the ₹1,00,00,000.00 limit beside the field, and sent no POST for the invalid amount.
- Both invoice approval and rejection blocked an empty comment and a comment containing three spaces, displayed “Enter a Manager comment.” beside the field, and sent no POST. A valid comment with surrounding spaces submitted trimmed text for each decision. Approval created the payment-ready record and rejection returned the Passport to Finance.
- Chrome loaded the local SVG favicon from Vite Preview with HTTP 200 and no favicon 404.

## Request Passport guidance and invoice findings verification

The Vite production build passed. Headless Chrome ran the built frontend against a fresh temporary SQLite database.

- The top summary showed the current stage and waiting department. During the Procurement, Management, and Finance handoffs, it showed the action available to the signed-in role and told other roles which department to wait for.
- The matching invoice showed all five comparisons, no findings summary, and one automatically created payment-ready record for ₹10,00,000.
- The price mismatch showed unit price and total variances above the table. The total summary showed PO ₹10,00,000.00, invoice ₹10,50,000.00, and a ₹50,000.00 (5%) difference. Manager approval created one payment-ready record for the invoice amount.
- The wrong-reference invoice showed expected `PO-2026-00003` and invoice reference `PO-2026-00099` in a separate finding with no price or total variance. It remained in review with no payment-ready record.
- The duplicate showed the original invoice `MATCH-001`, PO `PO-2026-00001`, and Passport `ZVX-2026-000001` after reload. The Manager was directed to reject it. A direct API approval returned HTTP 409, and SQLite confirmed no payment-ready record for either the duplicate or the pending wrong-reference invoice.

## B1 hackathon action queue verification

The Vite production build passed. Headless Chrome tested the built frontend against a fresh temporary SQLite demo database.

- **Needs your action** showed the saved waiting reason and linked to the Passport. A new Finance request moved from the Procurement queue to the eligible Manager's queue for PO approval, then to Finance for invoice upload. A Manager's own pending PO stayed out of their action queue.
- The clean invoice completed automatically and stayed out of the queues. The price mismatch appeared in the Manager queue until approval, and its Passport showed the ₹50,000.00 (5%) total variance. SQLite showed one payment-ready record for each.
- The wrong-reference Passport showed both PO references. The duplicate appeared in the eligible Manager's queue for review, showed the original invoice reference after reload, and offered rejection. The API returned HTTP 409 on attempted duplicate approval. Neither invoice created a payment-ready record.

## Frontend polish verification

The Vite production build passed. Headless Chrome checked the built frontend at 1366px and 390px against a fresh temporary SQLite demo database.

- The login, request list, and matching, price-mismatch, and duplicate Passports fit both widths without page-level horizontal scrolling. Wide tables scrolled within their containers. Keyboard focus was visible, the Finance demo shortcut filled the sign-in fields, and the action queue remained accessible.
- Passport header buttons opened the relevant quote or invoice fields and carried the PO through generation, submission, and eligible Manager approval. The quote price and Manager comment errors stayed beside their inputs and blocked invalid submissions without a POST.
- The laptop mismatch showed “₹50,000 above PO (5%)” alongside “Awaiting Manager review” at both widths. The comparison used right-aligned amounts and labeled results. The audit timeline displayed action, actor, and time. The wrong PO and duplicate references appeared as separate findings.
- SQLite contained one payment-ready record for the matching invoice and one for the Manager-approved price mismatch. The duplicate approval returned HTTP 409. The duplicate could still be rejected in the browser and created no payment-ready record.

## Recent invoices and PDF verification

Invoice uploads are stored in SQLite's `invoices` table. The row contains extracted fields and comparisons as JSON, the status, the Passport and uploader IDs, and the file SHA-256. The original upload is retained byte-for-byte in the `pdf` BLOB. The default database is `backend/zyvex.db`; `DATABASE_URL` can select a different database.

- On a fresh temporary SQLite database, Chrome showed the empty list before upload. After Finance uploaded the higher-price PDF, the row showed the extracted invoice number, supplier, PO reference, total, and **In review** after refresh. After Manager approval and refresh, the same row showed **Payment ready**.
- **Open Passport** scrolled to and focused the uploaded invoice on navigation and full refresh. **View PDF** loaded the original document in Chrome.
- Finance and Manager could retrieve the original bytes, which matched the source file and stored SHA-256. Procurement saw status and the Passport link only. PDF access returned HTTP 401 without authentication, 403 for Procurement, and 404 for a missing invoice or an invoice on a different Passport.
- The Vite production build passed. No database migration was needed.

## Blockers

None remaining. Windows Application Control blocked the native Rollup module. The lockfile uses WebAssembly builds of Rollup and esbuild for local compatibility.




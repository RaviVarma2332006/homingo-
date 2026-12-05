# ZYVEX laptop purchasing demo

## Start fresh in PowerShell

Run each block in its own terminal from the workspace root. Use Python 3.11+ and Node 20.19+ or 22.12+. Each API launch below creates a new demo database.

**API and fixtures**

```powershell
Set-Location backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:DEMO_USER_PASSWORD = 'ZyvexDemo!2026'
$env:SECRET_KEY = .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
$env:DATABASE_URL = "sqlite:///./demo-$([guid]::NewGuid().ToString('N')).db"
$year = (Get-Date).ToUniversalTime().ToString('yyyy')
.\.venv\Scripts\python.exe make_invoice_fixtures.py --matching-po "PO-$year-00002" --higher-price-po "PO-$year-00001" --supplier "Northwind Computers" --quantity 20 --unit-price-paise 5000000 --tax-paise 0 --increase-paise 250000 --output ..\fixtures\laptop-demo
.\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000
```

**Web app**

```powershell
Set-Location frontend
npm.cmd ci
npm.cmd run dev
```

Open [ZYVEX](http://127.0.0.1:5173/). Use password `ZyvexDemo!2026` for Finance (`finance@zyvex.demo`), Procurement (`procurement@zyvex.demo`), and Manager (`manager@zyvex.demo`). When switching roles, click **Sign out** on the Passport and sign in again at the same URL.

## Mismatch demo first

1. **Finance** → **New request**. Enter title `Laptop purchase - mismatch`, justification `Equip the new project team`, description `Business laptop`, and quantity `20`. Click **Submit request**.
2. **Procurement** → **Accept request**. Enter each of the following, then click **Add supplier quote** after each row.

   | Supplier | Quantity | Unit price (INR) | Tax (INR) | Delivery days | Payment terms |
   | --- | ---: | ---: | ---: | ---: | --- |
   | Northwind Computers | 20 | 50000 | 0 | 5 | Net 30 |
   | Contoso Devices | 20 | 51000 | 0 | 7 | Net 30 |

3. Choose the **Northwind Computers** radio button → **Select supplier** → **Generate purchase order** → **Submit for approval**. The PO total is ₹10,00,000.
4. **Manager** → **Approve purchase order**. The Passport moves to Finance.
5. **Finance** → **Invoice PDF** → choose [higher-price-invoice.pdf](fixtures/laptop-demo/higher-price-invoice.pdf) → **Upload and verify**. The Total row shows PO ₹10,00,000, invoice ₹10,50,000, and variance **₹50,000 (5%)**. The Passport waits on Management.
6. **Manager** → enter `Approved the 5% supplier price variance for this demo.` in **Manager comment** → **Approve with exceptions**. The Passport shows one payment-ready record for ₹10,50,000 and 12 audit events. Expand **View evidence** on the comparison and approval entries to see the values and comment.

For the matching demo, start a second request with the same quantities and quotes. Upload [matching-invoice.pdf](fixtures/laptop-demo/matching-invoice.pdf) for the second approved PO. It creates one payment-ready record for ₹10,00,000 automatically.

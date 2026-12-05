"""Local labelled-template parser for synthetic, text-based ZYVEX invoices."""
import re
from pathlib import Path

import pymupdf
from pydantic import BaseModel, Field, ValidationError

PARSER_LABEL = "Local demo parser (labelled text PDF)"
MAX_PDF_BYTES = 10 * 1024 * 1024
MAX_PDF_PAGES = 20
INVOICE_MARKER = "ZYVEX DEMO INVOICE"
LABELS = {
    "Invoice number": "invoice_number",
    "Supplier": "supplier",
    "PO reference": "po_reference",
    "Quantity": "quantity",
    "Unit price (INR)": "unit_price_minor",
    "Total (INR)": "total_minor",
}


class InvoiceFields(BaseModel):
    invoice_number: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9/_-]{0,79}$")
    supplier: str = Field(min_length=1, max_length=160)
    po_reference: str = Field(pattern=r"^PO-[0-9]{4}-[0-9]{5,18}$")
    quantity: int = Field(strict=True, ge=1, le=1_000_000)
    unit_price_minor: int = Field(strict=True, ge=0, le=1_000_000_000)
    total_minor: int = Field(strict=True, ge=0, le=1_000_001_000_000_000)


def parse_paise(value):
    if not re.fullmatch(r"[0-9]{1,14}(\.[0-9]{1,2})?", value):
        raise ValueError("Money fields require INR amounts with up to two decimal places.")
    whole, _, fraction = value.partition(".")
    return int(whole) * 100 + int(fraction.ljust(2, "0"))


def parse_invoice(filename, content_type, contents):
    if (Path(filename or "").suffix.lower() != ".pdf" or content_type != "application/pdf"
            or not contents.startswith(b"%PDF-") or len(contents) > MAX_PDF_BYTES):
        raise ValueError("Upload a PDF file no larger than 10 MiB.")
    try:
        with pymupdf.open(stream=contents, filetype="pdf") as document:
            if document.needs_pass or not 1 <= document.page_count <= MAX_PDF_PAGES:
                raise ValueError("Use an unencrypted PDF with 1 to 20 pages.")
            lines = [line.strip() for page in document for line in page.get_text().splitlines()]
    except (RuntimeError, pymupdf.FileDataError):
        raise ValueError("The PDF could not be read.") from None

    if INVOICE_MARKER not in lines:
        raise ValueError("The local demo parser requires the ZYVEX labelled text invoice template.")
    extracted = {}
    for line in lines:
        label, _, value = line.partition(":")
        if label in LABELS:
            field = LABELS[label]
            if field in extracted:
                raise ValueError(f"Duplicate invoice field: {label}.")
            extracted[field] = value.strip()
    if set(extracted) != set(LABELS.values()):
        raise ValueError("The invoice is missing one or more required labelled fields.")
    quantity = extracted["quantity"]
    if not re.fullmatch(r"[0-9]{1,7}", quantity):
        raise ValueError("Quantity must be a positive whole number.")
    try:
        return InvoiceFields.model_validate({
            **extracted, "quantity": int(quantity), "po_reference": extracted["po_reference"].upper(),
            "unit_price_minor": parse_paise(extracted["unit_price_minor"]),
            "total_minor": parse_paise(extracted["total_minor"]),
        })
    except ValidationError:
        raise ValueError("One or more extracted invoice fields are outside the supported range.") from None


def compare_invoice(invoice, order, po_reference):
    expected = {
        "supplier": order.supplier, "po_reference": po_reference, "quantity": order.quantity,
        "unit_price_minor": order.unit_price_minor,
        "total_minor": order.quantity * order.unit_price_minor + order.tax_minor,
    }
    actual = invoice.model_dump()
    comparisons = []
    for field, po_value in expected.items():
        invoice_value = actual[field]
        numeric = isinstance(po_value, int)
        if field == "supplier":
            matches = " ".join(po_value.casefold().split()) == " ".join(invoice_value.casefold().split())
        else:
            matches = po_value == invoice_value
        comparisons.append({
            "field": field, "po_value": po_value, "invoice_value": invoice_value, "matches": matches,
            "variance": invoice_value - po_value if numeric else None,
        })
    return comparisons


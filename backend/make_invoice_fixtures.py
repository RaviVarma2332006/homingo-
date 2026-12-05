"""Generate two synthetic ZYVEX invoice PDFs for approved single-line POs."""
import argparse
from pathlib import Path

import pymupdf

from invoice_parser import INVOICE_MARKER, InvoiceFields


def format_rupees(paise):
    whole, fraction = divmod(paise, 100)
    return f"{whole}.{fraction:02d}"


def write_fixture(path, reference, supplier, quantity, unit_price, tax, number):
    fields = InvoiceFields(invoice_number=number, supplier=supplier, po_reference=reference,
                           quantity=quantity, unit_price_minor=unit_price,
                           total_minor=quantity * unit_price + tax)
    with pymupdf.open() as document:
        page = document.new_page(width=900)
        page.insert_text((48, 64), INVOICE_MARKER, fontsize=18)
        page.insert_text((48, 105), "\n".join([
            f"Invoice number: {fields.invoice_number}",
            f"Supplier: {fields.supplier}",
            f"PO reference: {fields.po_reference}",
            f"Quantity: {fields.quantity}",
            f"Unit price (INR): {format_rupees(fields.unit_price_minor)}",
            f"Total (INR): {format_rupees(fields.total_minor)}",
            "",
            "Synthetic test document for the ZYVEX local demo parser.",
        ]), fontsize=12)
        document.save(path, deflate=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--matching-po", required=True)
    parser.add_argument("--higher-price-po", required=True)
    parser.add_argument("--supplier", default="Contoso")
    parser.add_argument("--quantity", type=int, default=12)
    parser.add_argument("--unit-price-paise", type=int, default=175099)
    parser.add_argument("--tax-paise", type=int, default=900)
    parser.add_argument("--increase-paise", type=int, default=2500)
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parents[1] / "fixtures")
    args = parser.parse_args()
    if args.tax_paise < 0 or args.increase_paise <= 0 or not args.supplier.isascii() or not args.supplier.isprintable():
        parser.error("Provide nonnegative tax, a positive increase, and a printable ASCII supplier name.")
    args.output.mkdir(parents=True, exist_ok=True)
    write_fixture(args.output / "matching-invoice.pdf", args.matching_po, args.supplier,
                  args.quantity, args.unit_price_paise, args.tax_paise, "DEMO-MATCH-001")
    write_fixture(args.output / "higher-price-invoice.pdf", args.higher_price_po, args.supplier,
                  args.quantity, args.unit_price_paise + args.increase_paise, args.tax_paise, "DEMO-HIGH-001")

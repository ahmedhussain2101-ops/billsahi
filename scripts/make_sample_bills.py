#!/usr/bin/env python3
"""Generates realistic LESCO-style sample bills (PDF + PNG).

    python scripts/make_sample_bills.py

Why generate bills at all?  Because they let us test the WHOLE pipeline honestly:
a real PDF goes in, the text-layer reader parses it, and the audit comes out the
other end — no hand-written field shortcuts anywhere in the demo.  The PNGs are
there so a team member can photograph a screen and test the OCR path too.

Every label used here is one the Consumer Service Manual 6.4.1 requires a real
bill to carry, so the parser is exercised against the real layout.
"""

from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "backend"))

from reportlab.lib import colors  # noqa: E402
from reportlab.lib.pagesizes import A4  # noqa: E402
from reportlab.lib.units import mm  # noqa: E402
from reportlab.pdfgen import canvas  # noqa: E402

from app.config import STATIC_DIR  # noqa: E402
from app.data.samples import SAMPLES  # noqa: E402
from app.schemas import BillData  # noqa: E402

GREEN = colors.HexColor("#0b6b3a")
DARK = colors.HexColor("#12303f")
GREY = colors.HexColor("#5b6b74")


def fmt_money(v) -> str:
    return f"{float(v):,.2f}" if v is not None else "-"


def d(v) -> str:
    return v.strftime("%d-%b-%Y").upper() if v else "-"


def draw_bill(path: pathlib.Path, bill: BillData, title: str) -> None:
    c = canvas.Canvas(str(path), pagesize=A4)
    w, h = A4
    y = h - 18 * mm

    c.setFillColor(GREEN)
    c.rect(12 * mm, y - 4 * mm, w - 24 * mm, 14 * mm, fill=1, stroke=0)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 15)
    c.drawString(16 * mm, y + 3 * mm, "LAHORE ELECTRIC SUPPLY COMPANY (LESCO)")
    c.setFont("Helvetica", 9)
    c.drawString(16 * mm, y - 1.5 * mm, "Electricity Bill  |  Govt. of the Punjab  |  NEPRA Consumer Service Manual 6.4.1")
    c.drawRightString(w - 16 * mm, y + 3 * mm, "SAMPLE BILL")
    y -= 14 * mm

    def line(label, value, yy, bold=False, size=9.5):
        c.setFillColor(DARK)
        c.setFont("Helvetica-Bold", size)
        c.drawString(16 * mm, yy, label)
        c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        c.drawString(62 * mm, yy, str(value))
        return yy - 5.6 * mm

    def right_line(label, value, yy, bold=False, size=9.5):
        c.setFont("Helvetica-Bold", size)
        c.drawString(112 * mm, yy, label)
        c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        c.drawRightString(w - 16 * mm, yy, str(value))
        return yy - 5.6 * mm

    y -= 4 * mm
    y = line("CONSUMER NAME", (bill.consumer_name or "").upper(), y, bold=True)
    y = line("ADDRESS", (bill.address or "").upper(), y)
    y = line("REFERENCE NO", bill.reference_number or "-", y, bold=True)
    y = line("METER NO", bill.meter_number or "-", y)
    y = line("TARIFF", f"{bill.tariff_code or '-'}  ({bill.tariff_label or 'Residential'})", y)
    y = line("SANCTIONED LOAD", f"{bill.sanctioned_load_kw or 0:.2f} KW  {bill.connection_phase or 'single'} phase", y)
    y = line("CATEGORY", bill.category_applied_raw or "-", y, bold=True)
    y = line("BILLING MONTH", (bill.billing_month or "-").upper(), y, bold=True)
    y = line("ISSUE DATE", d(bill.issue_date), y)
    y = line("DUE DATE", d(bill.due_date), y, bold=True)

    y -= 2 * mm
    c.setStrokeColor(GREY)
    c.line(16 * mm, y, w - 16 * mm, y)
    y -= 6 * mm

    y = line("PREVIOUS READING", f"{bill.meter_reading_previous:.0f}" if bill.meter_reading_previous else "-", y)
    y = line("PRESENT READING", f"{bill.meter_reading_current:.0f}" if bill.meter_reading_current else "-", y, bold=True)
    y = line("UNITS CONSUMED", f"{bill.units_billed:.0f}" if bill.units_billed is not None else "-", y, bold=True)
    y = line("PREVIOUS READING DATE", d(bill.reading_date_previous), y)
    y = line("READING DATE", d(bill.reading_date_current), y, bold=True)
    days = (bill.reading_date_current - bill.reading_date_previous).days if (
        bill.reading_date_current and bill.reading_date_previous) else None
    y = line("BILLING DAYS", f"{days}" if days else "-", y)
    y = line("READING TYPE", bill.billing_type_raw or "ACTUAL", y, bold=True)
    if (bill.consecutive_estimated_bills or 0) > 1:
        y = line("ESTIMATED BILLS IN A ROW", str(bill.consecutive_estimated_bills), y, bold=True)

    y -= 2 * mm
    c.line(16 * mm, y, w - 16 * mm, y)
    y -= 6 * mm

    # meter snapshot box (CSM 6.1.3)
    box_h = 26 * mm
    c.setStrokeColor(DARK)
    c.rect(16 * mm, y - box_h, 52 * mm, box_h, fill=0, stroke=1)
    c.setFont("Helvetica-Bold", 8)
    c.setFillColor(DARK)
    c.drawString(18 * mm, y - 4 * mm, "METER SNAPSHOT")
    if bill.meter_snapshot_present:
        c.setFont("Courier-Bold", 16)
        c.drawCentredString(42 * mm, y - 15 * mm, f"{bill.meter_snapshot_reading:.0f}"
                            if bill.meter_snapshot_reading else "")
        c.setFont("Helvetica", 7)
        c.drawCentredString(42 * mm, y - 21 * mm, f"METER {bill.meter_number_on_snapshot or ''}")
        c.drawCentredString(42 * mm, y - 24 * mm, d(bill.meter_snapshot_date or bill.reading_date_current))
    else:
        c.setFont("Helvetica-Oblique", 8)
        c.setFillColor(GREY)
        c.drawCentredString(42 * mm, y - 14 * mm, "(no snapshot printed)")
    c.setFillColor(DARK)

    # charges column on the right of the snapshot
    yy = y - 4 * mm
    yy = right_line("ENERGY CHARGES", fmt_money(bill.energy_charges), yy)
    if bill.energy_rate_printed:
        yy = right_line("RATE PER UNIT", f"{bill.energy_rate_printed:.2f}", yy)
    if bill.fixed_charges:
        yy = right_line("FIXED CHARGES", fmt_money(bill.fixed_charges), yy)
    yy = right_line("FUEL ADJUSTMENT", fmt_money(bill.adjustments_total), yy)
    yy = right_line("ELECTRICITY DUTY", fmt_money(bill.electricity_duty), yy)
    yy = right_line("GST", fmt_money(bill.gst), yy)
    if bill.ptv_fee:
        yy = right_line("PTV FEE", fmt_money(bill.ptv_fee), yy)
    yy = right_line("ARREARS", fmt_money(bill.arrears or 0), yy)

    y -= box_h + 8 * mm
    c.setFillColor(GREEN)
    c.rect(16 * mm, y - 6 * mm, w - 32 * mm, 11 * mm, fill=1, stroke=0)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 12)
    c.drawString(20 * mm, y - 2 * mm, "TOTAL PAYABLE WITHIN DUE DATE")
    c.drawRightString(w - 20 * mm, y - 2 * mm, f"Rs {fmt_money(bill.payable_within_due_date)}")
    c.setFillColor(DARK)
    y -= 14 * mm

    # 12-month history (CSM 6.4.1)
    if bill.units_history_12m:
        c.setFont("Helvetica-Bold", 8.5)
        c.drawString(16 * mm, y, "BILLING HISTORY — UNITS (LAST 12 MONTHS)")
        y -= 5 * mm
        c.setFont("Courier", 8)
        items = list(bill.units_history_12m.items())
        row = []
        for label, units in items:
            row.append(f"{label.upper():>10} {units:>5.0f}")
            if len(row) == 3:
                c.drawString(18 * mm, y, "   ".join(row))
                y -= 4.6 * mm
                row = []
        if row:
            c.drawString(18 * mm, y, "   ".join(row))
            y -= 4.6 * mm
    y -= 3 * mm
    c.setFont("Helvetica", 7.5)
    c.setFillColor(GREY)
    c.drawString(16 * mm, y, "In case of any complaint about this bill, contact the LESCO customer service centre, "
                             "or NEPRA.")
    c.drawString(16 * mm, y - 4 * mm, "SAMPLE generated by BillSahi for testing. Not a real bill. "
                                      "Wrapped in the labels required by NEPRA Consumer Service Manual 6.4.1.")
    c.showPage()
    c.save()


def main() -> int:
    out_dir = STATIC_DIR / "samples"
    out_dir.mkdir(parents=True, exist_ok=True)
    for sample in SAMPLES:
        path = out_dir / sample.filename
        draw_bill(path, sample.fields, sample.title)
        print(f"  wrote {path.relative_to(out_dir.parent.parent.parent.parent)}  ({path.stat().st_size:,} bytes)")
    # raster copies, so the OCR path can be tested too
    try:
        import pdfplumber
        for sample in SAMPLES:
            pdf_path = out_dir / sample.filename
            png_path = pdf_path.with_suffix(".png")
            with pdfplumber.open(pdf_path) as pdf:
                page = pdf.pages[0]
                page.to_image(resolution=170).save(str(png_path))
            print(f"  wrote {png_path.name}  (raster, for OCR testing)")
    except Exception as exc:
        print(f"  (raster copies skipped: {type(exc).__name__}: {exc})")
    print("\nSample bills ready in backend/app/static/samples/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

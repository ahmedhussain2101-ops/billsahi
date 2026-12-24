"""Sample bills for the demo, the tests and the judges.

These are synthetic bills, but each one is internally consistent: the printed
rupee figures are generated from the same dated tariff configuration the engine
uses, so the arithmetic on the face of the sample holds up if you check it with a
calculator.  Each reproduces a pattern NEPRA itself has documented.

They are labelled `source="sample"` everywhere they appear in the interface.
"""

from __future__ import annotations

from datetime import date

from ..rules import money
from ..rules.engine import _parse_history_key
from ..schemas import BillData, Category, SampleBill
from ..tariff.loader import load_tariff


def _bill(**kw) -> BillData:
    """Builds a bill and keeps its two usage histories consistent.

    The engine reads the six-month record off the twelve-month table when it has
    to, so a sample whose table contradicts its own six-month list would tell a
    different story depending on which fields were legible.  Deriving one from
    the other removes that trap."""
    bill = BillData(**kw)
    if bill.units_history_12m and not bill.units_history_last6:
        bill.units_history_last6 = last_six(bill.units_history_12m, bill.billing_month)
    elif bill.units_history_12m and bill.units_history_last6:
        bill.units_history_last6 = last_six(bill.units_history_12m, bill.billing_month)
    return bill


def last_six(history: dict[str, float], billing_month: str | None) -> list[float] | None:
    rows = []
    for label, units in history.items():
        key = _parse_history_key(label)
        if key and units is not None:
            rows.append((key[0], key[1], float(units)))
    rows.sort()
    bm = _parse_history_key(billing_month) if billing_month else None
    if bm:
        rows = [r for r in rows if (r[0], r[1]) != bm]
    return [r[2] for r in rows[-6:]] if len(rows) >= 6 else None


def same_month_last_year(history: dict[str, float], billing_month: str | None) -> float | None:
    bm = _parse_history_key(billing_month) if billing_month else None
    if not bm:
        return None
    for label, units in history.items():
        if _parse_history_key(label) == (bm[0] - 1, bm[1]):
            return float(units)
    return None


def _price_printed(bill: BillData, category: str) -> BillData:
    """Fill in the printed rupee figures so the sample bill adds up."""
    tariff = load_tariff()
    ctx = money.build_rate_context(bill, tariff)
    breakdown = money.compute_bill(float(bill.units_billed or 0), category, tariff, ctx)
    energy = sum(l.amount for l in breakdown.lines if l.label.startswith("Energy"))
    fixed = sum(l.amount for l in breakdown.lines if l.label.startswith("Fixed"))
    adj = sum(l.amount for l in breakdown.lines
               if l.label.startswith(("Fuel adjustment", "Quarterly adjustment", "FC surcharge")))
    duty = sum(l.amount for l in breakdown.lines if l.label.startswith("Electricity duty"))
    gst = sum(l.amount for l in breakdown.lines if l.label.startswith("GST"))
    ptv = sum(l.amount for l in breakdown.lines if l.label.startswith("PTV"))
    bill.energy_charges = round(energy, 2)
    bill.fixed_charges = round(fixed, 2) or None
    bill.adjustments_total = round(adj, 2)
    bill.electricity_duty = round(duty, 2)
    bill.gst = round(gst, 2)
    bill.ptv_fee = round(ptv, 2) or None
    bill.taxes_total = round(duty + gst + ptv, 2)
    bill.total_payable = round(breakdown.total, 2)
    bill.payable_within_due_date = round(breakdown.total, 2)
    rate = None
    for line in breakdown.lines:
        if line.label.startswith("Energy charges") and "x Rs" in line.label:
            rate = float(line.label.split("x Rs")[1].split()[0])
            break
    bill.energy_rate_printed = rate
    bill.fca_per_unit_printed = ctx.fca_per_unit
    bill.qta_per_unit_printed = ctx.qta_per_unit
    bill.fc_surcharge_per_unit_printed = (
        tariff["adjustments"]["fc_surcharge_per_unit_protected"] if category == "protected"
        else tariff["adjustments"]["fc_surcharge_per_unit"]
    )
    return bill


# --------------------------------------------------------------------------
def sample_late_reading_slab_jump() -> BillData:
    """The proposal's own example: a 34-day cycle that crosses the 200-unit cliff."""
    b = _bill(
        utility="LESCO",
        reference_number="04112510994700U",
        consumer_name="Muhammad Ilyas",
        address="House 14, Street 6, Ichhra, Lahore",
        meter_number="LES-3481907",
        tariff_code="A-1a(01)",
        tariff_label="Residential",
        sanctioned_load_kw=2.0,
        connection_phase="single",
        billing_month="Dec-2026",
        reading_date_previous=date(2026, 11, 12),
        reading_date_current=date(2026, 12, 16),
        issue_date=date(2026, 12, 18),
        due_date=date(2027, 1, 5),
        meter_reading_previous=18420,
        meter_reading_current=18632,
        units_billed=212,
        category_applied=Category.UNPROTECTED,
        category_applied_raw="UN-PROTECTED",
        protected_eligible=True,
        units_history_12m={"Dec-2025": 180, "Jan-2026": 165, "Feb-2026": 150, "Mar-2026": 172,
                           "Apr-2026": 185, "May-2026": 196, "Jun-2026": 187, "Jul-2026": 176,
                           "Aug-2026": 168, "Sep-2026": 155, "Oct-2026": 190, "Nov-2026": 181},
        previous_year_same_month_units=180,
        meter_snapshot_present=True,
        meter_snapshot_legible=True,
        meter_snapshot_reading=18632,
        meter_number_on_snapshot="LES-3481907",
        billing_type="actual",
        billing_type_raw="ACTUAL",
    )
    return _price_printed(b, "unprotected")


def sample_lifeline_over_50() -> BillData:
    """NEPRA's documented case: a long cycle lifting a lifeline home above 50 units."""
    b = _bill(
        utility="LESCO",
        reference_number="07112410018447R",
        consumer_name="Rukhsana Bibi",
        address="House 9, Gali 3, Kot Lakhpat, Lahore",
        meter_number="LES-7720145",
        tariff_code="A-1a(01)",
        tariff_label="Residential",
        sanctioned_load_kw=1.0,
        connection_phase="single",
        billing_month="Nov-2026",
        reading_date_previous=date(2026, 10, 8),
        reading_date_current=date(2026, 11, 15),
        issue_date=date(2026, 11, 17),
        due_date=date(2026, 12, 4),
        meter_reading_previous=9210,
        meter_reading_current=9272,
        units_billed=62,
        category_applied=Category.LIFELINE,
        category_applied_raw="LIFELINE",
        lifeline_eligible=True,
        units_history_12m={"Nov-2025": 46, "Dec-2025": 44, "Jan-2026": 40, "Feb-2026": 38,
                           "Mar-2026": 45, "Apr-2026": 52, "May-2026": 55, "Jun-2026": 50,
                           "Jul-2026": 47, "Aug-2026": 44, "Sep-2026": 41, "Oct-2026": 49},
        previous_year_same_month_units=46,
        meter_snapshot_present=True,
        meter_snapshot_legible=True,
        meter_snapshot_reading=9272,
        meter_number_on_snapshot="LES-7720145",
        billing_type="actual",
        billing_type_raw="ACTUAL",
    )
    return _price_printed(b, "lifeline")


def sample_clean_protected() -> BillData:
    """A correct bill — the tool must be able to say so, plainly."""
    b = _bill(
        utility="LESCO",
        reference_number="03112510044512U",
        consumer_name="Ayesha Karim",
        address="House 22, Block C, Johar Town, Lahore",
        meter_number="LES-5530118",
        tariff_code="A-1a(01)",
        tariff_label="Residential",
        sanctioned_load_kw=1.0,
        connection_phase="single",
        billing_month="Dec-2026",
        reading_date_previous=date(2026, 11, 14),
        reading_date_current=date(2026, 12, 12),
        issue_date=date(2026, 12, 14),
        due_date=date(2026, 12, 31),
        meter_reading_previous=12040,
        meter_reading_current=12185,
        units_billed=145,
        category_applied=Category.PROTECTED,
        category_applied_raw="PROTECTED",
        protected_eligible=True,
        units_history_12m={"Dec-2025": 140, "Jan-2026": 132, "Feb-2026": 128, "Mar-2026": 145,
                           "Apr-2026": 151, "May-2026": 160, "Jun-2026": 155, "Jul-2026": 149,
                           "Aug-2026": 138, "Sep-2026": 142, "Oct-2026": 150, "Nov-2026": 147},
        previous_year_same_month_units=140,
        meter_snapshot_present=True,
        meter_snapshot_legible=True,
        meter_snapshot_reading=12185,
        meter_number_on_snapshot="LES-5530118",
        billing_type="actual",
        billing_type_raw="ACTUAL",
        user_meter_reading=12185,
        user_meter_reading_date=date(2026, 12, 20),
    )
    return _price_printed(b, "protected")


def sample_average_billing_no_snapshot() -> BillData:
    """Endless estimated billing, no meter snapshot, and the meter shows less."""
    b = _bill(
        utility="LESCO",
        reference_number="02112510087130U",
        consumer_name="Abdul Rehman",
        address="House 3, Street 11, Baghbanpura, Lahore",
        meter_number="LES-9910432",
        tariff_code="A-1a(01)",
        tariff_label="Residential",
        sanctioned_load_kw=1.0,
        connection_phase="single",
        billing_month="Dec-2026",
        reading_date_previous=date(2026, 11, 10),
        reading_date_current=date(2026, 12, 11),
        issue_date=date(2026, 12, 13),
        due_date=date(2026, 12, 30),
        meter_reading_previous=8410,
        meter_reading_current=8588,
        units_billed=178,
        category_applied=Category.PROTECTED,
        category_applied_raw="PROTECTED",
        protected_eligible=True,
        units_history_12m={"Dec-2025": 104, "Jan-2026": 99, "Feb-2026": 95, "Mar-2026": 108,
                           "Apr-2026": 112, "May-2026": 118, "Jun-2026": 103, "Jul-2026": 97,
                           "Aug-2026": 96, "Sep-2026": 101, "Oct-2026": 98, "Nov-2026": 99},
        previous_year_same_month_units=104,
        meter_snapshot_present=False,
        meter_snapshot_legible=None,
        billing_type="estimated",
        billing_type_raw="ESTIMATED — METER DEFECTIVE",
        consecutive_estimated_bills=5,
        user_meter_reading=8498,
        user_meter_reading_date=date(2026, 12, 21),
    )
    return _price_printed(b, "protected")


def sample_status_downgrade() -> BillData:
    """A protected household billed as un-protected after one long cycle."""
    b = _bill(
        utility="LESCO",
        reference_number="05112510236774R",
        consumer_name="Naveed Anwar",
        address="House 41, Phase 2, Sabzazar, Lahore",
        meter_number="LES-2298714",
        tariff_code="A-1a(01)",
        tariff_label="Residential",
        sanctioned_load_kw=1.0,
        connection_phase="single",
        billing_month="Nov-2026",
        reading_date_previous=date(2026, 10, 5),
        reading_date_current=date(2026, 11, 14),
        issue_date=date(2026, 11, 16),
        due_date=date(2026, 12, 3),
        meter_reading_previous=15200,
        meter_reading_current=15412,
        units_billed=212,
        category_applied=Category.UNPROTECTED,
        category_applied_raw="UN-PROTECTED",
        units_history_12m={"Nov-2025": 162, "Dec-2025": 158, "Jan-2026": 149, "Feb-2026": 141,
                           "Mar-2026": 166, "Apr-2026": 178, "May-2026": 185, "Jun-2026": 172,
                           "Jul-2026": 168, "Aug-2026": 150, "Sep-2026": 168, "Oct-2026": 181},
        previous_year_same_month_units=162,
        meter_snapshot_present=True,
        meter_snapshot_legible=True,
        meter_snapshot_reading=15412,
        meter_number_on_snapshot="LES-2298714",
        billing_type="actual",
        billing_type_raw="ACTUAL",
    )
    return _price_printed(b, "unprotected")


SAMPLES: list[SampleBill] = [
    SampleBill(
        id="late-reading-slab-jump",
        title="34-day cycle, 212 units — the slab cliff",
        title_ur="۳۴ دن کا بل، ۲۱۲ یونٹس — مہنگا سلیب",
        story="A family in Ichhra used the same electricity as always, but the meter reader came four days late. "
              "Those extra days pushed the bill past 200 units.",
        expected="Billing period + slab jump + lost protected status should all be flagged.",
        fields=sample_late_reading_slab_jump(),
        filename="sample_late_reading_slab_jump.pdf",
    ),
    SampleBill(
        id="lifeline-over-50",
        title="Lifeline household pushed above 50 units",
        title_ur="لائف لائن گھرانہ ۵۰ یونٹس سے اوپر",
        story="Rukhsana Bibi uses about 45 units a month on a 1 kW lifeline connection. One 38-day cycle put her "
              "in the 51–100 band at more than twice the rate.",
        expected="Billing period + slab jump inside the lifeline bands should be flagged.",
        fields=sample_lifeline_over_50(),
        filename="sample_lifeline_over_50.pdf",
    ),
    SampleBill(
        id="clean-protected",
        title="A correct bill — nothing wrong",
        title_ur="درست بل — کوئی خرابی نہیں",
        story="A 28-day cycle, actual reading, legible snapshot, protected rates applied correctly, and the "
              "consumer's own meter agrees.",
        expected="No violation. BillSahi should say so plainly.",
        fields=sample_clean_protected(),
        filename="sample_clean_protected.pdf",
    ),
    SampleBill(
        id="average-billing-no-snapshot",
        title="Five estimated bills, no meter snapshot",
        title_ur="مسلسل پانچ تخمینی بل، میٹر کی تصویر غائب",
        story="A defective meter in Baghbanpura has been billed on average for five months, the bill carries no "
              "meter photo, and the household's own meter reads far lower than the bill.",
        expected="Average billing + missing snapshot + charging beyond the meter should be flagged.",
        fields=sample_average_billing_no_snapshot(),
        filename="sample_average_billing_no_snapshot.pdf",
    ),
    SampleBill(
        id="status-downgrade",
        title="Protected household billed as un-protected",
        title_ur="محفوظ گھرانہ غیر محفوظ نرخوں پر",
        story="A household that has never crossed 200 units in six months lost its protected category after a "
              "40-day cycle.",
        expected="Billing period + slab jump + protected status should be flagged.",
        fields=sample_status_downgrade(),
        filename="sample_status_downgrade.pdf",
    ),
]


def get_sample(sample_id: str) -> SampleBill | None:
    return next((s for s in SAMPLES if s.id == sample_id), None)

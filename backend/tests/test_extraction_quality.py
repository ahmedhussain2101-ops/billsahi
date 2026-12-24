"""Extraction quality — the difference between reading our own samples and reading a real bill.

These tests encode the failures that were actually found while building this:
OCR scrambling columns, mangling numbers, and a reconstruction that did not
reproduce the bill it was supposed to explain.
"""

from __future__ import annotations

import pathlib
import sys
from datetime import date

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from app.data.samples import SAMPLES, get_sample  # noqa: E402
from app.extract.parser import _num, parse_bill_text  # noqa: E402
from app.extract.validate import validate_extraction  # noqa: E402
from app.history import merge_history, month_key  # noqa: E402
from app.reference import decode_reference  # noqa: E402
from app.rules.engine import audit  # noqa: E402
from app.schemas import BillData, Category, CheckStatus, FieldConfidence  # noqa: E402

SAMPLE_DIR = pathlib.Path(__file__).resolve().parent.parent / "app" / "static" / "samples"


# ---------------------------------------------------------------- numbers OCR has mangled
@pytest.mark.parametrize("raw,expected", [
    ("3.,768.89", 3768.89),      # OCR inserts a stray dot after the comma
    ("1,639.45", 1639.45),
    ("Rs 10,989.20", 10989.2),
    ("3.768.89", 3768.89),
    ("18420", 18420.0),
    ("1O,4S2", 10452.0),        # letters OCR confuses with digits
])
def test_numbers_survive_ocr_damage(raw, expected):
    assert _num(raw) == pytest.approx(expected)


def test_month_names_are_never_repaired_into_digits():
    """'NOV' must never become 'N0V' — that destroyed real dates once."""
    bill, _, _ = parse_bill_text("READING DATE 12-NOV-2026\nUNITS CONSUMED 100")
    assert bill.reading_date_current == date(2026, 11, 12)


# ---------------------------------------------------------------- awkward real-world layouts
NEXT_LINE_BILL = """LAHORE ELECTRIC SUPPLY COMPANY
CONSUMER NAME
MUHAMMAD ISHAQ
ADDRESS
73-B GOR 3 SHADMAN LAHORE
REFERENCE NO
10 11251 0994700 U
CONSUMER ID
3368101
SUB DIVISION
ICHRA
TARIFF
A-1a(01)
SANCTIONED LOAD
1.00 KW single phase
CATEGORY
PROTECTED
BILLING MONTH
DEC-2026
PREVIOUS READING
18420
PRESENT READING
18632
UNITS CONSUMED
212
PREVIOUS READING DATE
12-NOV-2026
READING DATE
16-DEC-2026
READING TYPE
ACTUAL
TOTAL PAYABLE WITHIN DUE DATE
Rs 10,989.20"""


def test_a_bill_whose_values_sit_on_the_next_line_is_read_completely():
    bill, confidence, warnings = parse_bill_text(NEXT_LINE_BILL)
    bill, confidence, vwarnings, _ = validate_extraction(bill, confidence)
    assert bill.reference_number == "10112510994700U"
    assert bill.consumer_id == "3368101"
    assert bill.sub_division == "Ichra"
    assert bill.connection_class == "urban"
    assert bill.consumer_name == "Muhammad Ishaq"
    assert bill.meter_reading_previous == 18420
    assert bill.meter_reading_current == 18632
    assert bill.units_billed == 212
    assert bill.reading_date_previous == date(2026, 11, 12)
    assert bill.reading_date_current == date(2026, 12, 16)
    assert bill.total_payable == pytest.approx(10989.20)
    assert vwarnings == []


def test_a_money_label_followed_by_more_words_is_still_read():
    bill, _, _ = parse_bill_text("TOTAL PAYABLE WITHIN DUE DATE\nRs 3,077.44")
    assert bill.total_payable == pytest.approx(3077.44)


def test_the_word_electricity_in_the_header_is_not_read_as_the_duty():
    bill, _, _ = parse_bill_text("Electricity Bill | Govt. of the Punjab\nELECTRICITY DUTY\n34.35\nUNITS CONSUMED 100")
    assert bill.electricity_duty == pytest.approx(34.35)


def test_a_meter_number_is_never_read_as_the_fuel_adjustment():
    """OCR scrambles columns; the gap between a label and its amount must stay tight."""
    text = "FUEL ADJUSTMENT\nMETER LES5530118\n650.30\nUNITS CONSUMED 145"
    bill, _, _ = parse_bill_text(text)
    assert bill.adjustments_total == pytest.approx(650.30)


# ---------------------------------------------------------------- the validator earns its keep
def test_validator_flags_a_present_reading_below_the_previous_one():
    bill = BillData(meter_reading_previous=18000, meter_reading_current=17000)
    _, _, warnings, _ = validate_extraction(bill, FieldConfidence(values={}))
    assert any("lower than the previous reading" in w for w in warnings)


def test_validator_derives_units_from_two_readings_when_the_units_are_unreadable():
    bill = BillData(meter_reading_previous=18420, meter_reading_current=18632)
    fixed, conf, _, derived = validate_extraction(bill, FieldConfidence(values={}))
    assert fixed.units_billed == 212
    assert conf.values["units_billed"] == 0.7          # derived, so less certain than printed
    assert derived


def test_validator_flags_a_reference_number_of_the_wrong_length():
    bill = BillData(reference_number="0412345679307")   # 13 digits
    _, conf, warnings, _ = validate_extraction(bill, FieldConfidence(values={"reference_number": 0.95}))
    assert any("14" in w for w in warnings)
    assert conf.values["reference_number"] < 0.75


def test_validator_flags_dates_that_run_backwards():
    bill = BillData(reading_date_previous=date(2026, 12, 16), reading_date_current=date(2026, 11, 12))
    _, _, warnings, _ = validate_extraction(bill, FieldConfidence(values={}))
    assert any("wrong way round" in w for w in warnings)


def test_validator_flags_an_implausible_amount():
    bill = BillData(total_payable=99_000_000)
    _, conf, warnings, _ = validate_extraction(bill, FieldConfidence(values={"total_payable": 0.95}))
    assert any("not a believable amount" in w for w in warnings)
    assert conf.values["total_payable"] < 0.75


def test_a_genuine_reading_discrepancy_is_flagged_but_not_dismissed():
    """Units that disagree with the readings may be the very error we are looking for."""
    bill = BillData(meter_reading_previous=6000, meter_reading_current=6130, units_billed=205)
    _, conf, warnings, _ = validate_extraction(bill, FieldConfidence(values={"units_billed": 0.95}))
    assert any("may be exactly what is wrong with the bill" in w for w in warnings)
    assert conf.values["units_billed"] <= 0.6            # lowered, so the household confirms it


# ---------------------------------------------------------------- the reconstruction guard
def test_no_rupees_are_claimed_when_the_bill_cannot_be_reproduced():
    """A phantom overcharge on a correct bill is the worst bug this tool could have."""
    sample = get_sample("clean-protected")
    # a misread duty figure once produced Rs 40 of 'overcharge' on a perfectly correct bill
    damaged = sample.fields.model_copy(update={"electricity_duty": 1.0, "gst": None, "ptv_fee": None,
                                              "energy_charges": 1639.45})
    report = audit(damaged)
    assert report.overcharge.total_pkr == 0
    assert report.verdict.value != "violation_found"


def test_the_guard_says_why_in_plain_language():
    sample = get_sample("clean-protected")
    damaged = sample.fields.model_copy(update={"electricity_duty": 1.0, "gst": None, "ptv_fee": None,
                                              "energy_charges": 1639.45})
    report = audit(damaged)
    assert "does not reproduce the bill itself" in report.overcharge.basis
    assert report.overcharge.confidence == "low"


def test_a_correctly_read_bill_still_produces_a_real_claim():
    report = audit(get_sample("late-reading-slab-jump").fields)
    assert report.overcharge.total_pkr > 6000


# ---------------------------------------------------------------- reference numbers
def test_reference_number_decoding_reports_only_what_is_verified():
    d = decode_reference("10112510994700 U")
    assert d["valid_format"] is True
    assert d["connection_class"] == "urban"
    assert d["internal_breakdown"]["verified"] is False
    assert "disagree" in d["internal_breakdown"]["note"]


def test_rural_connections_are_recognised():
    assert decode_reference("07112410018447R")["connection_class"] == "rural"


def test_reference_decode_never_invents_a_subdivision_name():
    d = decode_reference("10112510994700U")
    assert "sub_division" not in d or d.get("sub_division") is None


# ---------------------------------------------------------------- multi-bill history
def test_earlier_bills_establish_consecutive_estimated_billing():
    current = BillData(billing_month="Dec-2026", units_billed=178, billing_type="estimated")
    earlier = [BillData(billing_month="Nov-2026", units_billed=103, billing_type="estimated"),
               BillData(billing_month="Oct-2026", units_billed=98, billing_type="estimated")]
    merged, summary = merge_history(current, earlier)
    assert merged.consecutive_estimated_bills == 3
    assert summary["bills_counted"] == 2


def test_earlier_bills_fill_in_the_same_month_last_year():
    current = BillData(billing_month="Dec-2026", units_billed=178)
    merged, _ = merge_history(current, [BillData(billing_month="Dec-2025", units_billed=104)])
    assert merged.previous_year_same_month_units == 104


def test_a_bill_that_is_not_earlier_is_refused_with_a_reason():
    current = BillData(billing_month="Dec-2026", units_billed=178)
    _, summary = merge_history(current, [BillData(billing_month="Jan-2027", units_billed=100)])
    assert summary["bills_counted"] == 0
    assert "not earlier" in summary["detail"][0]["reason"]


def test_unreadable_earlier_bill_is_reported_not_guessed():
    current = BillData(billing_month="Dec-2026", units_billed=178)
    _, summary = merge_history(current, [BillData()])
    assert summary["bills_counted"] == 0
    assert "could not be read" in summary["detail"][0]["reason"]


def test_month_keys_parse_the_formats_bills_actually_print():
    assert month_key("Dec-2026") == (2026, 12)
    assert month_key("DEC-26") == (2026, 12)
    assert month_key("nonsense") is None


# ---------------------------------------------------------------- the whole pipeline, both ways in
@pytest.mark.parametrize("sample", SAMPLES, ids=lambda s: s.id)
def test_pdf_and_photo_produce_the_same_verdict_and_the_same_rupees(sample):
    """The heart of 'make the extraction correct': the route in must not change the answer."""
    pdf_path = SAMPLE_DIR / sample.filename
    png_path = pdf_path.with_suffix(".png")
    if not pdf_path.exists() or not png_path.exists():
        pytest.skip("run scripts/make_sample_bills.py first")
    from app.extract.service import extract_from_upload
    from_pdf = audit(extract_from_upload(pdf_path.name, pdf_path.read_bytes(), try_claude=False).fields)
    from_png = audit(extract_from_upload(png_path.name, png_path.read_bytes(), try_claude=False).fields)
    assert from_png.verdict == from_pdf.verdict
    assert abs(from_png.overcharge.total_pkr - from_pdf.overcharge.total_pkr) < 0.01
    assert from_png.overcharge.total_pkr == pytest.approx(from_pdf.overcharge.total_pkr, abs=0.01)


@pytest.mark.parametrize("sample", SAMPLES, ids=lambda s: s.id)
def test_the_reconstruction_reproduces_every_sample_bill_as_issued(sample):
    from app.rules import money
    from app.rules.engine import _applied_category
    from app.tariff.loader import load_tariff
    tariff = load_tariff()
    bill = sample.fields
    category, _ = _applied_category(bill, tariff)
    ctx = money.build_rate_context(bill, tariff)
    rebuilt = money.compute_bill(float(bill.units_billed), category, tariff, ctx).total
    assert rebuilt == pytest.approx(bill.total_payable, abs=0.5)


def test_the_correct_bill_is_still_called_correct_when_read_from_a_photo():
    png = SAMPLE_DIR / "sample_clean_protected.png"
    if not png.exists():
        pytest.skip("run scripts/make_sample_bills.py first")
    from app.extract.service import extract_from_upload
    report = audit(extract_from_upload(png.name, png.read_bytes(), try_claude=False).fields)
    assert report.verdict.value == "no_violation_found"
    assert report.overcharge.total_pkr == 0

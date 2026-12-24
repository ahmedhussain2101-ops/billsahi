"""NEPRA-derived regression cases.

WHAT THESE ARE, AND WHAT THEY ARE NOT
-------------------------------------
These are **reconstructions** of the violation patterns NEPRA itself has placed
on record — in its Excessive Billing Inquiry Report (hearing 10.09.2023) and in
the audit of power companies reported in July 2026, both of which are cited in
the BillSahi proposal.  Every case below is modelled on a finding NEPRA stated
in its own words, quoted in `nepra_finding`.

They are NOT transcriptions of individual Complaints Resolution Committee
decisions.  The proposal commits the team to turning 10–15 *actual* published
decisions against LESCO into test cases on 23 December and reporting the
agreement rate; this harness is the machinery that number will be produced with,
and these reconstructed cases keep the engine honest until the real decisions
are loaded in.  Replace `NEPRA_CASES` with the real ones and the reported number
becomes the real number — nothing else changes.

Run:  python scripts/run_nepra_eval.py
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Optional

from ..schemas import BillData, Category


@dataclass
class NepraCase:
    case_id: str
    title: str
    nepra_finding: str          # NEPRA's own words, or the closest published wording
    source: str
    expected_violations: list[str]          # check ids BillSahi must flag
    bill: BillData
    expect_no_violation: bool = False
    notes: str = ""


def _base(**kw) -> BillData:
    defaults = dict(
        utility="LESCO",
        tariff_code="A-1a(01)",
        tariff_label="Residential",
        connection_phase="single",
        meter_snapshot_present=True,
        meter_snapshot_legible=True,
        billing_type="actual",
        billing_type_raw="ACTUAL",
    )
    defaults.update(kw)
    return BillData(**defaults)


INQUIRY = "NEPRA Excessive Billing Inquiry Report (hearing 10.09.2023)"
AUDIT_2026 = "Audit of power companies' billing reported July 2026 (Rs 45bn overbilling attributed to LESCO)"


NEPRA_CASES: list[NepraCase] = [
    NepraCase(
        case_id="NB-01",
        title="Reading taken beyond 30 days pushes a protected consumer above 200 units",
        nepra_finding="“Some cases were reported that monthly meter readings are being taken beyond billing cycle of "
                      "30 days, which resulted in undue/inflated charging of upper slab bills to the less user "
                      "consumer(s) hence, changing category from protected to un-protected.”",
        source=INQUIRY,
        expected_violations=["billing_period", "slab_jump", "protected_lifeline_status"],
        bill=_base(
            billing_month="Oct-2026", sanctioned_load_kw=1.0,
            reading_date_previous=date(2026, 9, 6), reading_date_current=date(2026, 10, 13),
            meter_reading_previous=11200, meter_reading_current=11412, units_billed=212,
            category_applied=Category.UNPROTECTED, category_applied_raw="UN-PROTECTED",
            units_history_last6=[160, 172, 155, 181, 168, 190],
            previous_year_same_month_units=165,
            meter_snapshot_reading=11412,
        ),
    ),
    NepraCase(
        case_id="NB-02",
        title="Long cycle moves a lifeline consumer above 50 units",
        nepra_finding="NEPRA reviewed a case in which a 27-day reading stretched to 30 days moved lifeline "
                      "consumers above 50 units, charged at roughly twice the rate.",
        source="NEPRA inquiry on April–June billing, reported by Dawn",
        expected_violations=["billing_period", "slab_jump"],
        bill=_base(
            billing_month="Sep-2026", sanctioned_load_kw=1.0,
            reading_date_previous=date(2026, 8, 1), reading_date_current=date(2026, 9, 8),
            meter_reading_previous=6400, meter_reading_current=6462, units_billed=62,
            category_applied=Category.LIFELINE, category_applied_raw="LIFELINE", lifeline_eligible=True,
            units_history_last6=[44, 46, 41, 48, 43, 47],
            previous_year_same_month_units=45,
            meter_snapshot_reading=6462,
        ),
    ),
    NepraCase(
        case_id="NB-03",
        title="Bill issued without any meter snapshot",
        nepra_finding="NEPRA's sampling counted bills “without meter snapshot” and “bills where snap date is not "
                      "mentioned on bills” among the discrepancies found across every DISCO.",
        source=INQUIRY,
        expected_violations=["meter_snapshot"],
        bill=_base(
            billing_month="Nov-2026", sanctioned_load_kw=1.0,
            reading_date_previous=date(2026, 10, 12), reading_date_current=date(2026, 11, 10),
            meter_reading_previous=7700, meter_reading_current=7845, units_billed=145,
            category_applied=Category.PROTECTED, category_applied_raw="PROTECTED",
            units_history_last6=[140, 138, 150, 145, 139, 147],
            previous_year_same_month_units=142,
            meter_snapshot_present=False, meter_snapshot_legible=None,
        ),
    ),
    NepraCase(
        case_id="NB-04",
        title="Snapshot reading does not match the reading billed",
        nepra_finding="“Numerous distribution companies are charging meter readings, whereby snaps readings differ "
                      "from the readings recorded on the consumers' bills.”",
        source=INQUIRY,
        expected_violations=["meter_snapshot"],
        bill=_base(
            billing_month="Nov-2026", sanctioned_load_kw=1.0,
            reading_date_previous=date(2026, 10, 15), reading_date_current=date(2026, 11, 13),
            meter_reading_previous=9100, meter_reading_current=9260, units_billed=160,
            category_applied=Category.PROTECTED, category_applied_raw="PROTECTED",
            units_history_last6=[150, 158, 162, 155, 149, 160],
            previous_year_same_month_units=152,
            meter_snapshot_reading=9198,
        ),
    ),
    NepraCase(
        case_id="NB-05",
        title="Snapshot is present but the meter number in it is not clear",
        nepra_finding="NEPRA counted “bills where meter no. is not clear” among the snapshot discrepancies.",
        source=INQUIRY,
        expected_violations=["meter_snapshot"],
        bill=_base(
            billing_month="Oct-2026", sanctioned_load_kw=1.0,
            reading_date_previous=date(2026, 9, 14), reading_date_current=date(2026, 10, 12),
            meter_reading_previous=5200, meter_reading_current=5338, units_billed=138,
            category_applied=Category.PROTECTED, category_applied_raw="PROTECTED",
            units_history_last6=[132, 140, 128, 136, 141, 135],
            previous_year_same_month_units=130,
            meter_snapshot_reading=5338, meter_number="LES-1234567", meter_number_on_snapshot="LES-9999999",
        ),
    ),
    NepraCase(
        case_id="NB-06",
        title="Defective meter billed on average for far longer than two months",
        nepra_finding="Defective meters are to be replaced within two billing cycles, with average billing for two "
                      "months at most; NEPRA found households paying estimated bills indefinitely.",
        source="NEPRA Consumer Service Manual 4.3.1, read with the Excessive Billing Inquiry Report",
        expected_violations=["average_billing"],
        bill=_base(
            billing_month="Dec-2026", sanctioned_load_kw=1.0,
            reading_date_previous=date(2026, 11, 9), reading_date_current=date(2026, 12, 9),
            meter_reading_previous=4100, meter_reading_current=4280, units_billed=180,
            category_applied=Category.PROTECTED, category_applied_raw="PROTECTED",
            units_history_last6=[110, 108, 115, 104, 112, 109],
            previous_year_same_month_units=106,
            meter_snapshot_reading=4280,
            billing_type="estimated", billing_type_raw="ESTIMATED", consecutive_estimated_bills=6,
        ),
    ),
    NepraCase(
        case_id="NB-07",
        title="Consumer charged beyond what the meter has recorded",
        nepra_finding="Clause 6.1.1 of the CSM requires the meter reading of every consumer to be taken on a "
                      "routine basis each month; NEPRA recorded charging “double units” during defective meter "
                      "periods and mismatch between readings of bill and snaps.",
        source=INQUIRY,
        expected_violations=["advance_reading"],
        bill=_base(
            billing_month="Dec-2026", sanctioned_load_kw=1.0,
            reading_date_previous=date(2026, 11, 12), reading_date_current=date(2026, 12, 12),
            meter_reading_previous=3000, meter_reading_current=3190, units_billed=190,
            category_applied=Category.PROTECTED, category_applied_raw="PROTECTED",
            units_history_last6=[120, 118, 125, 119, 122, 121],
            previous_year_same_month_units=118,
            meter_snapshot_reading=3190,
            user_meter_reading=3080, user_meter_reading_date=date(2026, 12, 20),
        ),
    ),
    NepraCase(
        case_id="NB-08",
        title="Protected consumer billed at un-protected rates with a clean 30-day cycle",
        nepra_finding="NEPRA recorded the impact of billing discrepancies as “change of status from protected to "
                      "unprotected, from lower slab to higher slab and from life line to non-life line etc.”",
        source=INQUIRY,
        expected_violations=["protected_lifeline_status"],
        bill=_base(
            billing_month="Nov-2026", sanctioned_load_kw=1.0,
            reading_date_previous=date(2026, 10, 14), reading_date_current=date(2026, 11, 12),
            meter_reading_previous=8800, meter_reading_current=8995, units_billed=195,
            category_applied=Category.UNPROTECTED, category_applied_raw="UN-PROTECTED",
            units_history_last6=[150, 145, 160, 155, 149, 152],
            previous_year_same_month_units=148,
            meter_snapshot_reading=8995,
        ),
    ),
    NepraCase(
        case_id="NB-09",
        title="Billing cycle of 40 days",
        nepra_finding="NEPRA found billing cycles of 30 to 40 days and more, against a tariff definition of a "
                      "billing month of 30 days or less.",
        source=INQUIRY + "; " + AUDIT_2026,
        expected_violations=["billing_period"],
        bill=_base(
            billing_month="May-2026", sanctioned_load_kw=1.0,
            reading_date_previous=date(2026, 3, 30), reading_date_current=date(2026, 5, 9),
            meter_reading_previous=15000, meter_reading_current=15300, units_billed=300,
            category_applied=Category.UNPROTECTED, category_applied_raw="UN-PROTECTED",
            units_history_last6=[180, 175, 190, 182, 178, 185],
            previous_year_same_month_units=176,
            meter_snapshot_reading=15300,
        ),
    ),
    NepraCase(
        case_id="NB-10",
        title="Units billed do not equal the difference between the two readings",
        nepra_finding="CSM 6.4.1 requires the bill to print the previous reading, the present reading and the total "
                      "units consumed; NEPRA recorded mismatch between readings of bill and snaps and double units "
                      "charging.",
        source="NEPRA Consumer Service Manual 6.4.1; " + INQUIRY,
        expected_violations=["bill_arithmetic"],
        bill=_base(
            billing_month="Oct-2026", sanctioned_load_kw=1.0,
            reading_date_previous=date(2026, 9, 12), reading_date_current=date(2026, 10, 11),
            meter_reading_previous=6000, meter_reading_current=6130, units_billed=205,
            category_applied=Category.UNPROTECTED, category_applied_raw="UN-PROTECTED",
            units_history_last6=[128, 132, 120, 135, 126, 130],
            previous_year_same_month_units=124,
            meter_snapshot_reading=6130,
        ),
    ),
    NepraCase(
        case_id="NB-11",
        title="A lawful bill — 28 days, correct category, legible snapshot",
        nepra_finding="Control case. A tool that cannot say 'this bill is correct' has no standing when it says "
                      "'this bill is wrong'.",
        source="BillSahi control",
        expected_violations=[],
        expect_no_violation=True,
        bill=_base(
            billing_month="Dec-2026", sanctioned_load_kw=1.0,
            reading_date_previous=date(2026, 11, 14), reading_date_current=date(2026, 12, 12),
            meter_reading_previous=12040, meter_reading_current=12185, units_billed=145,
            category_applied=Category.PROTECTED, category_applied_raw="PROTECTED",
            units_history_last6=[138, 142, 150, 131, 147, 139],
            previous_year_same_month_units=140,
            meter_snapshot_reading=12185, meter_number="LES-5530118", meter_number_on_snapshot="LES-5530118",
            user_meter_reading=12185, user_meter_reading_date=date(2026, 12, 20),
        ),
    ),
    NepraCase(
        case_id="NB-12",
        title="A lifeline household billed correctly within 30 days",
        nepra_finding="Control case for the lifeline category.",
        source="BillSahi control",
        expected_violations=[],
        expect_no_violation=True,
        bill=_base(
            billing_month="Nov-2026", sanctioned_load_kw=1.0,
            reading_date_previous=date(2026, 10, 12), reading_date_current=date(2026, 11, 10),
            meter_reading_previous=9210, meter_reading_current=9255, units_billed=45,
            category_applied=Category.LIFELINE, category_applied_raw="LIFELINE", lifeline_eligible=True,
            units_history_last6=[44, 47, 41, 49, 45, 43],
            previous_year_same_month_units=46,
            meter_snapshot_reading=9255, meter_number="LES-7720145", meter_number_on_snapshot="LES-7720145",
            user_meter_reading=9255, user_meter_reading_date=date(2026, 11, 18),
        ),
    ),
]


def cases() -> list[NepraCase]:
    return NEPRA_CASES

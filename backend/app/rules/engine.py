"""BillSahi — the audit engine.

    AI READS THE BILL.  RULES MAKE THE DECISION.

This module takes extracted fields and returns a complete, evidence-backed audit.
It is deterministic: the same input always produces the same verdict and the same
rupees.  No network call, no model, no randomness except the report id.

How the money is worked out
---------------------------
Corrections are applied in a fixed, documented order.  Each correction is applied
on top of the previous one, and the rupee difference it produces is attributed
to the check that justified it.  Because the corrections are sequential, the
individual amounts add up exactly to the total — nothing is counted twice and
nothing is lost:

    1. billing period  -> units prorated to 30 days, charged in the slab billed
    2. slab jump       -> the same units moved back to the correct slab
    3. category status -> the correct protected / lifeline / unprotected rates
    4. reading evidence-> units corrected to what the meter actually shows
    5. average billing -> units corrected to the CSM 4.3.1 average

The claim is the printed current-month charges minus the corrected bill, with
arrears, instalments and late-payment surcharges removed from both sides.
"""

from __future__ import annotations

import re
import uuid
from datetime import date
from typing import Optional

from ..privacy import masking
from ..schemas import (
    AuditReport,
    BillBreakdown,
    BillData,
    BillSummary,
    CheckStatus,
    Confidence,
    FieldConfidence,
    MoneyLine,
    Overcharge,
    PrivacyNote,
    TariffInfo,
    Verdict,
)
from ..tariff.loader import TariffConfig, load_tariff
from . import money
from .checks import ALL_CHECKS, CheckInput

ENGINE_VERSION = "1.0.0"
CONFIDENCE_THRESHOLD = 0.75

FIELD_LABELS = {
    "reference_number": "reference number",
    "consumer_name": "consumer name",
    "billing_month": "billing month",
    "reading_date_previous": "previous reading date",
    "reading_date_current": "present reading date",
    "meter_reading_previous": "previous meter reading",
    "meter_reading_current": "present meter reading",
    "units_billed": "units billed",
    "category_applied": "consumer category",
    "meter_snapshot_present": "meter snapshot",
    "meter_snapshot_reading": "reading shown in the meter snapshot",
    "total_payable": "total payable",
    "sanctioned_load_kw": "sanctioned load",
    "units_history_last6": "six-month usage history",
}


# --------------------------------------------------------------------------
def _billing_days(bill: BillData) -> tuple[Optional[int], str]:
    if bill.reading_date_current and bill.reading_date_previous:
        days = (bill.reading_date_current - bill.reading_date_previous).days
        if days > 0:
            return days, "difference between the two reading dates printed on the bill"
    if bill.billing_days_printed:
        return int(bill.billing_days_printed), "billing days as printed on the bill"
    return None, ""


def _applied_category(bill: BillData, tariff: TariffConfig) -> tuple[str, str]:
    if bill.category_applied and bill.category_applied.value in tariff.categories:
        return bill.category_applied.value, "category stated on the bill"
    # infer from the printed per-unit rate, if any
    if bill.energy_rate_printed:
        rate = float(bill.energy_rate_printed)
        best, best_gap = None, None
        for name in ("lifeline", "protected", "unprotected"):
            for slab in tariff.category(name)["slabs"]:
                gap = abs(float(slab["rate"]) - rate)
                if best_gap is None or gap < best_gap:
                    best, best_gap = name, gap
        if best and best_gap is not None and best_gap <= 0.51:
            return best, f"inferred from the printed rate of Rs {rate:g}/unit"
    if bill.category_applied_raw:
        raw = bill.category_applied_raw.lower()
        if "life" in raw:
            return "lifeline", "read from the category printed on the bill"
        if "unprotect" in raw or "un-protect" in raw or "non protect" in raw:
            return "unprotected", "read from the category printed on the bill"
        if "protect" in raw:
            return "protected", "read from the category printed on the bill"
    return "unknown", "the category printed on the bill could not be identified"


def _plausible_units(reading: Optional[float], previous: Optional[float], billed: Optional[float]) -> Optional[float]:
    if reading is None or previous is None:
        return None
    units = float(reading) - float(previous)
    if units < 0:
        return None
    if billed is not None and units > float(billed) + 1:
        return None
    return units


def _csm_average_units(bill: BillData) -> tuple[Optional[float], str]:
    """CSM 4.3.1: higher of the same month last year and the average of the last
    eleven months."""
    candidates: list[tuple[float, str]] = []
    if bill.previous_year_same_month_units:
        candidates.append((float(bill.previous_year_same_month_units), "same month last year"))
    hist = bill.units_history_12m or {}
    if hist:
        values = [float(v) for v in hist.values() if v is not None]
        if values:
            avg = sum(values) / len(values)
            candidates.append((avg, f"average of the last {len(values)} months printed on the bill"))
    if not candidates:
        return None, ""
    best = max(candidates, key=lambda c: c[0])
    return round(best[0], 2), f"CSM 4.3.1 basis — the higher of the available figures: {best[1]}"


def _fmt(v: float) -> str:
    return f"Rs {v:,.0f}"


def _parse_history_key(label: str) -> Optional[tuple[int, int]]:
    """'Dec-2025' / 'DEC 25' / 'Dec 2025' -> (2025, 12)."""
    text = str(label).strip().replace("_", "-").upper()
    months = {"JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
              "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12}
    m = re.search(r"([A-Z]{3})[A-Z]*[\s\-]*(\d{2,4})", text)
    if m and m.group(1) in months:
        year = int(m.group(2))
        year = year + 2000 if year < 100 else year
        return year, months[m.group(1)]
    m = re.search(r"(\d{4})[\s\-](\d{1,2})", text)
    if m:
        return int(m.group(1)), int(m.group(2))
    return None


def _history_from_table(bill: BillData) -> tuple[Optional[list[float]], Optional[float]]:
    """Derive the six-month history from the 12-month table the bill prints.

    Real LESCO bills print twelve months of units (CSM 6.4.1) but do not label
    "your last six months".  Rather than give up and skip the protected-status
    check, read it off the table — a household's own bill contains the evidence
    needed to clear them.
    """
    history = bill.units_history_12m or {}
    if not history:
        return None, None
    parsed: list[tuple[int, int, float]] = []
    for label, units in history.items():
        key = _parse_history_key(label)
        if key and units is not None:
            parsed.append((key[0], key[1], float(units)))
    if len(parsed) < 3:
        return None, None
    parsed.sort()
    # drop the billing month itself if it appears in the table
    bm = _parse_history_key(bill.billing_month) if bill.billing_month else None
    if bm:
        parsed = [row for row in parsed if (row[0], row[1]) != bm]
    if not parsed:
        return None, None
    last6 = [row[2] for row in parsed[-6:]]
    same_month_last_year = None
    if bm:
        target = (bm[0] - 1, bm[1])
        for year, month, units in parsed:
            if (year, month) == target:
                same_month_last_year = units
    return (last6 if len(last6) >= 6 else None), same_month_last_year


# --------------------------------------------------------------------------
def audit(
    bill: BillData,
    confidence: Optional[FieldConfidence] = None,
    confirmed: Optional[list[str]] = None,
    tariff: Optional[TariffConfig] = None,
) -> AuditReport:
    tariff = tariff or load_tariff()
    conf = (confidence.values if confidence else {}) or {}
    confirmed = set(confirmed or [])

    # a bill that prints twelve months of history also carries the last six
    if bill.units_history_last6 is None or bill.previous_year_same_month_units is None:
        derived_last6, derived_same_month = _history_from_table(bill)
        updates = {}
        if bill.units_history_last6 is None and derived_last6:
            updates["units_history_last6"] = derived_last6
        if bill.previous_year_same_month_units is None and derived_same_month is not None:
            updates["previous_year_same_month_units"] = derived_same_month
        if updates:
            bill = bill.model_copy(update=updates)

    def c(field: str) -> float:
        if field in confirmed:
            return 1.0
        return float(conf.get(field, 1.0))

    # --- data gaps and low-confidence fields -------------------------------
    needs_confirmation: list[str] = []
    for field, value in bill.model_dump(exclude_none=True).items():
        if field in confirmed or field not in FIELD_LABELS:
            continue
        if c(field) < CONFIDENCE_THRESHOLD:
            needs_confirmation.append(field)

    data_gaps: list[str] = []
    if bill.units_billed is None:
        data_gaps.append("units billed")
    if bill.reading_date_previous is None or bill.reading_date_current is None:
        data_gaps.append("reading dates")
    if bill.category_applied.value == "unknown" and not bill.category_applied_raw:
        data_gaps.append("consumer category")
    if bill.total_payable is None and bill.payable_within_due_date is None:
        data_gaps.append("total payable")

    # --- basics -------------------------------------------------------------
    ctx = money.build_rate_context(bill, tariff)
    applied_category, applied_reason = _applied_category(bill, tariff)
    billing_days, days_source = _billing_days(bill)
    units_billed = float(bill.units_billed) if bill.units_billed is not None else None
    prorated_units = (
        round(units_billed * tariff.legal_max_billing_days / billing_days, 2)
        if (units_billed is not None and billing_days and billing_days > tariff.legal_max_billing_days)
        else units_billed
    )

    # which category the household may lawfully be billed in THIS month
    history_entitled, history_reason, entitlement_evidence = money.entitled_category(bill, tariff)
    lawful_units = prorated_units if prorated_units is not None else units_billed
    entitled, cap_reason, cap_evidence = money.effective_entitlement(history_entitled, lawful_units, tariff)
    entitlement_reason = history_reason
    if cap_reason:
        entitlement_reason = f"{history_reason}; {cap_reason}" if history_reason else cap_reason
        entitlement_evidence = entitlement_evidence + cap_evidence

    can_price = applied_category in tariff.categories and units_billed is not None

    # --- the correction pipeline, in a fixed order --------------------------
    attributed: dict[str, tuple[float, str]] = {}
    steps: list[MoneyLine] = []
    corrected_breakdown: Optional[BillBreakdown] = None
    corrected_units: Optional[float] = units_billed
    corrected_units_source: Optional[str] = None
    printed_total = money.printed_current_charges(bill)

    if can_price:
        cur_units = float(units_billed)
        cur_cat = applied_category
        cur_slab = money.slab_of(cur_units, tariff, cur_cat)

        def price(units: float, category: str, label: str, force_slab: Optional[int] = None) -> BillBreakdown:
            return money.compute_bill(units, category, tariff, ctx, label=label, force_slab_index=force_slab)

        baseline = price(cur_units, cur_cat, "Bill as charged")
        running = baseline.total

        # 1 — billing period: charge 30 days, but still in the slab that was billed
        if billing_days and billing_days > tariff.legal_max_billing_days and prorated_units is not None:
            after = price(prorated_units, cur_cat, "Prorated to 30 days, same slab", force_slab=cur_slab)
            delta = round(max(0.0, running - after.total), 2)
            attributed["billing_period"] = (
                delta,
                f"{cur_units:g} units over {billing_days} days prorated to {prorated_units:.0f} units, "
                f"still charged in the slab that was billed — the charge for the {billing_days - tariff.legal_max_billing_days} "
                f"extra days",
            )
            if delta > 0:
                steps.append(MoneyLine(label=f"Extra days in the billing cycle ({billing_days} days against 30)",
                                       amount=delta, note="billing period rule"))
            running = min(running, after.total)
            cur_units = prorated_units

            # 2 — slab jump: same units, correct slab
            after2 = price(cur_units, cur_cat, "Prorated to 30 days, correct slab")
            delta2 = round(max(0.0, running - after2.total), 2)
            boundary = money.slab_boundary_crossed(cur_units, float(units_billed), tariff, cur_cat)
            if delta2 > 0:
                attributed["slab_jump"] = (
                    delta2,
                    f"{cur_units:.0f} units moved back below the {boundary:g}-unit slab ceiling that the extra days "
                    f"pushed it over" if boundary else "units moved back to the correct slab",
                )
                steps.append(MoneyLine(label="Pushed into a more expensive slab by the extra days",
                                       amount=delta2, note="slab application rule"))
            running = min(running, after2.total)
            corrected_breakdown = after2

        # 3 — protected / lifeline status
        order = {"lifeline": 0, "protected": 1, "unprotected": 2}
        if (entitled in tariff.categories and cur_cat in tariff.categories
                and order[entitled] < order[cur_cat]):
            after3 = price(cur_units, entitled, f"Corrected to {money.category_name(entitled, tariff)} rates")
            delta3 = round(max(0.0, running - after3.total), 2)
            attributed["protected_lifeline_status"] = (
                delta3,
                f"{cur_units:g} units rebilled at {money.category_name(entitled, tariff)} rates instead of "
                f"{money.category_name(cur_cat, tariff)}",
            )
            if delta3 > 0:
                steps.append(MoneyLine(
                    label=f"Wrong consumer category — {money.category_name(cur_cat, tariff)} charged instead of "
                          f"{money.category_name(entitled, tariff)}",
                    amount=delta3, note="protected / lifeline classification rule"))
            running = min(running, after3.total)
            cur_cat = entitled
            corrected_breakdown = after3

        # 4 — evidence of a lower true reading: the company's own snapshot, then the consumer's photo
        candidates: list[tuple[float, str, str]] = []
        snap_units = _plausible_units(bill.meter_snapshot_reading, bill.meter_reading_previous, units_billed)
        if snap_units is not None and bill.meter_snapshot_reading is not None and (
                bill.meter_reading_current is None
                or float(bill.meter_snapshot_reading) < float(bill.meter_reading_current) - 1.0):
            candidates.append((snap_units, "meter_snapshot", "the meter snapshot printed on the bill"))
        user_units = _plausible_units(bill.user_meter_reading, bill.meter_reading_previous, units_billed)
        if user_units is not None and bill.user_meter_reading is not None and (
                bill.meter_reading_current is None
                or float(bill.user_meter_reading) < float(bill.meter_reading_current) - 1.0):
            candidates.append((user_units, "advance_reading", "your own dated photograph of the meter"))
        if candidates:
            best = min(candidates, key=lambda x: x[0])
            if best[0] < cur_units - 0.5:
                after4 = price(best[0], cur_cat, f"Corrected to the reading the meter actually shows")
                delta4 = round(max(0.0, running - after4.total), 2)
                attributed[best[1]] = (
                    delta4,
                    f"units corrected from {cur_units:g} to {best[0]:g} on the evidence of {best[2]}",
                )
                other = [c2 for c2 in candidates if c2[1] != best[1]]
                note = "meter reading evidence"
                if other:
                    note += f"; supported by {other[0][2]}"
                if delta4 > 0:
                    steps.append(MoneyLine(label=f"Units the meter never recorded — corrected to {best[0]:g}",
                                           amount=delta4, note=note))
                running = min(running, after4.total)
                cur_units = best[0]
                corrected_units = best[0]
                corrected_units_source = best[2]
                corrected_breakdown = after4

        # 5 — endless average billing (CSM 4.3.1)
        estimated = bill.billing_type in ("estimated", "defective_average")
        if estimated and (bill.consecutive_estimated_bills is None or bill.consecutive_estimated_bills > 2):
            avg_units, avg_basis = _csm_average_units(bill)
            if avg_units is not None and avg_units < cur_units - 0.5:
                after5 = price(avg_units, cur_cat, "Corrected on the CSM 4.3.1 average")
                delta5 = round(max(0.0, running - after5.total), 2)
                attributed["average_billing"] = (
                    delta5,
                    f"estimated {cur_units:g} units replaced by {avg_units:g} units — {avg_basis}",
                )
                if delta5 > 0:
                    steps.append(MoneyLine(label=f"Estimated billing replaced by the CSM 4.3.1 average of {avg_units:g} units",
                                           amount=delta5, note="average billing rule"))
                running = min(running, after5.total)
                cur_units = avg_units
                corrected_units = avg_units
                corrected_units_source = avg_basis
                corrected_breakdown = after5
            elif avg_units is not None:
                attributed["average_billing"] = (
                    0.0,
                    f"no separate amount is claimed under this head: the units charged were already reduced to "
                    f"{cur_units:g} on stronger evidence, which is below the CSM 4.3.1 average of {avg_units:g} units",
                )
            else:
                attributed["average_billing"] = (
                    0.0,
                    "the estimated amount cannot be recomputed from this copy — the adjustment must be claimed "
                    "from LESCO once the meter is read or replaced",
                )

        # bill arithmetic: units charged that the two readings do not support
        if None not in (bill.meter_reading_previous, bill.meter_reading_current, units_billed):
            expected = float(bill.meter_reading_current) - float(bill.meter_reading_previous)
            if abs(expected - float(units_billed)) > 1.0 and float(units_billed) > expected:
                excess = float(units_billed) - expected
                attributed["bill_arithmetic"] = (
                    0.0,
                    f"{excess:g} units on the bill are not supported by the two readings printed on it "
                    f"(already reflected in the corrections above where the same units were counted)",
                )
    else:
        running = printed_total or 0.0

    if corrected_units is None:
        corrected_units = units_billed
    if corrected_breakdown is None and can_price and corrected_units is not None:
        corrected_breakdown = money.compute_bill(
            float(corrected_units), applied_category, tariff, ctx, label="Bill as it should have been"
        )

    # --- does the reconstruction actually reproduce this bill? ---------------
    # If BillSahi cannot rebuild the bill *as issued* to within a few rupees, then its
    # idea of the correct bill is not to be trusted either, and any rupee "overcharge"
    # derived from it would be an artefact of our assumptions, not a wrong bill. So in
    # that case no money is claimed at all — the rule findings still stand.
    reconstruction_ok = True
    reconstruction_note = ""
    baseline_total = None
    tolerance = 0.0
    if can_price and units_billed is not None and printed_total:
        baseline_total = money.compute_bill(float(units_billed), applied_category, tariff, ctx).total
        tolerance = max(50.0, 0.02 * float(printed_total))
        if abs(baseline_total - float(printed_total)) > tolerance:
            reconstruction_ok = False
            reconstruction_note = (
                f"BillSahi rebuilt this bill as issued at {money._fmt_money(baseline_total)}, but the bill prints "
                f"{money._fmt_money(printed_total)}. Because the reconstruction does not reproduce the bill itself, "
                f"no rupee amount is claimed — the rule findings above stand on their own evidence, and the amount "
                f"should be worked out with LESCO directly."
            )

    # --- assemble the overcharge -------------------------------------------
    attributed_total = round(sum(v[0] for v in attributed.values()), 2)
    if not reconstruction_ok:
        attributed = {k: (0.0, v[1]) for k, v in attributed.items()}
        steps = []
        attributed_total = 0.0
    if can_price and corrected_breakdown is not None:
        corrected_total = corrected_breakdown.total
    else:
        corrected_total = None

    if not reconstruction_ok:
        total_over = 0.0
        basis_bits = [reconstruction_note]
    elif printed_total is not None and corrected_total is not None:
        total_over = round(max(0.0, printed_total - corrected_total), 2)
        residual = round(total_over - attributed_total, 2)
        if abs(residual) >= 1.0:
            if residual > 0:
                steps.append(MoneyLine(
                    label="Difference between the printed bill and the reconstructed charges",
                    amount=residual,
                    note="rounding, or a charge printed on the bill that this reconstruction does not model — "
                         "itemise it with LESCO before claiming",
                ))
            else:
                steps.append(MoneyLine(
                    label="Printed charges are lower than this reconstruction of the same bill",
                    amount=residual,
                    note="the claim is limited to what was actually charged — the corrections above are reduced "
                         "by this amount",
                ))
                total_over = round(max(0.0, printed_total - corrected_total), 2)
        basis_bits = [
            f"Printed charges for this month: {_fmt(printed_total)} ({money.printed_current_charges_note(bill)}).",
            f"Same month rebuilt under the rules: {_fmt(corrected_total)}.",
        ]
    elif corrected_total is not None:
        baseline_total = money.compute_bill(float(units_billed), applied_category, tariff, ctx).total
        total_over = round(max(0.0, attributed_total), 2)
        basis_bits = [
            f"The total payable could not be read from the bill, so charges were rebuilt from the tariff: "
            f"{_fmt(baseline_total)} as charged against {_fmt(corrected_total)} corrected.",
        ]
    else:
        total_over = 0.0
        basis_bits = ["There is not enough legible information on this bill to compute a rupee amount."]

    # A claim smaller than our own reconstruction tolerance is indistinguishable from
    # reconstruction error (for example, one misread tax line). Suppress it rather
    # than manufacture a small accusation from extraction noise.
    if reconstruction_ok and total_over > 0 and tolerance and total_over <= tolerance:
        reconstruction_ok = False
        reconstruction_note = (
            f"BillSahi rebuilt this bill as issued at {money._fmt_money(baseline_total or 0)}, against "
            f"{money._fmt_money(printed_total or 0)} printed, so its working is presently accurate only to "
            f"about {money._fmt_money(tolerance)}. Because BillSahi does not reproduce the bill itself closely "
            f"enough to distinguish that margin, no rupee amount is claimed. The rule findings stand on their "
            f"own evidence, and any amount should be itemised with LESCO before filing."
        )
        total_over = 0.0
        attributed = {k: (0.0, v[1]) for k, v in attributed.items()}
        steps = []
        attributed_total = 0.0

    if not reconstruction_ok:
        basis = reconstruction_note
    elif total_over > 0:
        basis = (
            " ".join(basis_bits)
            + " Each line below is one correction applied on top of the previous one, so the lines add up to the "
              "total without being counted twice."
        )
    else:
        basis = " ".join(basis_bits)

    money_confidence: Confidence = "high" if (bill.total_payable is not None and c("total_payable") >= 0.85
                                              and "bill" in ctx.sources_used) else (
        "medium" if can_price else "low"
    )
    if not reconstruction_ok:
        money_confidence = "low"
    if reconstruction_note and not reconstruction_ok and reconstruction_note not in basis:
        basis = reconstruction_note
    overcharge = Overcharge(
        total_pkr=round(total_over, 2),
        is_estimate=True,
        confidence=money_confidence if total_over > 0 else "low",
        basis=basis,
        steps=steps,
        printed_total=round(printed_total, 2) if printed_total is not None else None,
        corrected_total=round(corrected_total, 2) if corrected_total is not None else None,
        corrected_breakdown=corrected_breakdown,
    )

    # --- run the checks -----------------------------------------------------
    inp = CheckInput(
        bill=bill,
        tariff=tariff,
        confidence=conf,
        attributed=attributed,
        billing_days=billing_days,
        prorated_units=prorated_units,
        applied_category=applied_category,
        entitled_category=entitled,
        entitlement_reason=entitlement_reason,
        entitlement_evidence=entitlement_evidence,
        corrected_units=corrected_units,
        corrected_units_source=corrected_units_source,
    )
    results = [fn(inp) for fn in ALL_CHECKS]

    violations = [r for r in results if r.status == CheckStatus.FAIL]
    warnings = [r for r in results if r.status == CheckStatus.WARNING]
    passed = [r for r in results if r.status == CheckStatus.PASS]
    needs_data = [r for r in results if r.status == CheckStatus.NEEDS_DATA]

    if violations:
        verdict = Verdict.VIOLATION_FOUND
    elif needs_data and not passed:
        verdict = Verdict.NEEDS_MORE_DATA
    elif needs_data and len(needs_data) >= max(1, len(results) // 2):
        verdict = Verdict.NEEDS_MORE_DATA
    else:
        verdict = Verdict.NO_VIOLATION_FOUND

    headline, headline_ur = _headline(verdict, len(violations), total_over, needs_data, bill)

    masked_fields: list[str] = []
    summary = BillSummary(
        utility=bill.utility,
        reference_masked=masking.mask_reference(bill.reference_number) if bill.reference_number else None,
        billing_month=bill.billing_month,
        units_billed=units_billed,
        category_applied=money.category_name(applied_category, tariff),
        billing_days=billing_days,
        current_charges=round(printed_total, 2) if printed_total is not None else None,
    )
    if bill.reference_number:
        masked_fields.append("reference number")
    if bill.consumer_name:
        masked_fields.append("name")
    if bill.address:
        masked_fields.append("address")

    tariff_info = TariffInfo(
        id=tariff.id,
        label=tariff.label,
        notification=tariff.notification_summary,
        effective_from=tariff["effective_from"],
        verified_on=tariff["verified_on"],
        legal_max_billing_days=tariff.legal_max_billing_days,
    )

    return AuditReport(
        report_id=f"bs_{uuid.uuid4().hex[:12]}",
        engine_version=ENGINE_VERSION,
        tariff=tariff_info,
        bill=summary,
        verdict=verdict,
        provisional=bool(needs_confirmation),
        headline=headline,
        headline_ur=headline_ur,
        checks=results,
        violations=len(violations),
        warnings=len(warnings),
        passed=len(passed),
        needs_data=len(needs_data),
        overcharge=overcharge,
        needs_confirmation=[FIELD_LABELS.get(f, f) for f in needs_confirmation],
        data_gaps=data_gaps,
        privacy=PrivacyNote(processed_in_memory=True, stored=False, masked=masked_fields),
        sources=tariff.sources,
    )


def _headline(verdict: Verdict, n: int, amount: float, needs_data, bill: BillData) -> tuple[str, str]:
    if verdict == Verdict.VIOLATION_FOUND:
        rupee = f" about Rs {amount:,.0f}." if amount > 0 else "."
        return (
            f"{n} rule{'s' if n != 1 else ''} appear{'s' if n == 1 else ''} to have been broken on this bill."
            + (f" Estimated overcharge: Rs {amount:,.0f}." if amount > 0 else ""),
            f"اس بل پر {_ur(n)} قانونی اصول کی خلاف ورزی نظر آتی ہے۔"
            + (f" اندازاً زیادہ وصولی: {_ur(round(amount))} روپے۔" if amount > 0 else ""),
        )
    if verdict == Verdict.NEEDS_MORE_DATA:
        return (
            "Not enough of this bill could be read to reach a verdict. Confirm the fields below and run it again.",
            "اس بل کا کافی حصہ پڑھا نہیں جا سکا، اس لیے نتیجہ نہیں نکالا جا سکا۔ نیچے دیے گئے خانوں کی تصدیق کریں اور دوبارہ چلائیں۔",
        )
    return (
        "No violation of the rules BillSahi checks was found on this bill.",
        "بل ساہی جن اصولوں کی جانچ کرتا ہے، ان کی کوئی خلاف ورزی اس بل پر نہیں پائی گئی۔",
    )


def _ur(n) -> str:
    return str(n).translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹"))

"""BillSahi — money engine.

Every rupee figure BillSahi shows is produced here, line by line, so that a
household can check it against the bill printed on the paper in their hand.

Two principles:

1.  **Prefer the bill over the config.**  If the consumer's bill prints a rate,
    a fuel adjustment, a duty or a GST amount, we derive from the bill itself.
    The dated tariff config is the fallback, and every fallback is recorded in
    `BillBreakdown.notes` and surfaced in the UI.

2.  **Only current-month charges are compared.**  Arrears, instalments and
    late-payment surcharges are stripped out of both sides, so an old unpaid
    balance can never be mistaken for an overcharge this month.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

from ..schemas import BillBreakdown, BillData, Category, MoneyLine
from ..tariff.loader import TariffConfig

CATEGORIES = ("lifeline", "protected", "unprotected")


# --------------------------------------------------------------------------
# slab maths
# --------------------------------------------------------------------------
def find_slab_index(units: float, slabs: list[dict[str, Any]]) -> int:
    for i, slab in enumerate(slabs):
        upto = slab.get("upto")
        if upto is None or units <= float(upto) + 1e-9:
            return i
    return len(slabs) - 1


def energy_charge(
    units: float,
    category_cfg: dict[str, Any],
    force_slab_index: Optional[int] = None,
) -> tuple[float, list[MoneyLine]]:
    """Energy cost for `units` in one category, plus the working, line by line.

    `force_slab_index` overrides *which band the units are deemed to fall in*
    while leaving the category's own slab rules intact.  It exists for one
    reason: to separate "you were charged for days that should not have been in
    this bill" from "those extra days pushed you into a more expensive slab", so
    the two are never conflated and never double-counted.
    """
    units = max(0.0, float(units))
    slabs = category_cfg["slabs"]
    mode = category_cfg.get("slab_mode", "flat_by_band")
    lines: list[MoneyLine] = []
    if units <= 0:
        return 0.0, [MoneyLine(label="Energy charges", amount=0.0, note="no units")]

    i = find_slab_index(units, slabs) if force_slab_index is None else min(force_slab_index, len(slabs) - 1)
    band = slabs[i]
    rate = float(band["rate"])
    forced_note = "" if force_slab_index is None else " (charged in the slab the bill used)"

    if mode == "flat_by_band":
        amount = units * rate
        lines.append(
            MoneyLine(
                label=f"Energy charges — {units:g} units x Rs {rate:g}",
                amount=round(amount, 2),
                note=f'flat rate of the {band_label(band)} slab applied to every unit{forced_note}',
            )
        )
        return round(amount, 2), lines

    if mode == "one_previous_slab":
        # Only protected residential consumers are given the benefit of one previous slab.
        if i == 0:
            amount = units * rate
            lines.append(
                MoneyLine(
                    label=f"Energy charges — {units:g} units x Rs {rate:g}",
                    amount=round(amount, 2),
                    note=f"{band_label(band)} slab{forced_note}",
                )
            )
            return round(amount, 2), lines
        prev = slabs[i - 1]
        prev_floor = float(slabs[i - 2]["upto"]) if i >= 2 else 0.0
        prev_width = float(prev["upto"]) - prev_floor
        units_at_prev = min(units, prev_width)
        units_at_cur = max(0.0, units - units_at_prev)
        amount_prev = units_at_prev * float(prev["rate"])
        amount_cur = units_at_cur * rate
        lines.append(
            MoneyLine(
                label=f"Energy charges — first {units_at_prev:g} units x Rs {prev['rate']:g}",
                amount=round(amount_prev, 2),
                note="benefit of one previous slab",
            )
        )
        if units_at_cur > 0:
            lines.append(
                MoneyLine(
                    label=f"Energy charges — next {units_at_cur:g} units x Rs {rate:g}",
                    amount=round(amount_cur, 2),
                    note=f"{band_label(band)} slab{forced_note}",
                )
            )
        return round(amount_prev + amount_cur, 2), lines

    # progressive (full telescopic) — supported for completeness
    amount = 0.0
    floor = 0.0
    remaining = units
    for slab in slabs:
        upto = slab.get("upto")
        ceiling = float(upto) if upto is not None else float("inf")
        width = ceiling - floor
        take = min(remaining, width)
        if take <= 0:
            break
        part = take * float(slab["rate"])
        amount += part
        lines.append(
            MoneyLine(
                label=f"Energy charges — {take:g} units x Rs {slab['rate']:g}",
                amount=round(part, 2),
                note=f"{band_label(slab)} slab",
            )
        )
        remaining -= take
        floor = ceiling
    return round(amount, 2), lines


def band_label(slab: dict[str, Any]) -> str:
    upto = slab.get("upto")
    return f"up to {int(upto)}" if upto is not None else "above 700"


def fixed_charge(units: float, category_cfg: dict[str, Any], load_kw: Optional[float]) -> tuple[float, str]:
    slabs = category_cfg["slabs"]
    band = slabs[find_slab_index(units, slabs)]
    per_kw = float(band.get("fixed_per_kw", 0) or 0)
    if per_kw <= 0:
        return 0.0, "no fixed charge in this category"
    if not load_kw or load_kw <= 0:
        return 0.0, "sanctioned load not read — fixed charge excluded from both sides"
    return round(per_kw * load_kw, 2), f"Rs {per_kw:g}/kW x {load_kw:g} kW sanctioned load"


def slab_of(units: float, tariff: TariffConfig, category: str) -> Optional[int]:
    if category not in tariff.categories:
        return None
    return find_slab_index(units, tariff.category(category)["slabs"])


def slab_boundary_crossed(low_units: float, high_units: float, tariff: TariffConfig, category: str) -> Optional[float]:
    """The slab ceiling that `high_units` crosses and `low_units` does not."""
    if category not in tariff.categories:
        return None
    slabs = tariff.category(category)["slabs"]
    i_low, i_high = find_slab_index(low_units, slabs), find_slab_index(high_units, slabs)
    if i_high <= i_low:
        return None
    return float(slabs[i_low]["upto"])


# --------------------------------------------------------------------------
# effective rates: bill first, config second
# --------------------------------------------------------------------------
@dataclass
class RateContext:
    load_kw: Optional[float] = None
    fca_per_unit: float = 0.0
    qta_per_unit: float = 0.0
    fc_surcharge_per_unit: float = 0.0
    duty_percent: float = 0.0
    gst_percent: float = 0.0
    ptv_fee: float = 0.0
    income_tax_percent: float = 0.0
    income_tax_threshold: float = 0.0
    notes: list[str] = field(default_factory=list)
    sources_used: set[str] = field(default_factory=set)


def build_rate_context(bill: BillData, tariff: TariffConfig) -> RateContext:
    """Resolve every auxiliary rate, preferring what is printed on the bill."""
    adj = tariff["adjustments"]
    tax = tariff["taxes"]
    ctx = RateContext(load_kw=bill.sanctioned_load_kw)

    # --- per-unit adjustments -------------------------------------------------
    if bill.fca_per_unit_printed is not None:
        ctx.fca_per_unit = float(bill.fca_per_unit_printed)
        ctx.notes.append(f"Fuel adjustment taken from your bill: Rs {ctx.fca_per_unit:g}/unit.")
        ctx.sources_used.add("bill")
    else:
        ctx.fca_per_unit = float(adj["fca_per_unit"])
        ctx.notes.append(f"Fuel adjustment from tariff config: Rs {ctx.fca_per_unit:g}/unit.")
        ctx.sources_used.add("config")

    if bill.qta_per_unit_printed is not None:
        ctx.qta_per_unit = float(bill.qta_per_unit_printed)
        ctx.notes.append(f"Quarterly adjustment taken from your bill: Rs {ctx.qta_per_unit:g}/unit.")
        ctx.sources_used.add("bill")
    else:
        ctx.qta_per_unit = float(adj["qta_per_unit"])
        ctx.notes.append(f"Quarterly adjustment from tariff config: Rs {ctx.qta_per_unit:g}/unit.")
        ctx.sources_used.add("config")

    if bill.fc_surcharge_per_unit_printed is not None:
        ctx.fc_surcharge_per_unit = float(bill.fc_surcharge_per_unit_printed)
        ctx.notes.append(f"FC surcharge taken from your bill: Rs {ctx.fc_surcharge_per_unit:g}/unit.")
        ctx.sources_used.add("bill")
    else:
        ctx.fc_surcharge_per_unit = float(adj["fc_surcharge_per_unit"])
        ctx.notes.append(f"FC surcharge from tariff config: Rs {ctx.fc_surcharge_per_unit:g}/unit.")
        ctx.sources_used.add("config")

    # --- taxes: derive the household's own effective rate from their bill -----
    base = _printed_variable_base(bill)
    ctx.duty_percent = float(tax["electricity_duty_percent"])
    ctx.gst_percent = float(tax["gst_percent"])
    if base and base > 0:
        if bill.electricity_duty is not None and bill.electricity_duty >= 0:
            derived = round(float(bill.electricity_duty) / base * 100, 3)
            if 0 <= derived <= 10:
                ctx.duty_percent = derived
                ctx.notes.append(f"Electricity duty derived from your bill: {ctx.duty_percent:g}% of the variable charge.")
                ctx.sources_used.add("bill")
        if bill.gst is not None and bill.gst >= 0:
            duty_amt = float(bill.electricity_duty or 0.0)
            gst_base = base + duty_amt
            if gst_base > 0:
                derived = round(float(bill.gst) / gst_base * 100, 3)
                if 0 <= derived <= 30:
                    ctx.gst_percent = derived
                    ctx.notes.append(f"GST derived from your bill: {ctx.gst_percent:g}% of charges plus duty.")
                    ctx.sources_used.add("bill")
    if "bill" not in ctx.sources_used or bill.gst is None:
        ctx.notes.append(f"Tax rates from tariff config: duty {ctx.duty_percent:g}%, GST {ctx.gst_percent:g}%.")
        ctx.sources_used.add("config")

    ctx.ptv_fee = float(bill.ptv_fee) if bill.ptv_fee is not None else float(tax["ptv_fee"])
    ctx.income_tax_percent = float(tax["income_tax_non_filer_percent"])
    ctx.income_tax_threshold = float(tax["income_tax_threshold"])
    return ctx


def _printed_variable_base(bill: BillData) -> Optional[float]:
    """Energy + adjustments as printed on the bill, used to derive real tax rates."""
    if bill.energy_charges is None:
        return None
    base = float(bill.energy_charges) + float(bill.adjustments_total or 0.0)
    return base if base > 0 else None


# --------------------------------------------------------------------------
# the bill itself
# --------------------------------------------------------------------------
def compute_bill(
    units: float,
    category: str,
    tariff: TariffConfig,
    ctx: RateContext,
    label: str = "Bill",
    force_slab_index: Optional[int] = None,
) -> BillBreakdown:
    """Rebuild one month's bill from first principles, showing every line."""
    units = round(max(0.0, float(units)), 3)
    notes: list[str] = []
    if category not in tariff.categories:
        return BillBreakdown(label=label, units=units, category=category, lines=[], total=0.0,
                             notes=["category could not be determined — bill not recomputed"])

    cfg = tariff.category(category)
    adj_cfg = tariff["adjustments"]
    tax_cfg = tariff["taxes"]
    is_lifeline = category == "lifeline"
    is_protected = category == "protected"

    lines: list[MoneyLine] = []

    energy, energy_lines = energy_charge(units, cfg, force_slab_index=force_slab_index)
    lines.extend(energy_lines)

    fixed, fixed_note = fixed_charge(units, cfg, ctx.load_kw)
    if fixed > 0:
        lines.append(MoneyLine(label="Fixed charges", amount=fixed, note=fixed_note))
    else:
        notes.append(f"Fixed charges: {fixed_note}.")

    # per-unit adjustments
    if cfg.get("exempt_from_adjustments") and adj_cfg.get("lifeline_exempt"):
        notes.append("Lifeline consumers are exempt from fuel and quarterly adjustments.")
        adj_total = 0.0
    else:
        fca = round(units * ctx.fca_per_unit, 2)
        qta = round(units * ctx.qta_per_unit, 2)
        surcharge_rate = (
            float(adj_cfg.get("fc_surcharge_per_unit_protected", ctx.fc_surcharge_per_unit))
            if is_protected
            else ctx.fc_surcharge_per_unit
        )
        surcharge = round(units * surcharge_rate, 2)
        if fca:
            lines.append(MoneyLine(label=f"Fuel adjustment — {units:g} x Rs {ctx.fca_per_unit:g}", amount=fca))
        if qta:
            lines.append(MoneyLine(label=f"Quarterly adjustment — {units:g} x Rs {ctx.qta_per_unit:g}", amount=qta))
        if surcharge:
            lines.append(MoneyLine(label=f"FC surcharge — {units:g} x Rs {surcharge_rate:g}", amount=surcharge))
        adj_total = round(fca + qta + surcharge, 2)

    variable = round(energy + adj_total, 2)

    # taxes
    if cfg.get("exempt_from_taxes") and tax_cfg.get("lifeline_exempt"):
        notes.append("Lifeline consumers are exempt from electricity duty and GST in this configuration.")
        duty = gst = ptv = 0.0
    else:
        duty = round(variable * ctx.duty_percent / 100.0, 2)
        gst = round((variable + duty) * ctx.gst_percent / 100.0, 2)
        ptv = round(ctx.ptv_fee, 2)
        if duty:
            lines.append(MoneyLine(label=f"Electricity duty {ctx.duty_percent:g}%", amount=duty,
                                   note="of the variable charge"))
        if gst:
            lines.append(MoneyLine(label=f"GST {ctx.gst_percent:g}%", amount=gst,
                                   note="of charges plus duty"))
        if ptv:
            lines.append(MoneyLine(label="PTV licence fee", amount=ptv))
    income_tax = 0.0

    total = round(variable + fixed + duty + gst + ptv, 2)
    if not is_lifeline and total >= ctx.income_tax_threshold and ctx.income_tax_percent > 0:
        notes.append(
            f"If the consumer is not on the FBR Active Taxpayers List, {ctx.income_tax_percent:g}% "
            f"income tax applies above Rs {ctx.income_tax_threshold:g} — excluded from this working."
        )
    minimum = float(tariff["fixed_charge"]["minimum_bill_single_phase"])
    if units > 0 and 0 < total < minimum and fixed == 0:
        notes.append(f"Minimum bill of Rs {minimum:g} would apply; the higher figure is used.")
        total = minimum

    return BillBreakdown(label=label, units=units, category=category, lines=lines,
                         total=round(total, 2), notes=notes)


def printed_current_charges(bill: BillData) -> Optional[float]:
    """What the household is actually being asked to pay FOR THIS MONTH.

    Arrears, instalments and late-payment surcharges are removed: they are real
    money, but they are not this month's charges and must never be counted as an
    overcharge.
    """
    total = bill.payable_within_due_date if bill.payable_within_due_date is not None else bill.total_payable
    if total is None:
        return None
    total = float(total)
    subtracted = []
    for label, value in (("arrears", bill.arrears), ("instalments", bill.installments),
                         ("late payment surcharge", bill.late_payment_surcharge)):
        if value:
            total -= float(value)
            subtracted.append(f"{label} Rs {float(value):,.0f}")
    return round(max(0.0, total), 2)


def printed_current_charges_note(bill: BillData) -> str:
    bits = []
    if bill.arrears:
        bits.append(f"arrears Rs {float(bill.arrears):,.0f} removed")
    if bill.installments:
        bits.append(f"instalments Rs {float(bill.installments):,.0f} removed")
    if bill.late_payment_surcharge:
        bits.append(f"late payment surcharge Rs {float(bill.late_payment_surcharge):,.0f} removed")
    if not bits:
        return "no arrears or instalments on the bill"
    return "; ".join(bits)


# --------------------------------------------------------------------------
# category entitlement
# --------------------------------------------------------------------------
def entitled_category(bill: BillData, tariff: TariffConfig) -> tuple[str, str, list[str]]:
    """Which category this household actually qualifies for, and why.

    Returns (category, reason, evidence strings).
    """
    ev: list[str] = []
    hist = bill.units_history_last6 or []
    hist = [float(x) for x in hist if x is not None]

    # explicit statements win over inference
    if bill.lifeline_eligible is True:
        ev.append("Bill/consumer record states lifeline eligibility.")
        return "lifeline", "lifeline eligibility stated", ev

    load = bill.sanctioned_load_kw
    lifeline_units_ok = bool(hist) and max(hist) <= 100 if hist else None

    if load is not None and load <= 1.0 and (bill.connection_phase in (None, "single")):
        if hist:
            if max(hist) <= 100:
                ev.append(f"Sanctioned load {load:g} kW on a single-phase connection.")
                ev.append(f"Highest of the last six months: {max(hist):g} units (lifeline limit 100).")
                return "lifeline", "lifeline load and usage conditions both met", ev
        elif bill.units_billed is not None and bill.units_billed <= 100:
            ev.append(f"Sanctioned load {load:g} kW on a single-phase connection.")
            ev.append("No six-month history available on the copy supplied.")
            return "lifeline", "lifeline load condition met and usage within 100 units", ev

    if bill.protected_eligible is True:
        ev.append("Bill/consumer record states protected status.")
        return "protected", "protected status stated", ev

    if hist:
        worst = max(hist)
        ev.append(f"Last six months' units: {', '.join(f'{h:g}' for h in hist)}.")
        if worst <= 200:
            ev.append(f"Highest month in the last six: {worst:g} units (protected limit 200).")
            return "protected", "200 units or less in each of the last six months", ev
        ev.append(f"Highest month in the last six: {worst:g} units — above the protected limit of 200.")
        return "unprotected", "exceeded 200 units within the last six months", ev

    return Category.UNKNOWN.value, "not enough history on the bill to determine entitlement", ev


def category_name(category: str, tariff: TariffConfig) -> str:
    if category in tariff.categories:
        return tariff.category(category)["name_en"]
    return "Not stated on the bill"


def effective_entitlement(
    entitled: str,
    lawful_units: Optional[float],
    tariff: TariffConfig,
) -> tuple[str, str, list[str]]:
    """The category this household may lawfully be billed in **this month**.

    Entitlement is not unconditional.  A protected household that lawfully uses
    more than 200 units in a proper 30-day month is billed at un-protected rates
    for that month, and a lifeline household that lawfully exceeds 100 units is
    not billed as lifeline.  Getting this wrong would produce a false accusation
    against a correctly issued bill, so it is enforced here and tested.

    `lawful_units` is consumption over a lawful 30-day billing month where that
    can be established, otherwise the units billed.
    """
    if entitled not in tariff.categories or lawful_units is None:
        return entitled, "", []
    cfg = tariff.category(entitled)
    max_units = cfg.get("max_units")
    if max_units is None or lawful_units <= float(max_units) + 1e-9:
        return entitled, "", []

    evidence = [
        f"Consumption over a lawful billing month: {lawful_units:.0f} units.",
        f"{cfg['name_en']} applies up to {float(max_units):g} units.",
    ]
    if entitled == "protected":
        return (
            "unprotected",
            f"usage of {lawful_units:.0f} units in a lawful billing month is above the protected limit of "
            f"{float(max_units):g}, so un-protected rates apply to this month",
            evidence,
        )
    if entitled == "lifeline":
        # lifeline households qualify as protected whenever they stay under 200 units
        fallback = "protected" if lawful_units <= 200 else "unprotected"
        return (
            fallback,
            f"usage of {lawful_units:.0f} units in a lawful billing month is above the lifeline limit of "
            f"{float(max_units):g}, so this month is billed as {category_name(fallback, tariff)}",
            evidence,
        )
    return entitled, "", []


def _fmt_money(value: float) -> str:
    """Rupees, for a sentence a household will read."""
    return f"Rs {value:,.0f}"

"""BillSahi — extraction validation.

Reading a bill is easy. Knowing whether you read it *correctly* is the hard part,
and it is the part that decides whether a household is told the truth.

This module takes what a reader produced and interrogates it:

  * do the two readings actually produce the units billed?
  * is the present reading higher than the previous one?
  * do the dates run in the right order, and are they plausible?
  * is the reference number the length a LESCO reference number must be?
  * are the rupee figures in a range a domestic bill can plausibly fall in?

A field that fails is **never silently used and never silently discarded**. Its
confidence is cut so it appears in the "please confirm" list, and a plain-English
warning says what looks wrong and why. If a value can be derived from other
values that *were* read cleanly — units from two readings, for instance — it is
derived, marked as derived, and given a lower confidence than something printed.

That is the difference between a demo that reads our own sample bills and a tool
that can be handed a photograph of a real one.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Optional

from .. import reference as ref_mod
from ..schemas import BillData, FieldConfidence

MAX_PLAUSIBLE_UNITS = 20000          # a domestic connection, generously
MAX_PLAUSIBLE_AMOUNT = 5_000_000     # rupees, generously
MIN_READING_GAP_DAYS = 15            # shorter than this between readings is suspicious
MAX_READING_GAP_DAYS = 120


class Validator:
    def __init__(self, bill: BillData, confidence: FieldConfidence):
        self.bill = bill
        self.conf = dict(confidence.values)
        self.warnings: list[str] = []
        self.derived: list[str] = []

    # -- helpers ---------------------------------------------------------
    def cut(self, field: str, to: float = 0.4) -> None:
        self.conf[field] = min(self.conf.get(field, 1.0), to)

    def warn(self, message: str) -> None:
        if message not in self.warnings:
            self.warnings.append(message)

    # -- the checks ------------------------------------------------------
    def run(self) -> tuple[BillData, FieldConfidence, list[str], list[str]]:
        self._readings()
        self._units()
        self._dates()
        self._reference()
        self._money()
        self._category()
        return self.bill, FieldConfidence(values=self.conf), self.warnings, self.derived

    # 1 — the two meter readings must make sense together
    def _readings(self) -> None:
        b = self.bill
        if b.meter_reading_previous is not None and b.meter_reading_current is not None:
            prev, cur = float(b.meter_reading_previous), float(b.meter_reading_current)
            if cur < prev:
                self.warn(
                    f"The present reading ({cur:g}) is lower than the previous reading ({prev:g}). On an ordinary "
                    f"meter that cannot be right — one of the two was probably misread. Please check both against "
                    f"the printed bill."
                )
                self.cut("meter_reading_current", 0.35)
                self.cut("meter_reading_previous", 0.35)
            elif cur - prev > MAX_PLAUSIBLE_UNITS:
                self.warn(
                    f"The two readings differ by {cur - prev:,.0f} units, which is far beyond a domestic connection. "
                    f"One of the readings was probably misread."
                )
                self.cut("meter_reading_current", 0.4)

    # 2 — units: cross-check, and derive them if the bill's own units are unreadable
    def _units(self) -> None:
        b = self.bill
        have_readings = b.meter_reading_previous is not None and b.meter_reading_current is not None
        difference = (
            float(b.meter_reading_current) - float(b.meter_reading_previous) if have_readings else None
        )

        if b.units_billed is None and difference is not None and 0 <= difference <= MAX_PLAUSIBLE_UNITS:
            b.units_billed = difference
            self.conf["units_billed"] = 0.7
            self.derived.append(
                f"Units were not legible, so they were worked out from the two readings "
                f"({b.meter_reading_current:g} − {b.meter_reading_previous:g} = {difference:g}). Please confirm."
            )
            self.bill = b
            return

        if b.units_billed is not None:
            units = float(b.units_billed)
            if units < 0 or units > MAX_PLAUSIBLE_UNITS:
                self.warn(f"The units read as {units:g}, which is not plausible for a household. Please re-check it.")
                self.cut("units_billed", 0.3)
            elif difference is not None and abs(units - difference) > 1.0 and difference >= 0:
                # this may be a genuine finding, not a misread — say so without deciding
                self.warn(
                    f"The bill shows {units:g} units, but the two readings printed on it differ by {difference:g}. "
                    f"This may be exactly what is wrong with the bill — or a misread. Please confirm both numbers."
                )
                self.cut("units_billed", min(self.conf.get("units_billed", 1.0), 0.6))

    # 3 — dates must run forwards and be plausible
    def _dates(self) -> None:
        b = self.bill
        prev, cur = b.reading_date_previous, b.reading_date_current
        today = date.today()

        if prev and cur:
            days = (cur - prev).days
            if days <= 0:
                self.warn(
                    f"the reading dates are the wrong way round ({prev.isoformat()} to {cur.isoformat()}). "
                    f"The two dates were probably swapped or misread."
                )
                self.cut("reading_date_current", 0.3)
                self.cut("reading_date_previous", 0.3)
            elif days > MAX_READING_GAP_DAYS:
                self.warn(
                    f"The reading dates are {days} days apart, which is longer than any billing cycle. "
                    f"Please check both dates."
                )
                self.cut("reading_date_current", 0.5)
                self.cut("reading_date_previous", 0.5)
            elif days < MIN_READING_GAP_DAYS:
                self.warn(
                    f"The reading dates are only {days} days apart. That can be correct, but it is unusual — "
                    f"please check both dates."
                )
                self.cut("reading_date_current", 0.6)

        for field, value in (("reading_date_current", cur), ("reading_date_previous", prev),
                             ("issue_date", b.issue_date), ("due_date", b.due_date)):
            if value and (value > today + timedelta(days=400) or value < date(2005, 1, 1)):
                self.warn(f"The {field.replace('_', ' ')} read as {value.isoformat()}, which is not a plausible date.")
                self.cut(field, 0.3)

        if b.issue_date and b.due_date and b.due_date < b.issue_date:
            self.warn("The due date is earlier than the issue date, so one of them was misread.")
            self.cut("due_date", 0.4)

        if b.reading_date_current and b.issue_date and b.issue_date < b.reading_date_previous:
            self.warn("The bill was issued before the previous reading was taken — please check the dates.")
            self.cut("issue_date", 0.4)

    # 4 — a LESCO reference number has a fixed shape
    def _reference(self) -> None:
        b = self.bill
        if not b.reference_number:
            return
        info = ref_mod.decode_reference(b.reference_number)
        if not info.get("valid_format"):
            self.warn(info["format_note"])
            self.cut("reference_number", 0.35)
        elif info.get("connection_class"):
            if b.connection_class is None:
                b.connection_class = info["connection_class"]
                self.bill = b

    # 5 — rupee figures must be in a believable range
    def _money(self) -> None:
        b = self.bill
        for field in ("total_payable", "payable_within_due_date", "energy_charges"):
            value = getattr(b, field)
            if value is None:
                continue
            if value < 0 or value > MAX_PLAUSIBLE_AMOUNT:
                self.warn(f"The {field.replace('_', ' ')} read as {value:,.0f}, which is not a believable amount.")
                self.cut(field, 0.3)
        if b.total_payable is not None and b.energy_charges is not None:
            if float(b.energy_charges) > float(b.total_payable) + 1:
                self.warn(
                    f"The energy charges ({float(b.energy_charges):,.0f}) are higher than the total payable "
                    f"({float(b.total_payable):,.0f}), so one of the two was misread."
                )
                self.cut("energy_charges", 0.4)

    # 6 — category must be one a household can actually be on
    def _category(self) -> None:
        b = self.bill
        if b.category_applied_raw and b.category_applied.value == "unknown":
            self.warn(
                f"The bill says “{b.category_applied_raw}”, which BillSahi does not recognise as a domestic "
                f"category. Please choose the category yourself."
            )
            self.cut("category_applied", 0.4)


def validate_extraction(
    bill: BillData, confidence: FieldConfidence
) -> tuple[BillData, FieldConfidence, list[str], list[str]]:
    """Returns (bill, adjusted confidence, warnings, notes about derived values)."""
    return Validator(bill, confidence).run()

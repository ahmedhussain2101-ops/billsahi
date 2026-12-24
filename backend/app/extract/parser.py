"""Deterministic LESCO bill parser.

This is the no-AI path, and it is a real one: given the text of a bill — from a
PDF's text layer or from local OCR of a photograph — it finds the labels the
Consumer Service Manual 6.4.1 requires every bill to carry and pulls the values
out. It works on English and Urdu labels, on the layouts LESCO and the other
DISCOs actually print, and on the mess OCR makes of a phone photo.

Three things make it survive contact with real bills rather than only our samples:

  1. **Label and value are often on different lines.** Text extracted from a PDF or
     from OCR very frequently gives "PREVIOUS READING" on one line and "18420" on
     the next. Every field therefore tries the same line first, then the next one.

  2. **Labels vary between bills.** "PRESENT READING", "PRES READING", "CURRENT
     METER READING" and "PRESENT METER READING" are all the same field. Each field
     carries a list of the wordings actually printed on Pakistani bills.

  3. **OCR mangles digits.** A token that is numeric apart from an O, l, S or B is
     repaired before it is read — carefully, and only inside numbers.

Every value carries a confidence, and anything questionable goes back to the
household to confirm. See `validate.py` for what happens next.
"""

from __future__ import annotations

import re
from datetime import date, datetime
from typing import Any, Optional

from ..schemas import BillData, Category, FieldConfidence

MONTHS = {
    "JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
    "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12,
}
MONTH_UR = {
    "جنوری": 1, "فروری": 2, "مارچ": 3, "اپریل": 4, "مئی": 5, "جون": 6,
    "جولائی": 7, "اگست": 8, "ستمبر": 9, "اکتوبر": 10, "نومبر": 11, "دسمبر": 12,
}
URDU_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")

# characters OCR confuses with digits, repaired only inside a numeric token
OCR_DIGIT_FIXES = str.maketrans("OoQIl|SsBb", "0001115588")


def _clean(text: str) -> str:
    text = text.translate(URDU_DIGITS)
    text = text.replace("\u2013", "-").replace("\u2014", "-").replace("\u2018", "'").replace("\u2019", "'")
    return text


CONFUSABLES = set("OoQIl|SsBb")
MONTH_NAMES = set(MONTHS) | set(MONTH_UR)


def _repair_number(token: str) -> str:
    """'1O,4S2' -> '10,452'.

    Applied only when every letter in the token is one OCR actually confuses with a
    digit, and never when the token contains a month name — repairing '12-NOV-2026'
    into '12-N0V-2026' would destroy the date it was meant to save.
    """
    token = token.strip()
    if not token:
        return token
    letters = [ch for ch in token if ch.isalpha()]
    digits = sum(ch.isdigit() for ch in token)
    if not (digits and letters):
        return token
    if any(ch not in CONFUSABLES for ch in letters):
        return token
    upper = token.upper()
    if any(month in upper for month in MONTH_NAMES):
        return token
    if len(letters) <= max(2, len(token) // 3):
        return token.translate(OCR_DIGIT_FIXES)
    return token


def _num(raw: Optional[str]) -> Optional[float]:
    """Reads a number out of whatever OCR produced.

    OCR turns "3,768.89" into "3.,768.89" often enough that a naive pattern reads it
    as 3. So: keep digits, dots, commas and a leading minus, drop everything else,
    then treat the LAST dot as the decimal point."""
    if raw is None:
        return None
    text = _repair_number(str(raw)).strip()
    text = re.sub(r"[^0-9.,\-]", "", text).replace(",", "")
    if not text:
        return None
    negative = text.startswith("-")
    text = text.replace("-", "")
    if text.count(".") > 1:
        head, _, tail = text.rpartition(".")
        text = head.replace(".", "") + "." + tail      # 3.768.89 -> 3768.89
    if text.startswith("."):
        text = "0" + text
    try:
        value = float(text)
    except ValueError:
        return None
    return -value if negative else value


def _date(raw: Optional[str]) -> Optional[date]:
    if not raw:
        return None
    raw = _repair_number(raw).strip().upper().replace(".", "-")
    raw = re.sub(r"\s+", "-", raw)
    for fmt in ("%d-%b-%Y", "%d-%b-%y", "%d-%B-%Y", "%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d",
                "%d-%m-%y", "%d-%B-%y", "%d-%b-%y."):
        try:
            return datetime.strptime(raw, fmt).date()
        except ValueError:
            continue
    m = re.match(r"(\d{1,2})[-/]([A-Z]{3})[-/](\d{2,4})", raw)
    if m and m.group(2)[:3] in MONTHS:
        day, mon, yr = int(m.group(1)), MONTHS[m.group(2)[:3]], int(m.group(3))
        yr = yr + 2000 if yr < 100 else yr
        try:
            return date(yr, mon, day)
        except ValueError:
            return None
    return None


DATE_PAT = r"(\d{1,2}[-/\s][A-Z]{3,9}[-/\s]\d{2,4}|\d{1,2}[-/]\d{1,2}[-/]\d{2,4}|\d{4}-\d{2}-\d{2})"
NUM_PAT = r"(-?[\d][\d.,]*\d|\d)"


class BillTextParser:
    def __init__(self, text: str):
        self.raw = text or ""
        self.text = _clean(self.raw)
        self.upper = re.sub(r"[ \t]+", " ", self.text).upper()
        self.lines = [ln.strip() for ln in self.upper.splitlines()]
        self.found: dict[str, tuple[Any, float]] = {}

    # -- finding a value -------------------------------------------------
    def _search(self, labels: list[str], value_pat: str, conf: float,
                gap: Optional[str] = None, text: bool = False) -> Optional[re.Match]:
        """Find a value that follows its label.

        Two different rules, because numbers and words misbehave differently:

        * **Numbers and dates** — the gap may cross spaces, punctuation, stray words
          and a line break. Extracted text routinely prints "TOTAL PAYABLE WITHIN DUE
          DATE" on one line and "Rs 10,989.20" on the next. The gap may not contain a
          digit, so a field can never reach across another field's number to find its own.

        * **Text** (a name, an address, a sub-division) — the gap is whitespace and
          punctuation only. A looser gap would let "SUB DIVISION" skip past "ICHRA" and
          capture whatever word came after it, which is how a name becomes "Ess".
        """
        # a caller-supplied gap always wins; otherwise text is strict and numbers are lenient
        pat_gap = gap if gap is not None else (r"[\s:\.\-]{0,4}" if text else r"[^\d]{0,20}")
        for label in labels:
            m = re.search(label + pat_gap + value_pat, self.upper)
            if m:
                return m
        return None

    def _number_field(self, field: str, labels: list[str], conf: float = 0.93,
                      gap: Optional[str] = None) -> Optional[float]:
        m = self._search(labels, NUM_PAT, conf, gap)   # gap=None -> _search's own default
        if not m:
            return None
        val = _num(m.group(1))
        if val is None:
            return None
        self.found[field] = (val, conf)
        return val

    def _money_on_following_line(self, labels: list[str]) -> Optional[float]:
        """Finds an amount printed under its label when the columns have been scrambled.

        OCR reads across the columns of a bill, so a label and its amount can end up
        separated by a line belonging to a different box entirely:

            FUEL ADJUSTMENT
            METER LES5530118     <- belongs to the snapshot box
            650.30               <- this is the fuel adjustment

        So: find the label's line, then take the first line within the next three
        that is *nothing but* an amount."""
        for label in labels:
            try:
                pattern = re.compile(label, re.IGNORECASE)
            except re.error:
                continue
            for i, line in enumerate(self.lines):
                if not pattern.search(line):
                    continue
                if re.search(r"\d", pattern.sub("", line)):     # value already on this line
                    continue
                for candidate in self.lines[i + 1:i + 4]:
                    stripped = candidate.strip()
                    if re.fullmatch(r"(?:RS\.?|PKR)?\s*-?[\d][\d.,]*\s*(?:ONLY|/-)?", stripped):
                        value = _num(stripped)
                        if value is not None:
                            return value
        return None

    def _date_field(self, field: str, labels: list[str], conf: float = 0.9) -> Optional[date]:
        for label in labels:
            m = re.search(label + r"[^\d]{0,16}" + DATE_PAT, self.upper)
            if m:
                parsed = _date(m.group(1))
                if parsed:
                    self.found[field] = (parsed, conf)
                    return parsed
        return None

    # -- the bill --------------------------------------------------------
    def parse(self) -> tuple[BillData, FieldConfidence, list[str]]:
        u = self.upper
        data: dict[str, Any] = {}
        warnings: list[str] = []

        # ── identity ────────────────────────────────────────────────────
        m = self._search(
            [r"REF(?:ERENCE)?\.?\s*(?:NO|NUMBER|#)\.?", r"REF\.?\s*NO", r"ریفرنس\s*نمبر"],
            r"(\d[\d \-]{8,22}\d?\s?[UR]?)", 0.95, text=True)
        if m:
            raw_ref = m.group(1)
            digits = re.sub(r"\D", "", raw_ref)
            suffix = "U" if raw_ref.strip().endswith("U") else ("R" if raw_ref.strip().endswith("R") else "")
            if 10 <= len(digits) <= 16:
                data["reference_number"] = digits + suffix
                self.found["reference_number"] = (digits + suffix, 0.95 if len(digits) == 14 else 0.6)
                if suffix == "U":
                    data["connection_class"] = "urban"
                elif suffix == "R":
                    data["connection_class"] = "rural"

        m = self._search([r"CONSUMER\s*(?:ID|NO|NUMBER)", r"CUSTOMER\s*ID"], r"(\d{5,12})", 0.9, text=True)
        if m:
            data["consumer_id"] = re.sub(r"\D", "", m.group(1))
            self.found["consumer_id"] = (data["consumer_id"], 0.9)

        m = self._search(
            [r"SUB[\s\-]*DIVISION", r"SUBDIV\.?", r"S/DIV", r"سب\s*ڈویژن"],
            r"([A-Z][A-Z \.]{2,28})", 0.85, text=True)
        if m:
            name = re.split(r"\b(REF|REFERENCE|CONSUMER|METER|LOAD|TARIFF|BILLING|CATEGORY|FEEDER)\b",
                            m.group(1))[0].strip(" .,-")
            if len(name) >= 3:
                data["sub_division"] = name.title()
                self.found["sub_division"] = (data["sub_division"], 0.8)

        m = self._search([r"METER\s*(?:NO|NUMBER|#)\.?", r"METER\s*SERIAL", r"میٹر\s*نمبر"],
                         r"([A-Z0-9][A-Z0-9\-]{4,15})", 0.9, text=True)
        if m:
            meter = re.sub(r"[^A-Z0-9]", "", m.group(1))
            if any(ch.isdigit() for ch in meter):
                data["meter_number"] = meter
                self.found["meter_number"] = (meter, 0.9)

        m = self._search([r"(?:CONSUMER\s*NAME|NAME\s*(?:&|AND)?\s*ADDRESS?)", r"NAME\s*OF\s*CONSUMER"],
                         r"([A-Z][A-Z \.]{3,40})", 0.8, text=True)
        if m:
            name = re.sub(r"\s{2,}", " ", m.group(1)).strip()
            name = re.split(r"\b(ADDRESS|ADDR|REF|REFERENCE|METER|LOAD|TARIFF|CONSUMER)\b", name)[0].strip()
            if len(name) >= 3:
                data["consumer_name"] = name.title()
                self.found["consumer_name"] = (data["consumer_name"], 0.8)

        m = self._search([r"ADDRESS", r"ADDR\.?", r"پتہ"], r"([A-Z0-9][A-Z0-9 ,\.\-#]{8,80})", 0.75, text=True)
        if m:
            addr = re.split(r"\b(REF|REFERENCE|METER|LOAD|TARIFF|BILLING|CONSUMER|SUB)\b", m.group(1))[0].strip(" ,.-")
            if len(addr) >= 6:
                data["address"] = re.sub(r"\s{2,}", " ", addr).title()
                self.found["address"] = (data["address"], 0.75)

        # ── tariff and connection ────────────────────────────────────────
        m = self._search([r"TARIFF\s*(?:CODE|CATEGORY)?", r"TARIFF"],
                         r"([A-Z] ?-?\d{1,2} ?[A-Z]? ?\(?\d{0,2}\)?)", 0.9, text=True)
        if m and re.search(r"\d", m.group(1)):
            data["tariff_code"] = re.sub(r"\s+", "", m.group(1))
            self.found["tariff_code"] = (data["tariff_code"], 0.85)

        load = self._number_field("sanctioned_load_kw",
                                  [r"(?:SANCTIONED\s*)?LOAD", r"SANCTIONED\s*LOAD"], 0.9)
        if load is not None:
            data["sanctioned_load_kw"] = load
        if re.search(r"\bTHREE[\s\-]*PHASE\b|\b3[\s\-]*PHASE\b|\b3\s*Ø\b", u):
            data["connection_phase"] = "three"
        elif re.search(r"\bSINGLE[\s\-]*PHASE\b|\b1[\s\-]*PHASE\b|\b1\s*Ø\b", u):
            data["connection_phase"] = "single"

        m = self._search([r"BILL(?:ING)?\s*MONTH", r"BILL\s*FOR\s*THE\s*MONTH\s*OF", r"بلنگ\s*کا\s*مہینہ"],
                         r"([A-Z]{3,9} ?[\-']?\d{2,4})", 0.9, text=True)
        if m:
            label = re.sub(r"\s+", "-", m.group(1).strip())
            data["billing_month"] = label.title().replace("--", "-")
            self.found["billing_month"] = (data["billing_month"], 0.9)

        # ── dates ────────────────────────────────────────────────────────
        prev_date = self._date_field("reading_date_previous", [
            r"PREV(?:IOUS)?\.?\s*(?:METER\s*)?READ(?:ING)?\s*DATE",
            r"LAST\s*(?:METER\s*)?READ(?:ING)?\s*DATE",
            r"PREV\.?\s*READING\s*DATE",
        ])
        if prev_date:
            data["reading_date_previous"] = prev_date

        cur_date = self._date_field("reading_date_current", [
            r"PRESENT\s*(?:METER\s*)?READ(?:ING)?\s*DATE",
            r"CURRENT\s*(?:METER\s*)?READ(?:ING)?\s*DATE",
            r"(?<!PREVIOUS\s)(?<!PREV\s)(?<!LAST\s)(?<!PREVIOUS\sMETER\s)READ(?:ING)?\s*DATE",
        ])
        if cur_date:
            data["reading_date_current"] = cur_date

        issue = self._date_field("issue_date", [r"ISSUE\s*DATE", r"BILL\s*(?:ISSUE\s*)?DATE"])
        if issue:
            data["issue_date"] = issue
        due = self._date_field("due_date", [r"DUE\s*DATE", r"PAYABLE\s*(?:BY|UNTIL)", r"آخری\s*تاریخ"])
        if due:
            data["due_date"] = due

        # ── readings and units ───────────────────────────────────────────
        prev_read = self._number_field("meter_reading_previous", [
            r"PREV(?:IOUS)?\.?\s*(?:METER\s*)?READING(?!\s*DATE)(?!\s*DT)",
            r"PREV\.?\s*READ(?:ING)?(?!\s*DATE)",
            r"LAST\s*READING(?!\s*DATE)",
        ])
        if prev_read is not None:
            data["meter_reading_previous"] = prev_read

        cur_read = self._number_field("meter_reading_current", [
            r"(?:PRESENT|CURRENT|PRES\.?)\s*(?:METER\s*)?READING(?!\s*DATE)(?!\s*DT)",
            r"PRES\.?\s*READ(?:ING)?(?!\s*DATE)",
        ])
        if cur_read is not None:
            data["meter_reading_current"] = cur_read

        units = self._number_field("units_billed", [
            r"(?:TOTAL\s*)?UNITS\s*(?:CONSUMED|BILLED|USED)?",
            r"CONSUMPTION\s*(?:UNITS)?",
            r"یونٹس",
        ])
        if units is not None:
            data["units_billed"] = units

        m = self._search([r"BILL(?:ING)?\s*(?:DAYS|PERIOD)", r"NO\.?\s*OF\s*DAYS"], r"(\d{1,3})", 0.85,
                         gap=r"[^\d]{0,10}")
        if m:
            data["billing_days_printed"] = int(m.group(1))
            self.found["billing_days_printed"] = (int(m.group(1)), 0.85)

        # ── category ─────────────────────────────────────────────────────
        if re.search(r"\bLIFE[\s\-]*LINE\b|لائف\s*لائن", u):
            data["category_applied"] = Category.LIFELINE
            data["category_applied_raw"] = "LIFELINE"
            self.found["category_applied"] = ("lifeline", 0.9)
        elif re.search(r"\bUN[\s\-]*PROTECT(?:ED)?\b|\bNON[\s\-]*PROTECT(?:ED)?\b|غیر\s*محفوظ", u):
            data["category_applied"] = Category.UNPROTECTED
            data["category_applied_raw"] = "UN-PROTECTED"
            self.found["category_applied"] = ("unprotected", 0.9)
        elif re.search(r"\bPROTECT(?:ED)?\b|محفوظ", u):
            data["category_applied"] = Category.PROTECTED
            data["category_applied_raw"] = "PROTECTED"
            self.found["category_applied"] = ("protected", 0.9)
        else:
            data["category_applied"] = Category.UNKNOWN

        # ── how the bill was produced ────────────────────────────────────
        if re.search(r"\bDEFECTIVE\b|\bBURNT\b|\bAVERAGE\s*BILL", u):
            data["billing_type"] = "defective_average"
            data["billing_type_raw"] = "DEFECTIVE / AVERAGE"
            self.found["billing_type"] = ("defective_average", 0.8)
        elif re.search(r"\bESTIMATED\b|\bEST\.?\s*READING\b|\bAVG\b", u):
            data["billing_type"] = "estimated"
            data["billing_type_raw"] = "ESTIMATED"
            self.found["billing_type"] = ("estimated", 0.85)
        elif re.search(r"\bACTUAL\b", u):
            data["billing_type"] = "actual"
            data["billing_type_raw"] = "ACTUAL"
            self.found["billing_type"] = ("actual", 0.85)
        m = re.search(r"ESTIMATED\s*BILLS?\s*(?:IN\s*A\s*ROW)?[^0-9\n]{0,12}(\d{1,2})"
                      r"|(\d{1,2})\s*(?:CONSECUTIVE\s*)?ESTIMATED\s*BILLS?", u)
        if m:
            val = int(m.group(1) or m.group(2))
            data["consecutive_estimated_bills"] = val
            self.found["consecutive_estimated_bills"] = (val, 0.8)

        # ── meter snapshot (CSM 6.1.3) ───────────────────────────────────
        absent = re.search(
            r"NO\s*(?:METER\s*)?SNAP\s*SHOT"
            r"|SNAP\s*SHOT[^A-Z0-9]{0,3}(?:NOT|NONE|N/?A)\b"
            r"|SNAP\s*SHOT[^\n]{0,20}NOT\s*(?:PRINTED|AVAILABLE|ATTACHED)", u)
        if absent:
            data["meter_snapshot_present"] = False
            self.found["meter_snapshot_present"] = (False, 0.85)
        elif re.search(r"(METER\s*)?SNAP\s*SHOT|METER\s*IMAGE", u):
            data["meter_snapshot_present"] = True
            self.found["meter_snapshot_present"] = (True, 0.85)
            m = re.search(r"SNAP\s*SHOT\s*(?:READING)?[^0-9A-Za-z\n]{0,12}(\d{3,7})(?![\d,.])", u)
            if m:
                val = float(m.group(1))
                if data.get("meter_reading_current") is None or val <= float(data["meter_reading_current"]) + 1:
                    data["meter_snapshot_reading"] = val
                    self.found["meter_snapshot_reading"] = (val, 0.7)

        # ── money ────────────────────────────────────────────────────────
        money_fields = (
            ("energy_charges", [r"ENERGY\s*CHARGES?", r"COST\s*OF\s*ELECTRICITY", r"انرجی\s*چارجز"]),
            ("fixed_charges", [r"FIXED\s*CHARGES?"]),
            # "ELECTRICITY" alone appears in the bill's own header — the full label is required
            ("electricity_duty", [r"ELECTRICITY\s*DUTY", r"E\.?\s*DUTY", r"الیکٹرسٹی\s*ڈیوٹی"]),
            ("gst", [r"GENERAL\s*SALES\s*TAX", r"G\.?S\.?T\.?(?!\s*NO)"]),
            ("ptv_fee", [r"P\.?\s*T\.?\s*V\.?\s*(?:LICEN[CS]E)?\s*FEE"]),
            ("arrears", [r"ARREARS?", r"PAST\s*DUES?"]),
            ("installments", [r"INSTAL?MENTS?"]),
            ("late_payment_surcharge", [r"LATE\s*(?:PAYMENT\s*)?SURCHARGE", r"L\.?P\.?\s*SURCHARGE"]),
            ("total_payable", [r"TOTAL\s*PAYABLE\s*WITHIN\s*DUE\s*DATE", r"TOTAL\s*AMOUNT\s*PAYABLE",
                               r"TOTAL\s*(?:PAYABLE|AMOUNT|BILL|DUE)", r"PAYABLE\s*AMOUNT",
                               r"واجب\s*الادا\s*رقم"]),
            ("payable_within_due_date", [r"TOTAL\s*PAYABLE\s*WITHIN\s*DUE\s*DATE",
                                         r"PAYABLE\s*(?:WITHIN|BY)\s*DUE\s*DATE", r"WITHIN\s*DUE\s*DATE"]),
            ("adjustments_total", [r"FUEL\s*(?:PRICE\s*)?ADJUSTMENT", r"FUEL\s*COST\s*ADJUSTMENT",
                                   r"FCA\s*ADJUSTMENT", r"FPA\s*ADJUSTMENT"]),
        )
        for field, labels in money_fields:
            val = self._number_field(field, labels, 0.88, gap=r"[\s:.,\-]{0,4}(?:RS\.?|PKR)?[\s:.,\-]{0,4}")
            if val is None:
                val = self._money_on_following_line(labels)
                if val is not None:
                    self.found[field] = (val, 0.7)   # read across lines, so less certain
            if val is not None:
                data[field] = val

        for field, labels in (
            ("fca_per_unit_printed", [r"(?:FPA|FCA|FUEL\s*(?:PRICE\s*)?ADJUSTMENT)[^\d\n\-]{0,25}(-?\d+(?:\.\d+)?)\s*(?:PER\s*UNIT|/\s*UNIT|PKR\s*/?\s*KWH)"]),
            ("qta_per_unit_printed", [r"(?:QTA|QUARTERLY\s*(?:TARIFF\s*)?ADJUSTMENT)[^\d\n\-]{0,25}(-?\d+(?:\.\d+)?)\s*(?:PER\s*UNIT|/\s*UNIT)"]),
            ("energy_rate_printed", [r"(?:RATE\s*PER\s*UNIT|PER\s*UNIT\s*RATE|TARIFF\s*RATE)[^\d\n]{0,12}(\d+(?:\.\d+)?)"]),
        ):
            for label in labels:
                m = re.search(label, u)
                if m:
                    data[field] = float(m.group(1))
                    self.found[field] = (float(m.group(1)), 0.85)
                    break

        # ── twelve-month history (CSM 6.4.1) ─────────────────────────────
        history: dict[str, float] = {}
        for mon in MONTHS:
            for m in re.finditer(rf"\b({mon})[-\s']?(\d{{4}}|\d{{2}})(?!\d)\s*[:=]?\s+(\d{{1,5}})(?!\d)", u):
                year = m.group(2)
                year = year if len(year) == 4 else "20" + year
                key = f"{mon.title()}-{year}"
                if key not in history:
                    history[key] = float(m.group(3))
        if len(history) >= 3:
            data["units_history_12m"] = history
            self.found["units_history_12m"] = (history, 0.7)

        bill = BillData(**data)
        confidence = FieldConfidence(values={k: v[1] for k, v in self.found.items()})
        if not self.found:
            warnings.append(
                "No familiar LESCO bill labels were found in this text. The photo may be too dark, too far, "
                "or not an electricity bill — try a clearer photo, or type the six key fields by hand."
            )
        return bill, confidence, warnings


def parse_bill_text(text: str) -> tuple[BillData, FieldConfidence, list[str]]:
    return BillTextParser(text).parse()

"""BillSahi — privacy.

The people this product is built for are exactly the people who can be hurt by a
leaked bill.  A LESCO bill carries a name, a home address and a reference number
that together are enough to locate a household.

So:
  * nothing is written to disk, ever — bills are processed in memory and dropped;
  * name, address, reference number and meter number are masked in every report;
  * the unmasked values appear in exactly one place: the complaint document that
    the consumer themselves chooses to generate, and only when they tick the box;
  * no sign-up, no CNIC, no account, no analytics, no request-body logging.
"""

from __future__ import annotations

import re
from typing import Optional

from ..schemas import BillData


def _already_masked(value: Optional[str]) -> bool:
    """Masking twice must never destroy the value: '****-****-0793' stays itself."""
    return bool(value) and "*" in str(value)


def mask_name(name: Optional[str]) -> Optional[str]:
    """'Muhammad Ilyas' -> 'Muhammad I*****'  (keeps the first given name only)."""
    if not name or _already_masked(name):
        return name
    parts = [p for p in re.split(r"\s+", name.strip()) if p]
    if not parts:
        return None
    out = [parts[0]]
    for part in parts[1:]:
        out.append(part[0] + "*" * max(3, len(part) - 1))
    return " ".join(out)


def mask_address(address: Optional[str]) -> Optional[str]:
    """Keep the town/area only; drop house and street numbers."""
    if not address or _already_masked(address):
        return address
    cleaned = re.sub(r"\b(?:house|h\.?\s*no\.?|plot|flat|block|street|st\.?|gali|mohalla)\b", " ", address,
                     flags=re.IGNORECASE)
    cleaned = re.sub(r"[\d\-/,]+", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" ,.-")
    return cleaned if cleaned else "***"


def mask_reference(ref: Optional[str]) -> Optional[str]:
    """'041234567930793' -> '****-****-0793'  (last four digits only)."""
    if not ref or _already_masked(ref):
        return ref
    digits = "".join(c for c in str(ref) if c.isdigit())
    if len(digits) <= 4:
        return "*" * len(digits)
    return f"****-****-{digits[-4:]}"


def mask_meter(meter: Optional[str]) -> Optional[str]:
    if not meter or _already_masked(meter):
        return meter
    digits = "".join(c for c in str(meter) if c.isdigit())
    if len(digits) <= 3:
        return "*" * len(digits)
    return "*" * (len(digits) - 3) + digits[-3:]


def mask_bill(bill: BillData) -> BillData:
    """A copy of the bill with every identifying field masked — safe to share."""
    data = bill.model_dump()
    data["consumer_name"] = mask_name(bill.consumer_name)
    data["address"] = mask_address(bill.address)
    data["reference_number"] = mask_reference(bill.reference_number)
    data["meter_number"] = mask_meter(bill.meter_number)
    data["meter_number_on_snapshot"] = mask_meter(bill.meter_number_on_snapshot)
    return BillData(**data)


def personal_values(bill: BillData) -> list[str]:
    """The raw identifying strings, used by the tests to prove they never leak."""
    out = []
    for value in (bill.consumer_name, bill.address, bill.reference_number, bill.meter_number):
        if value and len(str(value).strip()) >= 3:
            out.append(str(value).strip())
    return out

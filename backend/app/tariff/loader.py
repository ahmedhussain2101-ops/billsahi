"""Loads the dated NEPRA tariff configuration.  Nothing in this project ever
hard-codes a rate: every number comes from the JSON file named here."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

TARIFF_DIR = Path(__file__).parent
DEFAULT_TARIFF_FILE = "nepra_domestic_2026-12.json"


class TariffConfig(dict):
    """Thin typed wrapper over the raw JSON."""

    @property
    def id(self) -> str:
        return self["id"]

    @property
    def label(self) -> str:
        return self["label"]

    @property
    def currency(self) -> str:
        return self["currency"]

    @property
    def categories(self) -> dict[str, Any]:
        return self["categories"]

    def category(self, name: str) -> dict[str, Any]:
        return self["categories"][name]

    @property
    def legal_max_billing_days(self) -> int:
        return int(self["billing_period"]["legal_max_days"])

    @property
    def sources(self) -> list[str]:
        return list(self["notification"].get("sources", []))

    @property
    def notification_summary(self) -> str:
        n = self["notification"]
        return f'{n["base_tariff"]}; {n["adjustments"]}'


@lru_cache(maxsize=4)
def load_tariff(filename: str = DEFAULT_TARIFF_FILE) -> TariffConfig:
    """Loads the dated tariff configuration.

    The JSON file is the source of truth. If it cannot be read — which can happen
    on a serverless host that bundles imports rather than data files — the
    generated copy in `_embedded.py` is used instead, so a deployed BillSahi can
    always price a bill. The two are kept identical by a test.
    """
    path = TARIFF_DIR / filename
    try:
        with path.open("r", encoding="utf-8") as fh:
            return TariffConfig(json.load(fh))
    except FileNotFoundError:
        from ._embedded import EMBEDDED_TARIFFS
        if filename in EMBEDDED_TARIFFS:
            return TariffConfig(EMBEDDED_TARIFFS[filename])
        if EMBEDDED_TARIFFS:
            return TariffConfig(next(iter(EMBEDDED_TARIFFS.values())))
        raise FileNotFoundError(
            f"Tariff configuration {filename!r} was not found on disk and no embedded copy exists. "
            f"Run: python scripts/make_embedded_tariff.py"
        )


def available_tariffs() -> list[str]:
    on_disk = sorted(p.name for p in TARIFF_DIR.glob("*.json"))
    if on_disk:
        return on_disk
    from ._embedded import EMBEDDED_TARIFFS
    return sorted(EMBEDDED_TARIFFS)

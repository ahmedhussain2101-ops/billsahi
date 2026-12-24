#!/usr/bin/env python3
"""BillSahi — agreement with NEPRA's own findings.

    python scripts/run_nepra_eval.py

Reports the one number the proposal promises: how often BillSahi flags the same
violation NEPRA found, across a set of published findings.

The cases loaded here are RECONSTRUCTIONS of findings NEPRA has placed on record
(see backend/app/data/nepra_cases.py for the honesty note).  Load the actual
Complaints Resolution Committee decisions against LESCO into `NEPRA_CASES` and
the same script prints the number we report to the judges.  Nothing else changes.
"""

from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "backend"))

from app.data.nepra_cases import NEPRA_CASES  # noqa: E402
from app.rules.engine import audit  # noqa: E402
from app.schemas import CheckStatus  # noqa: E402


def main() -> int:
    print("=" * 96)
    print("BillSahi — agreement with NEPRA's findings")
    print("=" * 96)
    agreed = 0
    rows = []
    for case in NEPRA_CASES:
        report = audit(case.bill)
        flagged = {c.id for c in report.checks if c.status == CheckStatus.FAIL}
        if case.expect_no_violation:
            ok = not flagged
            expected_text = "(none — control case)"
        else:
            ok = set(case.expected_violations).issubset(flagged)
            expected_text = ", ".join(case.expected_violations)
        agreed += 1 if ok else 0
        rows.append((case, report, flagged, ok, expected_text))

    for case, report, flagged, ok, expected_text in rows:
        mark = "AGREE " if ok else "MISS  "
        print(f"\n[{mark}] {case.case_id}  {case.title}")
        print(f"          NEPRA found : {case.nepra_finding[:150]}...")
        print(f"          source      : {case.source}")
        print(f"          expected    : {expected_text}")
        print(f"          BillSahi    : {', '.join(sorted(flagged)) or '(no violation flagged)'}")
        print(f"          overcharge  : Rs {report.overcharge.total_pkr:,.0f}")

    total = len(NEPRA_CASES)
    rate = 100.0 * agreed / total if total else 0.0
    print("\n" + "=" * 96)
    print(f"BillSahi flagged the same violation NEPRA found in {agreed} of {total} cases — {rate:.0f}% agreement.")
    print("=" * 96)
    print(
        "\nRead this honestly:\n"
        "  * these cases are reconstructed from NEPRA's published findings, so a high score here shows the\n"
        "    engine implements the rules correctly — it is NOT yet independent validation;\n"
        "  * the number to quote to judges comes from the 10–15 actual CRC decisions against LESCO that the\n"
        "    team collects, loaded into backend/app/data/nepra_cases.py in the same shape;\n"
        "  * report the number you get, whatever it is. That is the whole point of measuring it."
    )
    return 0 if agreed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())

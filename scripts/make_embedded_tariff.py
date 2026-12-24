#!/usr/bin/env python3
"""Embeds the tariff JSON as a Python module.

    python scripts/make_embedded_tariff.py

Why: Vercel's Python bundler traces *imports*, not data files. If the dated
tariff JSON is not explicitly included, a deployed function can start up and then
fail the moment it tries to price a bill. A generated Python module is always
bundled, so the tariff configuration can never go missing in a deployment.

Run this whenever the tariff JSON changes. backend/tests/test_money.py fails if
the two ever drift apart.
"""
import json, pathlib

root = pathlib.Path(__file__).resolve().parent.parent
tariff_dir = root / "backend" / "app" / "tariff"
out = tariff_dir / "_embedded.py"

chunks = {}
for path in sorted(tariff_dir.glob("*.json")):
    chunks[path.name] = json.loads(path.read_text(encoding="utf-8"))

body = ['"""GENERATED FILE — do not edit by hand.',
        '',
        'Run `python scripts/make_embedded_tariff.py` after changing any tariff JSON.',
        'It exists so the tariff configuration survives deployment to a serverless host,',
        'where data files are not bundled unless something imports them.',
        '"""',
        '',
        'EMBEDDED_TARIFFS = ' + repr(chunks),
        '']
out.write_text("\n".join(body), encoding="utf-8")
print(f"  wrote {out.relative_to(root)}  ({out.stat().st_size:,} bytes, {len(chunks)} tariff config(s))")

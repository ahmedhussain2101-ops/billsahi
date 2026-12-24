#!/usr/bin/env python3
"""Copies the frontend into public/, which is what Vercel serves from its CDN.

    python scripts/sync_public.py

frontend/ stays the source of truth; run this after changing it and before you deploy.
"""
import pathlib, shutil
root = pathlib.Path(__file__).resolve().parent.parent
public = root / "public"
public.mkdir(exist_ok=True)
for name in ("index.html", "app.js", "styles.css"):
    shutil.copy2(root / "frontend" / name, public / name)
    print(f"  public/{name}")
print("frontend/ -> public/ in sync")

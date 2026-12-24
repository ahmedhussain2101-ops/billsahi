"""Vercel entry point.

Vercel's Python runtime looks for an ASGI application called `app`.  This file
exposes the same FastAPI application that runs locally, with one defensive
adjustment.

Depending on how the platform resolves a rewrite, a request may arrive with the
destination path (`/api/index/api/health`) rather than the path the browser asked
for (`/api/health`).  The wrapper below restores the original path in either case,
so routing works whichever behaviour applies.  If Vercel supplies the original
path in a header, that is preferred; otherwise the rewrite prefix is stripped.
"""

from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.main import app as _fastapi_app  # noqa: E402  (path set above)

REWRITE_PREFIXES = ("/api/index.py", "/api/index")
ORIGINAL_PATH_HEADERS = ("x-vercel-original-path", "x-forwarded-uri", "x-original-uri")


def _headers(scope) -> dict[str, str]:
    out: dict[str, str] = {}
    for item in scope.get("headers") or []:
        try:
            key, value = item
            out[key.decode("latin-1").lower()] = value.decode("latin-1")
        except Exception:
            continue
    return out


def _restore_path(scope):
    path = scope.get("path") or "/"
    headers = _headers(scope)

    candidate = None
    for name in ORIGINAL_PATH_HEADERS:
        value = headers.get(name)
        if value and value.startswith("/"):
            candidate = value.split("?")[0]
            break

    if candidate is None:
        for prefix in REWRITE_PREFIXES:
            if path == prefix or path.startswith(prefix + "/"):
                candidate = path[len(prefix):] or "/"
                break

    if candidate and candidate != path:
        scope = dict(scope)
        scope["path"] = candidate
        if "raw_path" in scope:
            scope["raw_path"] = candidate.encode("utf-8")
    return scope


async def app(scope, receive, send):
    if scope.get("type") in ("http", "websocket"):
        scope = _restore_path(scope)
    await _fastapi_app(scope, receive, send)

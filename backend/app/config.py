"""Application settings.  Everything is environment-driven, nothing is secret."""

from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"
STATIC_DIR = Path(__file__).resolve().parent / "static"

APP_NAME = "BillSahi"
ENGINE_VERSION = "1.0.0"
MAX_UPLOAD_BYTES = 12 * 1024 * 1024
ALLOW_ORIGINS = os.getenv("BILLSAHI_CORS", "*").split(",")

# Nothing about a bill is ever written to disk or logged.
STORE_BILLS = False
LOG_REQUEST_BODIES = False

"""Entrypoint ASGI do FastAPI para deploy na Vercel (Futebol em Dados)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

if os.environ.get("VERCEL"):
    os.environ["HOME"] = "/tmp"

ROOT = Path(__file__).resolve().parents[1]
WEB_DIR = ROOT / "web_app"

for p in (str(WEB_DIR), str(ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

from app import app  # noqa: E402, F401

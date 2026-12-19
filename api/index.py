"""Vercel serverless entrypoint exposing the FastAPI app as `app`.

The Vercel Python runtime imports this file and serves the ASGI app it exports.
The backend package and repo assets (frontend/index.html, demo caches) are
pulled into the function bundle via vercel.json includeFiles patterns, so
config.py's ROOT_DIR resolution keeps working unchanged.
"""

from __future__ import annotations

import pathlib
import sys

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "backend"))

from app.main import app  # noqa: E402

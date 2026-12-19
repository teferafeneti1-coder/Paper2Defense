"""Configuration loaded from environment + backend/.env (values are never logged)."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BACKEND_DIR.parent

# Real secrets live in backend/.env; only key NAMES are ever inspected programmatically.
load_dotenv(BACKEND_DIR / ".env")

SCHOLARXIV_BASE_URL = os.getenv("SCHOLARXIV_BASE_URL", "https://scholarxiv.com").rstrip("/")
SCHOLARXIV_API_KEY = os.getenv("SCHOLARXIV_API_KEY", "")

# Optional LLM enrichment for /api/pipelines (OpenAI-compatible endpoint).
LLM_BASE_URL = os.getenv("P2D_LLM_BASE_URL", "").rstrip("/")
LLM_API_KEY = os.getenv("P2D_LLM_API_KEY", "")
LLM_MODEL = os.getenv("P2D_LLM_MODEL", "")

DEMO_CACHE_DIR = ROOT_DIR / "data" / "demo_cache"
FRONTEND_INDEX = ROOT_DIR / "frontend" / "index.html"

MAX_RESULTS_CAP = 20
FULL_TEXT_PROBE_LIMIT = 3  # live-mode full-text checks per search (Free-plan friendly)
RATE_LIMIT_MAX_RETRIES = 3
RATE_LIMIT_SLEEP_CAP_SECONDS = 20.0

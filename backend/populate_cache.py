"""Populate data/demo_cache with real ScholarXIV papers for the three showcase topics.

Usage (from repo root):
    .venv/bin/python backend/populate_cache.py            # all topics
    .venv/bin/python backend/populate_cache.py prompt_injection_llm supply_chain_sbom

Only key NAMES are read from backend/.env; secret values are never printed.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

import httpx
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parent))

from app import config  # noqa: E402  (path set above)
from app.demo_cache import DEMO_TOPICS  # noqa: E402

load_dotenv(Path(__file__).resolve().parent / ".env")

PER_TOPIC_LIMIT = 10
MAX_PAGES = 2
MAX_RETRIES = 4
SLEEP_CAP = 30.0


def _retry_after(response: httpx.Response, attempt: int) -> float:
    raw = response.headers.get("Retry-After")
    try:
        value = float(raw)
    except (TypeError, ValueError):
        value = 1.0 * (2 ** attempt)
    return max(0.0, min(value, SLEEP_CAP))


def fetch_topic(client: httpx.Client, topic_id: str) -> Dict[str, Any]:
    spec = DEMO_TOPICS[topic_id]
    collected: List[Dict[str, Any]] = []
    pagination: Dict[str, Any] = {}
    page = None
    for _ in range(MAX_PAGES):
        params: Dict[str, Any] = {"q": spec["query"], "limit": PER_TOPIC_LIMIT}
        if page is not None:
            params["page"] = page
        for attempt in range(MAX_RETRIES + 1):
            response = client.get("/api/v1/papers/search", params=params)
            if response.status_code != 429:
                break
            time.sleep(_retry_after(response, attempt))
        else:
            raise RuntimeError(f"{topic_id}: ScholarXIV kept returning 429")
        if response.status_code != 200:
            raise RuntimeError(
                f"{topic_id}: ScholarXIV search HTTP {response.status_code}"
            )
        payload = response.json()
        batch = payload.get("data") or []
        collected.extend(p for p in batch if isinstance(p, dict))
        pagination = payload.get("pagination") or {}
        if not pagination.get("hasMore") or pagination.get("nextPage") is None:
            break
        page = int(pagination["nextPage"])
    return {"data": collected[:PER_TOPIC_LIMIT], "pagination": pagination}


def main(argv: List[str]) -> int:
    topic_ids = argv or list(DEMO_TOPICS)
    unknown = [t for t in topic_ids if t not in DEMO_TOPICS]
    if unknown:
        print(f"unknown topics: {', '.join(unknown)}")
        return 2
    if not config.SCHOLARXIV_API_KEY:
        print("SCHOLARXIV_API_KEY missing in environment/backend/.env")
        return 2

    headers = {
        "Accept": "application/json",
        "Authorization": f"Bearer {config.SCHOLARXIV_API_KEY}",
    }
    failures = 0
    with httpx.Client(
        base_url=config.SCHOLARXIV_BASE_URL, headers=headers, timeout=30.0
    ) as client:
        for topic_id in topic_ids:
            try:
                payload = fetch_topic(client, topic_id)
            except Exception as exc:  # noqa: BLE001 - report and continue with others
                failures += 1
                print(f"[{topic_id}] FAILED: {exc}")
                continue
            target = config.DEMO_CACHE_DIR / f"{topic_id}.json"
            config.DEMO_CACHE_DIR.mkdir(parents=True, exist_ok=True)
            snapshot = {
                "topic_id": topic_id,
                "query": DEMO_TOPICS[topic_id]["query"],
                "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "source": "scholarxiv-live",
                **payload,
            }
            target.write_text(json.dumps(snapshot, indent=2), encoding="utf-8")
            print(f"[{topic_id}] cached {len(payload['data'])} papers -> {target}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

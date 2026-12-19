"""Cached demo topics backed by data/demo_cache JSON snapshots (ScholarXIV raw shape)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from . import config

# topic_id -> (cache filename candidates, canonical search query, keyword matchers)
DEMO_TOPICS: Dict[str, Dict[str, Any]] = {
    "prompt_injection_llm": {
        "files": ["prompt_injection_llm.json", "prompt_injection.json"],
        "query": "prompt injection LLM agent defense",
        "keywords": ["prompt injection", "injection", "llm", "agent", "language model"],
    },
    "supply_chain_sbom": {
        "files": ["supply_chain_sbom.json"],
        "query": "software supply chain security SBOM attestation",
        "keywords": ["supply chain", "sbom", "dependency", "attestation", "slsa", "provenance"],
    },
    "ransomware_edr_evasion": {
        "files": ["ransomware_edr_evasion.json"],
        "query": "ransomware EDR evasion detection endpoint defense",
        "keywords": ["ransomware", "edr", "evasion", "endpoint", "telemetry", "att&ck"],
    },
}


def _cache_path(filename: str) -> Path:
    return config.DEMO_CACHE_DIR / filename


def load_cache_payload(topic_id: str) -> Optional[Dict[str, Any]]:
    """Return the cached ScholarXIV-style payload for a topic, or None when absent."""
    spec = DEMO_TOPICS.get(topic_id)
    candidates: Iterable[str] = spec["files"] if spec else [f"{topic_id}.json"]
    for filename in candidates:
        path = _cache_path(filename)
        if not path.is_file():
            continue
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(payload, dict) and isinstance(payload.get("data"), list):
            return payload
    return None


def cached_papers(payload: Dict[str, Any]) -> List[Dict[str, Any]]:
    return [p for p in (payload.get("data") or []) if isinstance(p, dict)]


def all_cache_files() -> List[Path]:
    if not config.DEMO_CACHE_DIR.is_dir():
        return []
    return sorted(config.DEMO_CACHE_DIR.glob("*.json"))


def iter_cache_papers() -> Iterable[Dict[str, Any]]:
    """Yield every raw cached paper across all demo cache files (citation resolution aid)."""
    for path in all_cache_files():
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(payload, dict):
            yield from cached_papers(payload)


def topic_for_query(query: str) -> str:
    """Pick the demo topic whose keywords best overlap the user query."""
    text = (query or "").lower()
    best_topic, best_score = "prompt_injection_llm", 0
    for topic_id, spec in DEMO_TOPICS.items():
        score = sum(1 for kw in spec["keywords"] if kw in text)
        if score > best_score and load_cache_payload(topic_id) is not None:
            best_topic, best_score = topic_id, score
    return best_topic

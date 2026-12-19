"""In-memory paper metadata store used to resolve paperIds for citation export."""

from __future__ import annotations

import re
import threading
from typing import Dict, Iterable, List, Optional

from . import demo_cache

_LOCK = threading.Lock()
_PAPERS: List[Dict[str, object]] = []


def _identifiers(raw: Dict[str, object]) -> List[str]:
    keys = ("extractedID", "baseArxivID", "externalID", "id", "paperId", "url", "absLink")
    values = []
    for key in keys:
        value = raw.get(key)
        if isinstance(value, str) and value:
            values.append(value)
    return values


def _keys_for(identifier: str) -> List[str]:
    text = identifier.strip().lower()
    if not text:
        return []
    keys = {text}
    if "/" in text:  # URL forms like https://arxiv.org/abs/2403.04957v1
        tail = text.rsplit("/", 1)[-1]
        if tail:
            keys.add(tail)
            text = tail
    if text.startswith("arxiv:"):  # externalID form arxiv:2403.04957v1
        text = text[len("arxiv:"):]
        keys.add(text)
    keys.add(re.split(r"v\d+$", text)[0])  # base id without version suffix
    keys.discard("")
    return sorted(keys)


def register(raw_papers: Iterable[Dict[str, object]]) -> None:
    with _LOCK:
        _PAPERS.extend(dict(p) for p in raw_papers)


def resolve(paper_id: str) -> Optional[Dict[str, object]]:
    """Find a raw paper by any identifier form (versioned, base, URL, external id)."""
    if not paper_id:
        return None
    wanted = set(_keys_for(paper_id))
    with _LOCK:
        snapshot = list(_PAPERS)
    candidates = snapshot + list(demo_cache.iter_cache_papers())
    for raw in candidates:
        for identifier in _identifiers(raw):
            if wanted & set(_keys_for(identifier)):
                return raw
    return None

"""In-memory transparency log capturing every ScholarXIV call, tool hook and fallback."""

from __future__ import annotations

from datetime import datetime, timezone
from threading import Lock
from typing import Dict, List


class TransparencyLog:
    def __init__(self, cap: int = 500) -> None:
        self._entries: List[Dict[str, object]] = []
        self._lock = Lock()
        self._cap = cap

    def add(self, endpoint_or_tool: str, paper_ids, status: str) -> Dict[str, object]:
        entry = {
            "endpoint_or_tool": str(endpoint_or_tool),
            "paper_ids_returned": [str(p) for p in (paper_ids or [])],
            "status": str(status),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        with self._lock:
            self._entries.append(entry)
            if len(self._entries) > self._cap:
                self._entries = self._entries[-self._cap :]
        return entry

    def entries(self) -> List[Dict[str, object]]:
        with self._lock:
            return [dict(e) for e in self._entries]


TRANSPARENCY_LOG = TransparencyLog()

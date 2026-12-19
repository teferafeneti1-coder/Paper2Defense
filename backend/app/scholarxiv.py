"""Async ScholarXIV API client.

Verified Free-plan contract:
  GET {SCHOLARXIV_BASE_URL}/api/v1/papers/search?q=<query>&limit=<n>
  -> 200 { "data": [...papers...], "pagination": {page, limit, hasMore, nextPage} }
  GET {SCHOLARXIV_BASE_URL}/api/v1/papers/<paper_id>  (may 403 on plan-tier full-text limits)

429 responses honor Retry-After with exponential backoff; 403 full-text responses are
surfaced to callers so they can fall back to metadata + abstract.
"""

from __future__ import annotations

import asyncio
from typing import Any, Dict, List, Optional

import httpx

from . import config


class ScholarxivError(Exception):
    def __init__(self, status: int, message: str = "") -> None:
        super().__init__(message or f"ScholarXIV HTTP {status}")
        self.status = status


class ScholarxivForbidden(ScholarxivError):
    """403: plan-tier / full-text limit -> caller falls back to metadata + abstract."""

    def __init__(self, message: str = "403 full-text limit") -> None:
        super().__init__(403, message)


class ScholarxivRateLimited(ScholarxivError):
    """429 persisted beyond the Retry-After backoff budget."""

    def __init__(self, message: str = "429 rate limited after retries") -> None:
        super().__init__(429, message)


def _retry_after_seconds(response: httpx.Response, attempt: int) -> float:
    raw = response.headers.get("Retry-After")
    try:
        value = float(raw)
    except (TypeError, ValueError):
        value = 0.5 * (2 ** attempt)  # exponential backoff fallback
    return max(0.0, min(value, config.RATE_LIMIT_SLEEP_CAP_SECONDS))


class ScholarxivClient:
    def __init__(
        self,
        base_url: Optional[str] = None,
        api_key: Optional[str] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> None:
        self.base_url = (base_url or config.SCHOLARXIV_BASE_URL).rstrip("/")
        self.api_key = api_key if api_key is not None else config.SCHOLARXIV_API_KEY
        headers = {"Accept": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            headers=headers,
            timeout=20.0,
            transport=transport,  # type: ignore[arg-type]
        )

    async def aclose(self) -> None:
        await self._client.aclose()

    async def _send(self, request: httpx.Request) -> httpx.Response:
        last_response: Optional[httpx.Response] = None
        for attempt in range(config.RATE_LIMIT_MAX_RETRIES + 1):
            response = await self._client.send(request)
            if response.status_code != 429:
                return response
            last_response = response
            delay = _retry_after_seconds(response, attempt)
            await asyncio.sleep(delay)
        assert last_response is not None
        raise ScholarxivRateLimited()

    @staticmethod
    def _data(response: httpx.Response) -> Dict[str, Any]:
        try:
            payload = response.json()
        except ValueError as exc:
            raise ScholarxivError(response.status_code, "invalid JSON from ScholarXIV") from exc
        if not isinstance(payload, dict):
            raise ScholarxivError(response.status_code, "unexpected ScholarXIV payload shape")
        return payload

    async def search(self, query: str, limit: int) -> Dict[str, Any]:
        """Return the raw ScholarXIV search payload, following pagination when short."""
        collected: List[Dict[str, Any]] = []
        pagination: Dict[str, Any] = {}
        page: Optional[int] = None
        pages = 0
        while True:
            params: Dict[str, Any] = {"q": query, "limit": limit}
            if page is not None:
                params["page"] = page
            request = self._client.build_request("GET", "/api/v1/papers/search", params=params)
            response = await self._send(request)
            if response.status_code != 200:
                raise ScholarxivError(response.status_code, "ScholarXIV search failed")
            payload = self._data(response)
            batch = payload.get("data") or []
            if isinstance(batch, list):
                collected.extend(p for p in batch if isinstance(p, dict))
            pagination = payload.get("pagination") or pagination
            pages += 1
            has_more = bool(pagination.get("hasMore"))
            next_page = pagination.get("nextPage")
            if (
                not has_more
                or next_page is None
                or len(collected) >= limit
                or pages >= 3
            ):
                break
            page = int(next_page)
        return {"data": collected[:limit], "pagination": pagination}

    async def get_paper(self, paper_id: str) -> Dict[str, Any]:
        """Fetch a single paper (full-text tier). Raises ScholarxivForbidden on 403."""
        request = self._client.build_request("GET", f"/api/v1/papers/{paper_id}")
        response = await self._send(request)
        if response.status_code == 403:
            raise ScholarxivForbidden()
        if response.status_code != 200:
            raise ScholarxivError(response.status_code, "ScholarXIV paper lookup failed")
        payload = self._data(response)
        paper = payload.get("data", payload)
        if not isinstance(paper, dict):
            raise ScholarxivError(200, "unexpected ScholarXIV paper payload")
        return paper

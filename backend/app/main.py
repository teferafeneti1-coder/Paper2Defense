"""Paper2Defense FastAPI application.

Serves frontend/index.html at "/" and exposes the JSON API the frontend calls:
  POST /api/search               -> papers + defense brief
  GET  /api/demo-topics/{id}     -> cached demo snapshot as a search payload
  POST /api/citations            -> BibTeX/APA citation export
  POST /api/pipeline             -> paper-grounded attack/defense timeline (3D)
  GET  /api/logs                 -> transparency log
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any, Dict, List, Optional, Tuple

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse

from . import citations, config, demo_cache, llm, pipelines, scholarxiv, store, synthesis
from .audit import TRANSPARENCY_LOG
from .schemas import (
    CitationRequest,
    CitationResponse,
    DemoTopicResponse,
    LogEntry,
    LogsResponse,
    PipelineRequest,
    PipelineResponse,
    SearchRequest,
    SearchResponse,
)

_client: scholarxiv.ScholarxivClient | None = None


def live_enabled() -> bool:
    return bool(config.SCHOLARXIV_API_KEY)


async def scholarxiv_client() -> scholarxiv.ScholarxivClient:
    global _client
    if _client is None:
        _client = scholarxiv.ScholarxivClient()
    return _client


@asynccontextmanager
async def lifespan(_: FastAPI):
    TRANSPARENCY_LOG.add("GET / (startup)", [], "frontend served from workspace")
    yield
    global _client
    if _client is not None:
        await _client.aclose()
        _client = None


app = FastAPI(title="Paper2Defense", version="1.1.0", lifespan=lifespan)


def _paper_ids(papers: List[Dict[str, Any]]) -> List[str]:
    return [p["paperId"] for p in papers]


def _demo_papers(req: SearchRequest, topic_id: str, status: str) -> List[Dict[str, Any]]:
    payload = demo_cache.load_cache_payload(topic_id)
    if payload is None:
        TRANSPARENCY_LOG.add("tool:search_papers", [], "demo cache unavailable")
        raise HTTPException(
            status_code=503,
            detail="demo cache not populated; run backend/populate_cache.py",
        )
    raw_papers = demo_cache.cached_papers(payload)
    store.register(raw_papers)
    papers = [
        synthesis.normalize_paper(raw, full_text_available=False) for raw in raw_papers
    ]  # cached demo mode is metadata + abstract by definition (offline snapshots)
    synthesis.sort_papers(papers, req.sortBy, req.sortOrder)
    papers = papers[: req.maxResults]
    TRANSPARENCY_LOG.add("tool:search_papers", _paper_ids(papers), status)
    return papers


async def _collect_papers(req: SearchRequest) -> Tuple[List[Dict[str, Any]], str, str]:
    """Shared retrieval path for search and pipeline endpoints.

    Returns (papers, sourceMode, topic_id). Live failures degrade to the cached
    demo snapshot so the pipeline feature also works offline.
    """
    topic_id = synthesis.demo_topic_for_query(req.searchFilterString)
    if req.demoMode or not live_enabled():
        status = (
            "demo_mode requested: cached ScholarXIV snapshot"
            if req.demoMode
            else "live unavailable: fell back to cached demo snapshot"
        )
        return _demo_papers(req, topic_id, status), "demo", topic_id

    client = await scholarxiv_client()
    try:
        payload = await client.search(req.searchFilterString, req.maxResults)
    except scholarxiv.ScholarxivRateLimited:
        TRANSPARENCY_LOG.add("GET /api/v1/papers/search", [], "429 retry budget exhausted")
        TRANSPARENCY_LOG.add(
            "fallback:demo_cache", [], "live source rate limited: cached snapshot served"
        )
        return _demo_papers(req, topic_id, "fallback: cached demo snapshot"), "demo", topic_id
    except (scholarxiv.ScholarxivError, httpx.HTTPError) as exc:
        detail = getattr(exc, "status", "network error")
        TRANSPARENCY_LOG.add(
            "GET /api/v1/papers/search", [], f"live error {detail}: demo fallback"
        )
        TRANSPARENCY_LOG.add(
            "fallback:demo_cache", [], "live source unavailable: cached snapshot served"
        )
        return _demo_papers(req, topic_id, "fallback: cached demo snapshot"), "demo", topic_id

    raw_papers = [p for p in (payload.get("data") or []) if isinstance(p, dict)]
    store.register(raw_papers)
    papers = [
        synthesis.normalize_paper(raw, full_text_available=True) for raw in raw_papers
    ]
    # Probe full-text tier for a few papers: 403 (plan-tier limits) means abstract fallback.
    for paper in papers[: config.FULL_TEXT_PROBE_LIMIT]:
        try:
            await client.get_paper(paper["paperId"])
            TRANSPARENCY_LOG.add(
                f"GET /api/v1/papers/{paper['paperId']}", [paper["paperId"]], "200 full text"
            )
        except scholarxiv.ScholarxivForbidden:
            paper["fullTextFallback"] = True
            TRANSPARENCY_LOG.add(
                f"GET /api/v1/papers/{paper['paperId']}",
                [paper["paperId"]],
                "403 fallback: metadata + abstract",
            )
        except (scholarxiv.ScholarxivError, httpx.HTTPError) as exc:
            detail = getattr(exc, "status", "network error")
            paper["fullTextFallback"] = True
            TRANSPARENCY_LOG.add(
                f"GET /api/v1/papers/{paper['paperId']}",
                [paper["paperId"]],
                f"{detail} fallback: metadata + abstract",
            )
    synthesis.sort_papers(papers, req.sortBy, req.sortOrder)
    papers = papers[: req.maxResults]
    TRANSPARENCY_LOG.add(
        "GET /api/v1/papers/search", _paper_ids(papers), "200 live ScholarXIV"
    )
    return papers, "live", topic_id


@app.get("/", response_class=FileResponse)
async def root() -> FileResponse:
    if not config.FRONTEND_INDEX.is_file():
        return JSONResponse(status_code=503, content={"detail": "frontend/index.html not found"})
    return FileResponse(config.FRONTEND_INDEX, media_type="text/html")


@app.post("/api/search", response_model=SearchResponse)
async def api_search(req: SearchRequest) -> SearchResponse:
    papers, source_mode, topic_id = await _collect_papers(req)
    brief = synthesis.build_defense_brief(topic_id, papers)
    synthesis_mode = "template"
    if llm.llm_enabled():
        enriched = await llm.enrich_brief(
            req.searchFilterString, papers, brief, req.synthesisModel
        )
        if enriched is not None:
            brief = enriched
            synthesis_mode = "llm"
            TRANSPARENCY_LOG.add(
                "tool:synthesize_brief", _paper_ids(papers),
                f"llm brief grounded in retrieved papers (model {req.synthesisModel or config.LLM_MODEL})",
            )
        else:
            TRANSPARENCY_LOG.add(
                "tool:synthesize_brief", [], "llm unavailable: template brief served"
            )
    return SearchResponse(
        sourceMode=source_mode, synthesis=synthesis_mode,
        defenseBrief=brief, papers=papers
    )


@app.get("/api/demo-topics/{topic_id}", response_model=DemoTopicResponse)
async def api_demo_topic(topic_id: str) -> DemoTopicResponse:
    if topic_id not in demo_cache.DEMO_TOPICS:
        raise HTTPException(status_code=404, detail="unknown demo topic")
    payload = demo_cache.load_cache_payload(topic_id)
    if payload is None:
        TRANSPARENCY_LOG.add(
            f"GET /api/demo-topics/{topic_id}", [], "cache miss: run populate_cache.py"
        )
        raise HTTPException(
            status_code=404,
            detail=f"no cached snapshot for {topic_id}; run backend/populate_cache.py",
        )
    spec = demo_cache.DEMO_TOPICS[topic_id]
    req = SearchRequest(
        searchFilterString=spec["query"], maxResults=config.MAX_RESULTS_CAP
    )
    papers = _demo_papers(req, topic_id, f"demo topic cache hit: {topic_id}")
    response = SearchResponse(
        sourceMode="demo",
        defenseBrief=synthesis.build_defense_brief(topic_id, papers),
        papers=papers,
    )
    return DemoTopicResponse(
        sourceMode=response.sourceMode,
        defenseBrief=response.defenseBrief,
        papers=response.papers,
        query=spec["query"],
    )


@app.post("/api/pipeline", response_model=PipelineResponse)
async def api_pipeline(req: PipelineRequest) -> PipelineResponse:
    search_req = SearchRequest(
        searchFilterString=req.searchFilterString or "cybersecurity threat",
        maxResults=config.MAX_RESULTS_CAP,
    )
    if req.demoMode:
        search_req.demoMode = True
    papers, source_mode, _topic = await _collect_papers(search_req)
    query = search_req.searchFilterString
    model = req.synthesisModel or (config.LLM_MODEL if llm.llm_enabled() else None)
    pipeline = None
    synthesis_mode = "template"
    if llm.llm_enabled():
        pipeline = await llm.generate_pipeline(query, papers, model)
        if pipeline is not None:
            synthesis_mode = "llm"
    if pipeline is None:
        pipeline = pipelines.build_pipeline_with_scene(query, papers)
    elif "scene" not in pipeline:
        pipeline["scene"] = pipelines.build_scene(pipeline, papers)
    status = (
        f"llm pipeline grounded in retrieved papers (model {model})"
        if synthesis_mode == "llm"
        else "template pipeline grounded in cached/retrieved papers"
    )
    TRANSPARENCY_LOG.add(
        "tool:solve_pipeline",
        [c for s in pipeline["attackStages"] + pipeline["defenseStages"] for c in s.get("citations", [])],
        status,
    )
    return PipelineResponse(
        family=pipeline["family"],
        title=pipeline["title"],
        sourceMode=source_mode,
        synthesis=synthesis_mode,
        attackStages=pipeline["attackStages"],
        defenseStages=pipeline["defenseStages"],
        scene=pipeline.get("scene"),
    )


@app.post("/api/citations", response_model=CitationResponse)
async def api_citations(req: CitationRequest) -> CitationResponse:
    citation = citations.build_citation(req.paperIds, req.format)
    resolved = [pid for pid in req.paperIds if store.resolve(pid) is not None]
    status = (
        f"{req.format} generated ({'demo' if req.demoMode else 'live'} metadata)"
        if resolved
        else f"{req.format} unresolved paper ids"
    )
    TRANSPARENCY_LOG.add("tool:export_citation", resolved or req.paperIds, status)
    return CitationResponse(citation=citation)


@app.get("/api/logs", response_model=LogsResponse)
async def api_logs() -> LogsResponse:
    return LogsResponse(logs=[LogEntry(**e) for e in TRANSPARENCY_LOG.entries()])

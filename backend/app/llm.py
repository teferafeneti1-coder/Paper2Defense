"""Optional LLM synthesis for case pipelines and defense briefs.

Enabled only when P2D_LLM_BASE_URL, P2D_LLM_API_KEY and P2D_LLM_MODEL are set
(any OpenAI-compatible /chat/completions endpoint). The LLM generates the
stage structure itself; every citation it emits is validated against the
paper IDs actually retrieved for the query, and malformed output falls back
to the deterministic templates. Only paper titles/abstracts are sent; API
keys are never logged.
"""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional

import httpx

from . import config

_TIMEOUT = 45.0
# Injectable transport so unit tests can mock the LLM endpoint without network.
_TRANSPORT: Optional[httpx.BaseTransport] = None


def llm_enabled() -> bool:
    return bool(config.LLM_BASE_URL and config.LLM_API_KEY and config.LLM_MODEL)


async def _chat(messages: List[Dict[str, str]], model: Optional[str] = None) -> str:
    client = httpx.AsyncClient(
        base_url=config.LLM_BASE_URL,
        headers={"Authorization": f"Bearer {config.LLM_API_KEY}"},
        timeout=_TIMEOUT,
        transport=_TRANSPORT,  # type: ignore[arg-type]
    )
    try:
        response = await client.post(
            "/chat/completions",
            json={
                "model": model or config.LLM_MODEL,
                "messages": messages,
                "temperature": 0.4,
            },
        )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"]
    finally:
        await client.aclose()


def _json_block(content: str) -> Optional[Dict[str, Any]]:
    match = re.search(r"\{.*\}", content, re.DOTALL)
    if not match:
        return None
    try:
        parsed = json.loads(match.group(0))
    except ValueError:
        return None
    return parsed if isinstance(parsed, dict) else None


def _evidence(papers: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return [
        {
            "paperId": p.get("paperId"),
            "title": p.get("title"),
            "year": p.get("year"),
            "abstract": (p.get("abstract") or "")[:600],
        }
        for p in papers[:10]
    ]


def _allowed_ids(papers: List[Dict[str, Any]]) -> set:
    ids = set()
    for paper in papers:
        raw = paper.get("_raw") or {}
        for value in (
            paper.get("paperId"),
            raw.get("extractedID"),
            raw.get("baseArxivID"),
        ):
            if isinstance(value, str) and value:
                ids.add(value)
                ids.add(value.rsplit("v", 1)[0] if value[-1:].isdigit() else value)
    return ids


def _filter_citations(citations: Any, papers: List[Dict[str, Any]],
                      ordinal: int) -> List[str]:
    allowed = _allowed_ids(papers)
    canonical = {}
    for paper in papers:
        paper_id = paper.get("paperId")
        raw = paper.get("_raw") or {}
        if isinstance(paper_id, str) and paper_id:
            for value in (paper_id, raw.get("extractedID"), raw.get("baseArxivID")):
                if isinstance(value, str) and value:
                    canonical[value] = paper_id
    picked: List[str] = []
    if isinstance(citations, list):
        for value in citations:
            if not isinstance(value, str):
                continue
            if value in allowed or value.rsplit("v", 1)[0] in allowed:
                resolved = canonical.get(value, value)
                if resolved not in picked:
                    picked.append(resolved)
    if not picked and papers:
        fallback = papers[ordinal % len(papers)].get("paperId")
        if fallback:
            picked = [fallback]
    return picked[:3]


def _clean_text(value: Any, fallback: str) -> str:
    if isinstance(value, str) and value.strip():
        return value.strip()[:800]
    return fallback


_PIPELINE_SYSTEM = (
    "You are a senior cybersecurity defense engineer building a case timeline "
    "from peer-reviewed evidence. Given a case query and retrieved papers, "
    "invent a PROBLEM-SPECIFIC attack chain of 4 to 7 stages and an equal-length "
    "defense chain mirroring it stage-by-stage, then author a 3D scene layout "
    "for the timeline. Respond with STRICT JSON only: "
    '{"family":"short_slug","title":"Attack & Defense Timeline — <case>",'
    '"attackStages":[{"name":"","tactic":"ATT&CK tactic (technique ID)",'
    '"description":"one concrete sentence","citations":["paperId"]}],'
    '"defenseStages":[{"name":"","action":"preventive action",'
    '"detection":"detection/telemetry watchpoint","citations":["paperId"]}],'
    '"scene":{"title":"","nodes":[{"id":"","label":"","role":'
    '"core|attack|defense|paper","shape":"sphere|octahedron|box",'
    '"position":[x,y,z],"scale":1.0,"infoTitle":"","infoText":"",'
    '"paperId":"","citations":["paperId"]}],'
    '"edges":[{"source":"","target":""}],"flow":["attack node ids in order"]}}. '
    "Stage and scene citations MUST use only the provided paperIds. Lay the "
    "attack chain left-to-right along y=0, defenses above their stage node, "
    "paper-evidence nodes below; keep every |x|,|y|,|z| below 30; flow lists "
    "the attack node ids in execution order."
)


def _sanitize_scene(raw_scene: Any, papers: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if not isinstance(raw_scene, dict):
        return None
    allowed = _allowed_ids(papers)
    nodes_raw = [n for n in (raw_scene.get("nodes") or []) if isinstance(n, dict)]
    if len(nodes_raw) < 3 or len(nodes_raw) > 40:
        return None
    roles = {"core", "attack", "defense", "paper", "telemetry"}
    shapes = {"sphere", "octahedron", "box"}
    nodes, seen_ids = [], set()
    for index, node in enumerate(nodes_raw):
        node_id = _clean_text(node.get("id"), f"n{index + 1}")
        if node_id in seen_ids:
            continue
        seen_ids.add(node_id)
        position_raw = node.get("position")
        position = [0.0, 0.0, 0.0]
        if isinstance(position_raw, list):
            for axis in range(3):
                try:
                    value = float(position_raw[axis])
                except (TypeError, ValueError, IndexError):
                    value = 0.0
                position[axis] = max(-30.0, min(30.0, value))
        try:
            scale = max(0.2, min(3.0, float(node.get("scale") or 1.0)))
        except (TypeError, ValueError):
            scale = 1.0
        role = str(node.get("role") or "core")
        shape = str(node.get("shape") or "sphere")
        paper_id = node.get("paperId") if isinstance(node.get("paperId"), str) else None
        if paper_id and paper_id not in allowed and paper_id.rsplit("v", 1)[0] not in allowed:
            paper_id = None
        nodes.append({
            "id": node_id,
            "label": _clean_text(node.get("label"), node_id),
            "role": role if role in roles else "core",
            "shape": shape if shape in shapes else "sphere",
            "position": position,
            "scale": scale,
            "clickable": node.get("clickable") is not False and role != "core",
            "infoTitle": _clean_text(node.get("infoTitle"), _clean_text(node.get("label"), node_id)),
            "infoText": _clean_text(node.get("infoText"), ""),
            "paperId": paper_id,
            "citations": _filter_citations(node.get("citations"), papers, index),
        })
    edges = []
    for edge in (raw_scene.get("edges") or [])[:80]:
        if not isinstance(edge, dict):
            continue
        source, target = edge.get("source"), edge.get("target")
        if isinstance(source, str) and isinstance(target, str) \
                and source in seen_ids and target in seen_ids:
            edges.append({"source": source, "target": target})
    flow = [fid for fid in (raw_scene.get("flow") or [])
            if isinstance(fid, str) and fid in seen_ids]
    title = _clean_text(raw_scene.get("title"), "Attack & Defense Timeline — Case")
    if not edges and not flow:
        return None
    return {"title": title, "nodes": nodes, "edges": edges, "flow": flow}


async def generate_pipeline(query: str, papers: List[Dict[str, Any]],
                            model: Optional[str] = None) -> Optional[Dict[str, Any]]:
    if not llm_enabled() or not papers:
        return None
    try:
        content = await _chat(
            [
                {"role": "system", "content": _PIPELINE_SYSTEM},
                {"role": "user", "content": json.dumps(
                    {"query": query, "papers": _evidence(papers)}
                )},
            ],
            model,
        )
    except Exception:  # noqa: BLE001 - synthesis must never break the request
        return None
    raw = _json_block(content or "")
    if not raw:
        return None

    attack_raw = [s for s in (raw.get("attackStages") or []) if isinstance(s, dict)]
    defense_raw = [s for s in (raw.get("defenseStages") or []) if isinstance(s, dict)]
    attack_raw = attack_raw[:8]
    defense_raw = defense_raw[: len(attack_raw)]
    if len(attack_raw) < 3 or not defense_raw:
        return None

    attack_stages, defense_stages = [], []
    for index, stage in enumerate(attack_raw):
        attack_stages.append({
            "stageId": f"a{index + 1}",
            "name": _clean_text(stage.get("name"), f"Attack stage {index + 1}"),
            "tactic": _clean_text(stage.get("tactic"), "ATT&CK tactic"),
            "description": _clean_text(stage.get("description"), ""),
            "citations": _filter_citations(stage.get("citations"), papers, index),
        })
    for index, stage in enumerate(defense_raw):
        defense_stages.append({
            "stageId": f"d{index + 1}",
            "name": _clean_text(stage.get("name"), f"Defense stage {index + 1}"),
            "action": _clean_text(stage.get("action"), ""),
            "detection": _clean_text(stage.get("detection"), ""),
            "citations": _filter_citations(stage.get("citations"), papers, index),
        })
    pipeline = {
        "family": _clean_text(raw.get("family"), "llm_case"),
        "title": _clean_text(raw.get("title"), "Attack & Defense Timeline — Case"),
        "attackStages": attack_stages,
        "defenseStages": defense_stages,
    }
    scene = _sanitize_scene(raw.get("scene"), papers)
    if scene is not None:
        pipeline["scene"] = scene
    return pipeline


_BRIEF_SYSTEM = (
    "You are a cybersecurity defense strategist. Given a case query and "
    "retrieved papers, write a defense brief grounded ONLY in that evidence. "
    "Respond with STRICT JSON only: "
    "{\"title\":\"\",\"subtitle\":\"\",\"mitigations\":[\"3 to 4 bullets, each "
    "ending with an [arXiv:<paperId>] reference\"],\"telemetry\":[\"2 to 3 "
    "detection/telemetry bullets\"]}. Every [arXiv:...] reference MUST use a "
    "provided paperId."
)


def _scrub_refs(text: str, allowed: set) -> str:
    def replace(match: re.Match) -> str:
        inner = match.group(1).strip()
        base = inner.rsplit("v", 1)[0] if inner[-1:].isdigit() else inner
        return match.group(0) if (inner in allowed or base in allowed) else ""
    cleaned = re.sub(r"\[arXiv:([^\]\s]+)\]", replace, text)
    return re.sub(r"\s{2,}", " ", cleaned).strip()


async def enrich_brief(query: str, papers: List[Dict[str, Any]],
                       template: Dict[str, Any],
                       model: Optional[str] = None) -> Optional[Dict[str, Any]]:
    if not llm_enabled() or not papers:
        return None
    try:
        content = await _chat(
            [
                {"role": "system", "content": _BRIEF_SYSTEM},
                {"role": "user", "content": json.dumps(
                    {"query": query, "papers": _evidence(papers)}
                )},
            ],
            model,
        )
    except Exception:  # noqa: BLE001
        return None
    raw = _json_block(content or "")
    if not raw:
        return None

    allowed = _allowed_ids(papers)
    mitigations = [m for m in (raw.get("mitigations") or []) if isinstance(m, str) and m.strip()]
    telemetry = [t for t in (raw.get("telemetry") or []) if isinstance(t, str) and t.strip()]
    if len(papers) >= 3 and len(mitigations) < 2 or not telemetry:
        return None
    mitigations = [_scrub_refs(m, allowed) for m in mitigations[:4]]
    telemetry = [_scrub_refs(t, allowed) for t in telemetry[:3]]
    if not any(mitigations) or not any(telemetry):
        return None
    count = len(papers)
    return {
        "title": _clean_text(raw.get("title"), template.get("title", "")),
        "subtitle": _clean_text(
            raw.get("subtitle"),
            f"Grounded in {count} peer-reviewed papers • LLM synthesis",
        ),
        "mitigations": [m for m in mitigations if m],
        "telemetry": [t for t in telemetry if t],
    }

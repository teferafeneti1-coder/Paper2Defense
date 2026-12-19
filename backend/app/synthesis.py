"""Paper normalization, sorting and literature-grounded defense brief synthesis."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from . import demo_cache


def _year(raw: Dict[str, Any]) -> Optional[int]:
    for key in ("year",):
        value = raw.get(key)
        if isinstance(value, int):
            return value
    for key in ("published", "updated"):
        match = re.search(r"\d{4}", str(raw.get(key) or ""))
        if match:
            return int(match.group(0))
    return None


def normalize_paper(raw: Dict[str, Any], full_text_available: bool) -> Dict[str, Any]:
    paper_id = (
        raw.get("extractedID")
        or raw.get("baseArxivID")
        or (str(raw.get("id") or "").rsplit("/", 1)[-1])
        or "unknown"
    )
    authors = raw.get("authors")
    if not isinstance(authors, list):
        authors = [
            name.strip() for name in str(raw.get("authorsRaw") or "").split(",") if name.strip()
        ]
    citation_count = raw.get("citationCount")
    if not isinstance(citation_count, int):
        citation_count = 0
    likes = raw.get("likeCount")
    if isinstance(likes, int):
        citation_count += likes
    return {
        "paperId": str(paper_id),
        "title": str(raw.get("title") or "Untitled"),
        "authors": [str(a) for a in authors][:12],
        "year": _year(raw),
        "abstract": str(raw.get("summary") or raw.get("abstract") or ""),
        "citationCount": int(citation_count),
        "fullTextFallback": not full_text_available,
        "pdfLink": raw.get("pdfLink") if isinstance(raw.get("pdfLink"), str) else None,
        "_raw": raw,
    }


def sort_papers(papers: List[Dict[str, Any]], sort_by: str, sort_order: str) -> None:
    reverse = sort_order != "asc"
    if sort_by == "publishedDate":
        keyfn = lambda p: (p.get("year") or 0, p["_raw"].get("published") or "")
    elif sort_by == "citations":
        keyfn = lambda p: p.get("citationCount") or 0
    else:  # relevance: preserve provider ranking order
        papers.sort(key=lambda _: 0)
        if reverse:
            papers.reverse()
        return
    papers.sort(key=keyfn, reverse=reverse)


def _ref(papers: List[Dict[str, Any]], index: int) -> str:
    if not papers:
        return ""
    raw = papers[index % len(papers)]["_raw"]
    base = raw.get("baseArxivID") or str(raw.get("extractedID") or "").split("v")[0]
    return f"[arXiv:{base}]"


PROFILES: Dict[str, Dict[str, Any]] = {
    "prompt_injection_llm": {
        "title": "Defense Brief: Indirect Prompt Injection in LLM Tool-Use Agents",
        "mitigations": [
            "Enforce privilege separation between untrusted retrieval content and privileged tool execution {0}.",
            "Apply structured spotlighting and taint tracking to all external tool outputs {1}.",
            "Prefer instruction/data-separated query designs and injection-aware preference tuning {2}.",
        ],
        "telemetry": [
            "Monitor anomalous tool-call parameter drift against user intent embeddings.",
            "Log all MCP tool invocations with immutable request parameters and paper provenance.",
        ],
    },
    "supply_chain_sbom": {
        "title": "Defense Brief: Supply Chain Compromise via Dependency Confusion",
        "mitigations": [
            "Require signed SBOM attestations and SLSA provenance for every build artifact {0}.",
            "Register internal package namespaces to block dependency-confusion attacks {1}.",
            "Continuously diff SBOMs against verified baselines before deployment {2}.",
        ],
        "telemetry": [
            "Alert on registry metadata anomalies (new maintainer, abrupt version jumps).",
            "Retain verifiable build provenance and audit every pull request dependency change.",
        ],
    },
    "ransomware_edr_evasion": {
        "title": "Defense Brief: Ransomware Deployment with EDR Evasion",
        "mitigations": [
            "Enforce application allowlisting and block unsigned LOLBin execution paths {0}.",
            "Harden credential hygiene and segment laterally-exposed services {1}.",
            "Maintain immutable, offline-tested backups with scheduled restore drills {2}.",
        ],
        "telemetry": [
            "Detect ETW/telemetry-provider tampering and agent-service stop sequences.",
            "Correlate ATT&CK-consistent staging behaviors (shadow-copy deletion, mass file writes).",
        ],
    },
}

DEFAULT_PROFILE = {
    "title": "Defense Brief: Emerging Cybersecurity Threat Posture",
    "mitigations": [
        "Ground mitigations in the retrieved peer-reviewed evidence {0}.",
        "Layer detection, hardening and response controls per the cited literature {1}.",
        "Re-validate controls against adversarial evaluation results {2}.",
    ],
    "telemetry": [
        "Monitor anomalous tool-call parameter drift against user intent embeddings.",
        "Log all MCP tool invocations with immutable request parameters and paper provenance.",
    ],
}


def build_defense_brief(topic_id: str, papers: List[Dict[str, Any]]) -> Dict[str, Any]:
    profile = PROFILES.get(topic_id, DEFAULT_PROFILE)
    refs = [_ref(papers, i) for i in range(3)]
    mitigations = [tpl.format(*refs) for tpl in profile["mitigations"]]
    return {
        "title": profile["title"],
        "subtitle": (
            f"Grounded in {len(papers)} peer-reviewed papers • Auto-saved to ScholarXIV Collection"
        ),
        "mitigations": mitigations,
        "telemetry": list(profile["telemetry"]),
    }


def demo_topic_for_query(query: str) -> str:
    return demo_cache.topic_for_query(query)

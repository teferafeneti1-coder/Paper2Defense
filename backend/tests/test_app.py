"""Unit tests for the Paper2Defense backend.

All ScholarXIV interactions are mocked with httpx.MockTransport; no live API calls.
"""

from __future__ import annotations

import json

import httpx
import pytest
from fastapi.testclient import TestClient

from app import main
from app.audit import TRANSPARENCY_LOG
from app.scholarxiv import ScholarxivClient


RAW_PAPER = {
    "id": "https://arxiv.org/abs/2403.04957v1",
    "extractedID": "2403.04957v1",
    "baseArxivID": "2403.04957",
    "externalID": "arxiv:2403.04957v1",
    "title": "Automatic and Universal Prompt Injection Attacks",
    "summary": "Prompt injection attacks manipulate LLM-integrated applications.",
    "authors": ["Xiaogeng Liu", "Zhiyuan Yu"],
    "published": "2024-03-07T23:46:20Z",
    "pdfLink": "https://arxiv.org/pdf/2403.04957v1",
    "primaryCategory": "cs.AI",
}


def make_client(handler) -> ScholarxivClient:
    return ScholarxivClient(
        base_url="http://scholarxiv.test",
        api_key="test-key",
        transport=httpx.MockTransport(handler),
    )


@pytest.fixture()
def client():
    TRANSPARENCY_LOG._entries.clear()
    main._client = None
    with TestClient(main.app) as test_client:
        yield test_client
    main._client = None


def set_live(monkeypatch, mock_client: ScholarxivClient):
    monkeypatch.setattr(main, "_client", mock_client)
    monkeypatch.setattr(main, "live_enabled", lambda: True)


def logs(client):
    return client.get("/api/logs").json()["logs"]


def test_root_serves_frontend(client):
    res = client.get("/")
    assert res.status_code == 200
    assert "Paper2Defense" in res.text
    assert "runSearch" in res.text


def test_demo_topic_prompt_injection(client):
    res = client.get("/api/demo-topics/prompt_injection_llm")
    assert res.status_code == 200
    data = res.json()
    assert data["sourceMode"] == "demo"
    assert data["query"] == "prompt injection LLM agent defense"
    assert data["defenseBrief"]["title"]
    assert data["defenseBrief"]["subtitle"]
    assert data["defenseBrief"]["mitigations"] and data["defenseBrief"]["telemetry"]
    assert data["papers"]
    paper = data["papers"][0]
    assert set(paper) == {
        "paperId", "title", "authors", "year", "abstract",
        "citationCount", "fullTextFallback", "pdfLink",
    }
    assert paper["authors"] and paper["abstract"]
    assert any(
        "search_papers" in e["endpoint_or_tool"]
        or "prompt_injection_llm" in e["endpoint_or_tool"] or e["status"]
        for e in logs(client)
    )


def test_demo_topic_unknown_404(client):
    assert client.get("/api/demo-topics/not_a_topic").status_code == 404


def test_search_demo_mode_shape_and_sort(client):
    res = client.post("/api/search", json={
        "searchFilterString": "prompt injection LLM agent defense",
        "maxResults": 5, "sortBy": "publishedDate", "sortOrder": "asc",
        "demoMode": True,
    })
    assert res.status_code == 200
    data = res.json()
    assert data["sourceMode"] == "demo"
    years = [p["year"] for p in data["papers"]]
    assert years == sorted(years)
    assert len(data["papers"]) <= 5


def test_search_live_mode_success(monkeypatch, client):
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["Authorization"] == "Bearer test-key"
        if request.url.path == "/api/v1/papers/search":
            return httpx.Response(200, json={"data": [RAW_PAPER], "pagination": {}})
        return httpx.Response(200, json={"data": RAW_PAPER})

    set_live(monkeypatch, make_client(handler))
    res = client.post("/api/search", json={
        "searchFilterString": "prompt injection", "maxResults": 5,
        "sortBy": "relevance", "sortOrder": "desc", "demoMode": False,
    })
    assert res.status_code == 200
    data = res.json()
    assert data["sourceMode"] == "live"
    assert data["papers"][0]["paperId"] == "2403.04957v1"
    assert data["papers"][0]["fullTextFallback"] is False
    entries = logs(client)
    assert any(e["endpoint_or_tool"] == "GET /api/v1/papers/search"
               and e["paper_ids_returned"] == ["2403.04957v1"] for e in entries)
    assert any(e["endpoint_or_tool"] == "GET /api/v1/papers/2403.04957v1" for e in entries)


def test_search_live_429_retry_after_then_success(monkeypatch, client):
    state = {"calls": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        state["calls"] += 1
        if state["calls"] == 1 and request.url.path == "/api/v1/papers/search":
            return httpx.Response(429, headers={"Retry-After": "0"})
        if request.url.path == "/api/v1/papers/search":
            return httpx.Response(200, json={"data": [RAW_PAPER], "pagination": {}})
        return httpx.Response(200, json={"data": RAW_PAPER})

    set_live(monkeypatch, make_client(handler))
    res = client.post("/api/search", json={
        "searchFilterString": "prompt injection", "maxResults": 5, "demoMode": False,
    })
    assert res.status_code == 200
    assert res.json()["sourceMode"] == "live"
    assert state["calls"] >= 2  # retried after Retry-After: 0


def test_search_live_403_fulltext_fallback(monkeypatch, client):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v1/papers/search":
            return httpx.Response(200, json={"data": [RAW_PAPER], "pagination": {}})
        if request.url.path == "/api/v1/papers/2403.04957v1":
            return httpx.Response(403, json={"detail": "full-text requires paid plan"})
        raise AssertionError(f"unexpected path {request.url.path}")

    set_live(monkeypatch, make_client(handler))
    res = client.post("/api/search", json={
        "searchFilterString": "prompt injection", "maxResults": 5, "demoMode": False,
    })
    assert res.status_code == 200
    paper = res.json()["papers"][0]
    assert paper["fullTextFallback"] is True
    assert paper["abstract"].startswith("Prompt injection")
    entries = logs(client)
    assert any("403 fallback" in e["status"] for e in entries)


def test_search_live_network_error_falls_back_to_demo(monkeypatch, client):
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("boom")

    set_live(monkeypatch, make_client(handler))
    res = client.post("/api/search", json={
        "searchFilterString": "prompt injection", "maxResults": 5, "demoMode": False,
    })
    assert res.status_code == 200
    assert res.json()["sourceMode"] == "demo"
    assert any("fallback" in e["status"] or "live error" in e["status"]
               for e in logs(client))


def test_citations_bibtex_and_apa_and_id_forms(client):
    topic = client.get("/api/demo-topics/prompt_injection_llm")
    assert topic.status_code == 200

    bibtex = client.post("/api/citations", json={
        "paperIds": ["2403.04957v1"], "format": "bibtex", "demoMode": True,
    })
    assert bibtex.status_code == 200
    citation = bibtex.json()["citation"]
    assert citation.startswith("@article{")
    assert "Prompt Injection" in citation
    assert "year" in citation

    apa = client.post("/api/citations", json={
        "paperIds": ["2403.04957"], "format": "apa", "demoMode": True,
    })
    assert apa.status_code == 200
    apa_citation = apa.json()["citation"]
    assert "Liu" in apa_citation and "2024" in apa_citation
    assert "Prompt Injection" in apa_citation

    unresolved = client.post("/api/citations", json={
        "paperIds": ["nope.99999"], "format": "bibtex", "demoMode": True,
    })
    assert unresolved.status_code == 200
    assert "unable to resolve" in unresolved.json()["citation"]
    assert any(e["endpoint_or_tool"] == "tool:export_citation" for e in logs(client))


def test_logs_contract(client):
    client.get("/api/demo-topics/prompt_injection_llm")
    res = client.get("/api/logs")
    assert res.status_code == 200
    entries = res.json()["logs"]
    assert entries
    for entry in entries:
        assert set(entry) == {"endpoint_or_tool", "paper_ids_returned", "status", "timestamp"}


def test_pipeline_demo_ai_malware_case(client):
    res = client.post("/api/pipeline", json={
        "searchFilterString": "AI based polymorphic malware deepfake attack",
        "demoMode": True,
    })
    assert res.status_code == 200
    data = res.json()
    assert data["family"] == "ai_malware"
    assert data["sourceMode"] == "demo"
    attacks, defenses = data["attackStages"], data["defenseStages"]
    assert len(attacks) == 5 and len(defenses) == 5
    assert [s["stageId"] for s in attacks] == ["a1", "a2", "a3", "a4", "a5"]
    assert [s["stageId"] for s in defenses] == ["d1", "d2", "d3", "d4", "d5"]
    for stage in attacks:
        assert stage["name"] and stage["tactic"] and stage["description"]
        assert stage["citations"]  # grounded in the cached demo papers
    for stage in defenses:
        assert stage["action"] and stage["detection"] and stage["citations"]
    assert any(e["endpoint_or_tool"] == "tool:solve_pipeline" for e in logs(client))


def test_pipeline_live_mode(monkeypatch, client):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v1/papers/search":
            return httpx.Response(200, json={"data": [RAW_PAPER], "pagination": {}})
        return httpx.Response(200, json={"data": RAW_PAPER})

    set_live(monkeypatch, make_client(handler))
    res = client.post("/api/pipeline", json={
        "searchFilterString": "prompt injection LLM agent", "demoMode": False,
    })
    assert res.status_code == 200
    data = res.json()
    assert data["sourceMode"] == "live"
    assert data["family"] == "prompt_injection_llm"
    every_citation = [c for s in data["attackStages"] + data["defenseStages"]
                      for c in s["citations"]]
    assert set(every_citation) == {"2403.04957v1"}


def test_pipeline_family_fallback_is_generic():
    from app import pipelines
    assert pipelines.family_for_query("quantum computing key distribution") == "generic"
    assert pipelines.family_for_query("ransomware evasion of EDR") == "ransomware_edr_evasion"


# ---- Optional LLM synthesis paths (chat endpoint fully mocked) ----

from app import config, llm  # noqa: E402


def completion(content: str) -> dict:
    return {"choices": [{"message": {"role": "assistant", "content": content}}]}


def enable_llm(monkeypatch, handler) -> None:
    monkeypatch.setattr(config, "LLM_BASE_URL", "http://llm.test")
    monkeypatch.setattr(config, "LLM_API_KEY", "test-llm-key")
    monkeypatch.setattr(config, "LLM_MODEL", "llm-test-model")
    monkeypatch.setattr(llm, "_TRANSPORT", httpx.MockTransport(handler))


def scholarxiv_ok(request: httpx.Request) -> httpx.Response:
    if request.url.path == "/api/v1/papers/search":
        return httpx.Response(200, json={"data": [RAW_PAPER], "pagination": {}})
    return httpx.Response(200, json={"data": RAW_PAPER})


def test_pipeline_llm_generation_and_citation_filter(monkeypatch, client):
    llm_payload = {
        "family": "custom_ai_case",
        "title": "Attack & Defense Timeline — Custom LLM Case",
        "attackStages": [
            {"name": "LLM stage", "tactic": "Execution (T1204)",
             "description": "Model-authored chain step.", "citations": ["2403.04957v1", "9999.9999"]},
            {"name": "Second", "tactic": "Impact", "description": "d2", "citations": []},
            {"name": "Third", "tactic": "Persistence", "description": "d3", "citations": ["2403.04957"]},
        ],
        "defenseStages": [
            {"name": "Block it", "action": "Harden.", "detection": "Alert.", "citations": ["2403.04957v1"]},
            {"name": "Contain", "action": "Isolate.", "detection": "Alert2.", "citations": []},
            {"name": "Recover", "action": "Restore.", "detection": "Alert3.", "citations": ["9999.9999"]},
        ],
    }

    def llm_handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/chat/completions"
        body = json.loads(request.content.decode("utf-8"))
        assert body["model"] == "router-model-override"
        return httpx.Response(200, json=completion(json.dumps(llm_payload)))

    enable_llm(monkeypatch, llm_handler)
    set_live(monkeypatch, make_client(scholarxiv_ok))
    res = client.post("/api/pipeline", json={
        "searchFilterString": "AI generated malware", "demoMode": False,
        "synthesisModel": "router-model-override",
    })
    assert res.status_code == 200
    data = res.json()
    assert data["synthesis"] == "llm"
    assert data["family"] == "custom_ai_case"
    assert data["title"].endswith("Custom LLM Case")
    assert [s["stageId"] for s in data["attackStages"]] == ["a1", "a2", "a3"]
    assert data["attackStages"][0]["citations"] == ["2403.04957v1"]  # bogus 9999.9999 dropped
    assert data["attackStages"][2]["citations"] == ["2403.04957v1"]  # base id resolved to evidence
    assert data["defenseStages"][2]["citations"] == ["2403.04957v1"]  # invalid ref replaced with evidence
    assert any("llm pipeline" in e["status"] for e in logs(client))


def test_pipeline_llm_failure_falls_back_to_template(monkeypatch, client):
    def llm_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("llm down")

    enable_llm(monkeypatch, llm_handler)
    set_live(monkeypatch, make_client(scholarxiv_ok))
    res = client.post("/api/pipeline", json={
        "searchFilterString": "ransomware EDR evasion", "demoMode": False,
    })
    assert res.status_code == 200
    data = res.json()
    assert data["synthesis"] == "template"
    assert data["family"] == "ransomware_edr_evasion"
    assert data["attackStages"] and data["defenseStages"]


def test_search_brief_llm_enrichment_scrubs_unprovenanced_refs(monkeypatch, client):
    brief_payload = {
        "title": "Defense Brief: Case-Specific LLM Analysis",
        "subtitle": "Grounded in 1 peer-reviewed papers • LLM synthesis",
        "mitigations": [
            "Apply model-grounded hardening informed by the attack analysis [arXiv:2403.04957v1].",
            "Ignore unprovenanced guidance [arXiv:9999.9999].",
        ],
        "telemetry": ["Watch for attack-specific tool-call anomalies."],
    }

    def llm_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=completion(json.dumps(brief_payload)))

    enable_llm(monkeypatch, llm_handler)
    set_live(monkeypatch, make_client(scholarxiv_ok))
    res = client.post("/api/search", json={
        "searchFilterString": "prompt injection", "demoMode": False,
        "synthesisModel": "scholarxiv-defense-reasoning-v1",
    })
    assert res.status_code == 200
    data = res.json()
    assert data["synthesis"] == "llm"
    assert data["defenseBrief"]["title"].endswith("Case-Specific LLM Analysis")
    joined = " ".join(data["defenseBrief"]["mitigations"])
    assert "2403.04957" in joined
    assert "9999.9999" not in joined  # fabricated reference scrubbed
    assert any(e["endpoint_or_tool"] == "tool:synthesize_brief"
               and "model scholarxiv-defense-reasoning-v1" in e["status"]
               for e in logs(client))


def test_pipeline_template_scene_is_renderable(client):
    res = client.post("/api/pipeline", json={
        "searchFilterString": "prompt injection LLM agent defense", "demoMode": True,
    })
    assert res.status_code == 200
    scene = res.json()["scene"]
    assert scene["title"]
    roles = {n["role"] for n in scene["nodes"]}
    assert {"attack", "defense", "paper"} <= roles
    ids = {n["id"] for n in scene["nodes"]}
    assert {"a1", "d1"}.issubset(ids)
    assert scene["flow"] == ["a1", "a2", "a3", "a4"]
    assert all(e["source"] in ids and e["target"] in ids for e in scene["edges"])
    paper_nodes = [n for n in scene["nodes"] if n["role"] == "paper"]
    assert paper_nodes and all(n["paperId"] for n in paper_nodes)
    for node in scene["nodes"]:
        assert len(node["position"]) == 3
        assert all(abs(v) <= 30 for v in node["position"])


def test_pipeline_llm_scene_generation_and_sanitization(monkeypatch, client):
    llm_payload = {
        "family": "llm_scene_case",
        "title": "Timeline — LLM Authored Scene",
        "attackStages": [
            {"name": "S1", "tactic": "Execution", "description": "d", "citations": ["2403.04957v1"]},
            {"name": "S2", "tactic": "Impact", "description": "d", "citations": []},
            {"name": "S3", "tactic": "Persistence", "description": "d", "citations": []},
        ],
        "defenseStages": [
            {"name": "D1", "action": "a", "detection": "det", "citations": []},
            {"name": "D2", "action": "a", "detection": "det", "citations": []},
            {"name": "D3", "action": "a", "detection": "det", "citations": []},
        ],
        "scene": {
            "title": "Scene by Groq",
            "nodes": [
                {"id": "core", "label": "core", "role": "core", "shape": "sphere",
                 "position": [0, 6, 0], "scale": 0.2},
                {"id": "a1", "label": "1. Entry", "role": "attack", "shape": "sphere",
                 "position": [999, 0, 0], "scale": 9,
                 "infoTitle": "Entry", "infoText": "llm text",
                 "citations": ["9999.9999"]},
                {"id": "a2", "label": "2. Impact", "role": "attack", "shape": "sphere",
                 "position": [4, 0, 0]},
                {"id": "a3", "label": "3. Persist", "role": "attack", "shape": "sphere",
                 "position": [8, 0, 0]},
                {"id": "d1", "label": "Block", "role": "defense", "shape": "octahedron",
                 "position": [-5, 3, 0]},
                {"id": "p1", "label": "paper", "role": "paper", "shape": "box",
                 "position": [0, -4, 0], "paperId": "9999.9999",
                 "infoTitle": "Evidence", "infoText": "paper info"},
            ],
            "edges": [
                {"source": "a1", "target": "a2"},
                {"source": "a2", "target": "ghost_node"},  # unknown id -> dropped
            ],
            "flow": ["a1", "a2", "a3", "bogus"],  # bogus id -> dropped
        },
    }

    enable_llm(monkeypatch, lambda request: httpx.Response(
        200, json=completion(json.dumps(llm_payload))
    ))
    set_live(monkeypatch, make_client(scholarxiv_ok))
    res = client.post("/api/pipeline", json={
        "searchFilterString": "AI generated malware", "demoMode": False,
    })
    assert res.status_code == 200
    data = res.json()
    assert data["synthesis"] == "llm"
    scene = data["scene"]
    nodes = {n["id"]: n for n in scene["nodes"]}
    assert set(nodes) == {"core", "a1", "a2", "a3", "d1", "p1"}
    assert nodes["a1"]["position"][0] == 30.0        # clamped from 999
    assert nodes["a1"]["scale"] == 3.0               # clamped from 9
    assert nodes["a1"]["citations"] == ["2403.04957v1"]  # fabricated ref replaced
    assert nodes["p1"]["paperId"] is None            # unprovenanced paperId dropped
    assert nodes["core"]["clickable"] is False and nodes["a1"]["clickable"] is True
    assert scene["edges"] == [{"source": "a1", "target": "a2"}]
    assert scene["flow"] == ["a1", "a2", "a3"]

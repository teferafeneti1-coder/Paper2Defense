# Paper2Defense

Literature-grounded cybersecurity defense workbench. Search peer-reviewed threat
research (live ScholarXIV API or cached demo snapshots), synthesize defense
briefs and attack/defense case timelines, export BibTeX/APA citations, and
inspect a transparency log that records every API call, tool hook, and fallback
event behind each recommendation.

## Features

- Single-origin FastAPI backend that also serves the frontend at `/` (no CORS).
- Live ScholarXIV integration (`GET /api/v1/papers/search`, per-paper lookups)
  with Retry-After-honoring backoff on 429 and metadata+abstract fallback on
  403 plan-tier full-text limits.
- Cached demo mode: three showcase topics (prompt injection/LLM agents,
  supply chain/SBOM, ransomware/EDR evasion) served from
  `data/demo_cache/*.json` for fully offline demos.
- Defense brief synthesis grounded in the retrieved papers, with LLM synthesis
  (any OpenAI-compatible endpoint, e.g. Groq) and deterministic template
  fallback; the UI labels which engine produced each result.
- `/api/pipeline` returns a stage-by-stage attack/defense timeline plus a 3D
  `scene` graph (`nodes`, `edges`, `flow`) that the frontend renders with
  Three.js: orbitable/zoomable, animated attack-path marker, clickable nodes
  with evidence and citation export.
- BibTeX/APA citation generation directly from paper metadata, resolvable by
  versioned ID, base ID, URL, or external ID.
- Transparency log (`GET /api/logs`) capturing ScholarXIV calls,
  `search_papers` / `solve_pipeline` / `synthesize_brief` / `export_citation`
  tool events, and demo/403 fallbacks.

## Configuration

Copy `backend/.env.example` to `backend/.env` and fill in:

- `SCHOLARXIV_BASE_URL`, `SCHOLARXIV_API_KEY` — paper search (required for
  live mode).
- `P2D_LLM_BASE_URL`, `P2D_LLM_API_KEY`, `P2D_LLM_MODEL` — optional
  OpenAI-compatible chat endpoint (e.g. `https://api.groq.com/openai/v1`,
  model `openai/gpt-oss-120b`) enabling LLM-generated briefs, pipelines, and
  3D scenes. All three must be set; otherwise template synthesis runs.

Never commit `backend/.env`; it is git-ignored, and `.env.example` documents
the same variables without secrets.

## Running

From the repository root:

```bash
.venv/bin/pip install -r backend/requirements.txt   # only on a fresh venv
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --app-dir backend
```

Open http://127.0.0.1:8000/ (hard-reload after frontend updates).

Optional demo-cache refresh (makes real ScholarXIV calls):

```bash
.venv/bin/python backend/populate_cache.py            # all three topics
.venv/bin/python backend/populate_cache.py ransomware_edr_evasion
```

## API surface

- `GET  /` — serves `frontend/index.html`
- `POST /api/search` — `{searchFilterString, maxResults, sortBy, sortOrder,
  demoMode, synthesisModel}` → papers + defense brief
- `GET  /api/demo-topics/{prompt_injection_llm|supply_chain_sbom|ransomware_edr_evasion}`
- `POST /api/citations` — `{paperIds, format: "bibtex"|"apa", demoMode}` →
  `{citation}`
- `POST /api/pipeline` — case timeline + 3D scene (template or LLM authored)
- `GET  /api/logs` — transparency log entries

## Tests

All ScholarXIV and LLM traffic is mocked; tests never hit live APIs or keys.

```bash
.venv/bin/python -m pytest backend/tests -q
```

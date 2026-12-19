"""Deterministic, literature-grounded attack/defense pipeline synthesis.

Each threat family carries ATT&CK-style attack stages and mirrored defensive
actions. Stage citations are bound to the papers actually retrieved for the
query, so every timeline step stays traceable to peer-reviewed evidence.
An optional LLM layer (app/llm.py) may enrich descriptions later; the stage
structure produced here is the contract both paths share.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List

from . import synthesis

_STOP = set(
    "the a an and or of to in for with on by is are be as at from this that via "
    "against using used use their its it into can may we our they".split()
)


def _tokens(text: str) -> set:
    return {
        t for t in re.findall(r"[a-z0-9]+", (text or "").lower())
        if t not in _STOP and len(t) > 2
    }


FAMILY_TITLES = {
    "ai_malware": "Attack & Defense Timeline — AI-Based Malware Campaign",
    "prompt_injection_llm": "Attack & Defense Timeline — Indirect Prompt Injection",
    "supply_chain_sbom": "Attack & Defense Timeline — Supply Chain Compromise",
    "ransomware_edr_evasion": "Attack & Defense Timeline — Ransomware with EDR Evasion",
    "generic": "Attack & Defense Timeline — Generic Intrusion Chain",
}

FAMILIES: Dict[str, Dict[str, List[Dict[str, Any]]]] = {
    "ai_malware": {
        "attack": [
            {"name": "AI-Crafted Delivery", "tactic": "Initial Access (T1566)", "keywords": "phishing deepfake lure generative social engineering email malware delivery",
             "description": "Attacker uses generative AI to craft targeted phishing lures or deepfake impersonations that bypass human skepticism and conventional mail filters."},
            {"name": "Polymorphic Execution", "tactic": "Execution (T1204)", "keywords": "polymorphic generated payload execution signature evasion malware code variant",
             "description": "The delivered payload is AI-generated and mutating, so hash and static signatures never stabilize across samples."},
            {"name": "Model Evasion", "tactic": "Impair Defenses (T1562)", "keywords": "adversarial evasion classifier detection edr model poisoning telemetry blind",
             "description": "Malware behavior is tuned against the defender's ML detection models (or the models themselves are poisoned) to keep verdicts benign."},
            {"name": "Credential Abuse & Persistence", "tactic": "Persistence / Lateral Movement (T1110, T1021)", "keywords": "credentials persistence lateral movement brute ai assisted dictionary tokens",
             "description": "AI-assisted credential inference and lateral movement establish durable footholds across endpoints and identities."},
            {"name": "Automated Impact", "tactic": "Exfiltration / Impact (T1041, T1486)", "keywords": "exfiltration staging impact ransomware encryption automation data",
             "description": "Staging, exfiltration, and destructive impact execute in automated bursts timed to outrun incident response."},
        ],
        "defense": [
            {"name": "Lure Hardening", "action": "Enforce email authentication (DMARC/DKIM), deepfake-aware verification callbacks, and report-button training for targeted users.", "keywords": "phishing deepfake email authentication social engineering"},
            {"name": "Detonation Gating", "action": "Route unknown executables through sandbox detonation and behavioral (not signature) verdicts before execution.", "keywords": "sandbox detonation polymorphic behavioral detection"},
            {"name": "Adversarial-Robust Detection", "action": "Retrain and ensemble detection models with adversarial examples; monitor model-drift and poison indicators.", "keywords": "adversarial robustness classifier detection model poisoning ensemble"},
            {"name": "Identity Containment", "action": "MFA everywhere, credential-theft canaries, and blast-radius limits on service identities.", "keywords": "mfa credentials identity lateral containment"},
            {"name": "Impact Resilience", "action": "Egress filtering, immutable offline backups, and pre-scripted isolation runbooks for automated impact bursts.", "keywords": "exfiltration egress filtering backup immutable resilience"},
        ],
    },
    "prompt_injection_llm": {
        "attack": [
            {"name": "Untrusted Content Ingestion", "tactic": "Initial Access", "keywords": "retrieval rag web content document ingestion prompt injection untrusted",
             "description": "Malicious instructions enter the agent via retrieved documents, web pages, or tool outputs rather than the user prompt."},
            {"name": "Instruction Override", "tactic": "Execution", "keywords": "instruction override agent tool misuse injection command",
             "description": "The injected text overrides application instructions and steers the model toward attacker-specified actions."},
            {"name": "Privileged Tool Misuse", "tactic": "Privilege Escalation", "keywords": "tool calling privileged exfiltration capability sandbox agent",
             "description": "The hijacked agent invokes privileged tools (mail, payments, shell) that the untrusted content should never reach."},
            {"name": "Data Exfiltration", "tactic": "Exfiltration", "keywords": "exfiltration data leakage url embedding webhook payload",
             "description": "Tool outputs or crafted links carry workspace secrets and retrieved data out of the trust boundary."},
        ],
        "defense": [
            {"name": "Spotlight Untrusted Data", "action": "Datamark, delimit, and taint-track every retrieved or tool-returned string before it reaches the model.", "keywords": "spotlighting datamarking taint delimiting"},
            {"name": "Instruction/Data Separation", "action": "Structured queries with separately trained models keep prompts and data in distinct channels.", "keywords": "structured queries dual llm separation instruction data"},
            {"name": "Capability Sandboxing", "action": "Dual-LLM isolation and explicit capability tokens gate every privileged tool call.", "keywords": "capability token sandbox dual llm isolation privilege"},
            {"name": "Egress & Intent Verification", "action": "Verify outgoing tool calls against user-intent embeddings; block unexplained exfiltration endpoints.", "keywords": "verification intent embedding exfiltration egress monitoring"},
        ],
    },
    "supply_chain_sbom": {
        "attack": [
            {"name": "Dependency Publication", "tactic": "Initial Access (T1195.001)", "keywords": "dependency confusion typo squat package registry publication internal namespace",
             "description": "Attacker publishes a lookalike package or claims an internal namespace in a public registry."},
            {"name": "Build Ingestion", "tactic": "Execution", "keywords": "build ci pipeline ingestion manifest pull automation",
             "description": "The poisoned dependency is pulled into CI builds by automation that trusts registry metadata."},
            {"name": "Artifact Tampering", "tactic": "Persistence", "keywords": "artifact tamper provenance signing slsa attestation sbom modification",
             "description": "Build artifacts or their attestation metadata are altered without verifiable provenance."},
            {"name": "Deployment Propagation", "tactic": "Lateral Movement", "keywords": "deployment distribution update propagation fleet release",
             "description": "The compromised artifact ships to production across the deployed estate."},
            {"name": "Runtime Compromise", "tactic": "Impact", "keywords": "runtime backdoor execution secret harvest impact supply",
             "description": "Malicious code executes in production, harvesting secrets or enabling follow-on access."},
        ],
        "defense": [
            {"name": "Namespace Registration", "action": "Register internal package names across public registries; fail closed on unknown scopes.", "keywords": "dependency confusion namespace registration registry controls"},
            {"name": "Ingestion Gates", "action": "Pin dependencies with lockfiles and vet new packages through review and reputation checks.", "keywords": "pinning lockfile ingestion review reputation"},
            {"name": "Provenance Verification", "action": "Require signed SBOM and SLSA provenance for every artifact; reject unverifiable builds.", "keywords": "sbom slsa provenance signing attestation verification"},
            {"name": "Admission Control", "action": "Admission controllers diff deployed SBOMs against verified baselines before rollout.", "keywords": "admission controller deployment baseline sbom diff"},
            {"name": "Runtime Surveillance", "action": "Runtime monitors alert on anomalous package behavior and unexpected egress from build artifacts.", "keywords": "runtime monitoring anomaly egress detection"},
        ],
    },
    "ransomware_edr_evasion": {
        "attack": [
            {"name": "Initial Access", "tactic": "Initial Access (T1566, T1133)", "keywords": "phishing rdp vpn exposed service credential initial access",
             "description": "Operators enter through phishing, exposed RDP/VPN, or stolen credentials."},
            {"name": "Credential Expansion", "tactic": "Privilege Escalation (T1003, T1068)", "keywords": "credentials dump kerberoasting privilege escalation lateral movement",
             "description": "Credentials are harvested and privileges escalated to domain-wide reach."},
            {"name": "Defense Impairment", "tactic": "Impair Defenses (T1562)", "keywords": "edr evasion telemetry tamper etw agent stop impairment",
             "description": "ETW providers and EDR agents are blinded, stopped, or uninstalled before staging."},
            {"name": "Staging", "tactic": "Persistence / Collection (T1487, T1005)", "keywords": "staging shadow copy deletion mass file write collection encryption preparation",
             "description": "Shadow copies are deleted, data is staged, and pre-encryption reconnaissance completes."},
            {"name": "Encryption & Extortion", "tactic": "Impact (T1486)", "keywords": "encryption ransomware extortion impact note leak",
             "description": "Mass encryption and extortion notes execute across the estate."},
        ],
        "defense": [
            {"name": "Perimeter & Phishing Controls", "action": "MFA on all remote entry points; phishing-resistant workflows and exposed-service reduction.", "keywords": "phishing mfa rdp vpn perimeter"},
            {"name": "Identity Tiering", "action": "Tiered admin models, credential canaries, and detection of abnormal credential use.", "keywords": "tiering credentials canary kerberos detection"},
            {"name": "Telemetry Hardening", "action": "Tamper-protected agents, redundant collection paths, and alerting on agent/ETW stop sequences.", "keywords": "etw tamper telemetry redundancy agent hardening"},
            {"name": "Staging Tripwires", "action": "Alert on vssadmin/shadow deletion, mass file renames, and known staging utilities.", "keywords": "shadow copy deletion mass file tripwire staging alert"},
            {"name": "Impact Resilience", "action": "Immutable offline backups, restore drills, and automated host isolation playbooks.", "keywords": "immutable backup restore drill isolation playbook"},
        ],
    },
    "generic": {
        "attack": [
            {"name": "Reconnaissance & Access", "tactic": "Reconnaissance / Initial Access", "keywords": "reconnaissance scanning initial access phishing vulnerability",
             "description": "The adversary maps the target and obtains an initial foothold."},
            {"name": "Execution", "tactic": "Execution", "keywords": "execution payload implant code run",
             "description": "Attack code runs on the compromised host."},
            {"name": "Persistence & Escalation", "tactic": "Persistence / Privilege Escalation", "keywords": "persistence privilege escalation credentials scheduled task implant",
             "description": "Access is made durable and privileges are raised."},
            {"name": "Lateral Movement", "tactic": "Lateral Movement", "keywords": "lateral movement internal remote service pivot",
             "description": "The adversary expands reach across the environment."},
            {"name": "Impact", "tactic": "Exfiltration / Impact", "keywords": "exfiltration impact data theft destruction",
             "description": "Data leaves the environment or systems are damaged."},
        ],
        "defense": [
            {"name": "Attack Surface Reduction", "action": "Shrink exposed services; patch and train against the access vector.", "keywords": "attack surface patch exposure reduction"},
            {"name": "Execution Control", "action": "Application allowlisting and least-privilege runtime boundaries.", "keywords": "allowlisting execution control least privilege"},
            {"name": "Identity & Host Hygiene", "action": "Credential hygiene, EDR coverage, and persistence-artifact audits.", "keywords": "credentials hygiene edr persistence audit"},
            {"name": "Segmentation", "action": "Network segmentation and east-west movement monitoring.", "keywords": "segmentation lateral movement monitoring"},
            {"name": "Response Readiness", "action": "Egress control, immutable backups, and rehearsed containment runbooks.", "keywords": "egress backup containment response readiness"},
        ],
    },
}

FAMILY_KEYWORDS = {
    "ai_malware": ["ai", "malware", "deepfake", "generative", "polymorphic", "model poisoning", "adversarial machine learning", "neural", "ml-based", "ai-based"],
    "prompt_injection_llm": ["prompt injection", "llm", "agent", "language model", "injection"],
    "supply_chain_sbom": ["supply chain", "sbom", "dependency", "attestation", "slsa", "provenance"],
    "ransomware_edr_evasion": ["ransomware", "edr", "evasion", "endpoint", "telemetry"],
    "generic": [],
}


def family_for_query(query: str) -> str:
    text = (query or "").lower()
    scores = {
        family: sum(1 for kw in keywords if kw in text)
        for family, keywords in FAMILY_KEYWORDS.items()
    }
    best = max(scores, key=lambda f: scores[f])
    return best if scores[best] > 0 else "generic"


def _stage_citations(keywords: str, stage_name: str, papers: List[Dict[str, Any]],
                     ordinal: int, limit: int = 2) -> List[str]:
    """Rank retrieved papers by token overlap with the stage; fall back to round-robin."""
    wanted = _tokens(f"{keywords} {stage_name}")
    ranked = []
    for paper in papers:
        haystack = _tokens(f"{paper['title']} {paper['abstract']} {paper['paperId']}")
        ranked.append((len(wanted & haystack), paper))
    ranked.sort(key=lambda pair: pair[0], reverse=True)
    picked = [paper for score, paper in ranked[:limit] if score > 0]
    if not picked and papers:
        picked = [papers[ordinal % len(papers)]]
    return [paper["paperId"] for paper in picked]


def build_pipeline(query: str, papers: List[Dict[str, Any]]) -> Dict[str, Any]:
    family = family_for_query(query)
    if family not in FAMILIES:
        family = "generic"
    profile = FAMILIES[family]
    attack_stages, defense_stages = [], []
    for index, stage in enumerate(profile["attack"]):
        attack_stages.append({
            "stageId": f"a{index + 1}",
            "name": stage["name"],
            "tactic": stage["tactic"],
            "description": stage["description"],
            "citations": _stage_citations(stage["keywords"], stage["name"], papers, index),
        })
    for index, stage in enumerate(profile["defense"]):
        defense_stages.append({
            "stageId": f"d{index + 1}",
            "name": stage["name"],
            "action": stage["action"],
            "detection": _detection_hint(family, index),
            "citations": _stage_citations(stage["keywords"], stage["name"], papers, index),
        })
    return {
        "family": family,
        "title": FAMILY_TITLES[family],
        "attackStages": attack_stages,
        "defenseStages": defense_stages,
    }


def build_pipeline_with_scene(query: str, papers: List[Dict[str, Any]]) -> Dict[str, Any]:
    pipeline = build_pipeline(query, papers)
    pipeline["scene"] = build_scene(pipeline, papers)
    return pipeline


def _detection_hint(family: str, index: int) -> str:
    hints = {
        "ai_malware": [
            "Report lure attempts; monitor generative-content indicators in mail flow.",
            "Alert on novel-executable detonation verdicts and entropy anomalies.",
            "Track detection-model score drift and retraining-provenance changes.",
            "Alert on credential-stuffing velocity and anomalous token issuance.",
            "Alert on bulk egress transfers and backup restore-point deletion.",
        ],
        "prompt_injection_llm": [
            "Flag untrusted sources lacking delimiters in the prompt assembly layer.",
            "Detect instruction tokens inside data channels of structured queries.",
            "Log every privileged tool call with its capability-token justification.",
            "Alert on tool calls whose targets diverge from user-intent embeddings.",
        ],
        "supply_chain_sbom": [
            "Alert on registry events claiming internal namespaces.",
            "Alert on unpinned or new dependency introductions in CI.",
            "Fail builds lacking signatures, SBOM, or provenance attestation.",
            "Alert on deployed components absent from the verified SBOM baseline.",
            "Alert on unexpected runtime egress originating from build artifacts.",
        ],
        "ransomware_edr_evasion": [
            "Alert on phishing reports and remote-entry failures per identity.",
            "Alert on credential-dump tooling and abnormal admin logons.",
            "Alert on agent/ETW stop and uninstall sequences.",
            "Alert on shadow-copy deletion and mass file-rename patterns.",
            "Alert on mass-encryption file-write bursts.",
        ],
        "generic": [
            "Alert on scanning and initial-access attempts.",
            "Alert on unsigned execution paths.",
            "Alert on new persistence artifacts.",
            "Alert on east-west movement anomalies.",
            "Alert on bulk egress or destructive file activity.",
        ],
    }
    family_hints = hints.get(family, hints["generic"])
    return family_hints[min(index, len(family_hints) - 1)]


__all__ = ["build_pipeline", "family_for_query", "synthesis"]


# ---- Deterministic 3D scene builder (template path) -------------------------


def _paper_info_text(paper: Dict[str, Any]) -> str:
    authors = ", ".join(paper.get("authors") or [])
    return (
        f"{authors} \u2022 {paper.get('paperId', '')} \u2022 {paper.get('year') or ''} "
        f"\u2022 Citations: {paper.get('citationCount', 0)}"
    )


def build_scene(pipeline: Dict[str, Any], papers: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Return a renderable 3D scene derived from the pipeline stages + evidence."""
    attacks = pipeline.get("attackStages") or []
    defenses = pipeline.get("defenseStages") or []
    nodes: List[Dict[str, Any]] = []
    edges: List[Dict[str, str]] = []

    nodes.append({
        "id": "core",
        "label": pipeline.get("title") or "Attack & Defense Timeline",
        "role": "core",
        "shape": "sphere",
        "position": [0.0, 5.2, 0.0],
        "scale": 0.25,
        "clickable": False,
        "infoTitle": pipeline.get("title") or "Attack & Defense Timeline",
        "infoText": f"Case family: {pipeline.get('family', 'case')}",
    })

    spacing = 4.4
    start_x = -((max(len(attacks), 1) - 1) * spacing) / 2
    previous_attack_id = None
    flow: List[str] = []
    for index, stage in enumerate(attacks):
        stage_id = stage.get("stageId") or f"a{index + 1}"
        x = start_x + index * spacing
        nodes.append({
            "id": stage_id,
            "label": f"{index + 1}. {stage.get('name', '')}",
            "role": "attack",
            "shape": "sphere",
            "position": [x, 0.0, 0.0],
            "scale": 1.0,
            "infoTitle": f"{stage_id}. {stage.get('name', '')} \u2014 {stage.get('tactic', '')}",
            "infoText": (
                f"{stage.get('description', '')} Evidence: "
                f"{', '.join(stage.get('citations') or []) or 'n/a'}"
            ),
            "citations": stage.get("citations") or [],
        })
        flow.append(stage_id)
        if previous_attack_id:
            edges.append({"source": previous_attack_id, "target": stage_id})
        previous_attack_id = stage_id

        defense = defenses[index] if index < len(defenses) else None
        if defense:
            defense_id = defense.get("stageId") or f"d{index + 1}"
            nodes.append({
                "id": defense_id,
                "label": defense.get("name", ""),
                "role": "defense",
                "shape": "octahedron",
                "position": [x, 2.9, 0.0],
                "scale": 1.0,
                "infoTitle": f"{defense_id}. {defense.get('name', '')}",
                "infoText": (
                    f"Action: {defense.get('action', '')} Detection: "
                    f"{defense.get('detection', '')} Evidence: "
                    f"{', '.join(defense.get('citations') or []) or 'n/a'}"
                ),
                "citations": defense.get("citations") or [],
            })
            edges.append({"source": stage_id, "target": defense_id})

    # Evidence layer: retrieved papers on a lower arc, linked to citing stages.
    paper_ids = [p.get("paperId") for p in papers[:10]]
    span = max(len(paper_ids) - 1, 1)
    for index, paper in enumerate(papers[:10]):
        paper_id = paper.get("paperId")
        if not paper_id:
            continue
        node_id = f"p_{paper_id}"
        nodes.append({
            "id": node_id,
            "label": f"{paper_id} \u2022 {(paper.get('title') or '')[:48]}",
            "role": "paper",
            "shape": "box",
            "position": [
                -9.0 + (18.0 * index / span if span else 0.0),
                -3.6,
                -2.0 if index % 2 == 0 else -4.5,
            ],
            "scale": 0.8,
            "infoTitle": paper.get("title") or paper_id,
            "infoText": _paper_info_text(paper),
            "paperId": paper_id,
        })
        for stage in list(attacks) + list(defenses):
            if paper_id in (stage.get("citations") or []):
                edges.append({
                    "source": stage.get("stageId") or "core",
                    "target": node_id,
                })

    return {
        "title": pipeline.get("title") or "Attack & Defense Timeline",
        "nodes": nodes,
        "edges": edges,
        "flow": flow,
    }

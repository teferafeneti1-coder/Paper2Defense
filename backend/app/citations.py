"""BibTeX and APA citation generation from ScholarXIV paper metadata."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

from . import store


def _name_parts(raw: Dict[str, Any]) -> List[Tuple[str, str]]:
    """Return (last, first) pairs, preferring authorsParsed then authors list."""
    parsed = raw.get("authorsParsed")
    if isinstance(parsed, list) and parsed:
        parts = []
        for entry in parsed:
            if isinstance(entry, list) and len(entry) >= 2 and entry[0]:
                parts.append((str(entry[0]), str(entry[1])))
        if parts:
            return parts
    names: List[str] = raw.get("authors") or []  # type: ignore[assignment]
    if not names and raw.get("authorsRaw"):
        names = [n.strip() for n in str(raw["authorsRaw"]).replace(" and ", ", ").split(",") if n.strip()]
    parts = []
    for name in names:
        if not isinstance(name, str) or not name.strip():
            continue
        tokens = name.split()
        parts.append((tokens[-1], " ".join(tokens[:-1])))
    return parts


def _base_id(raw: Dict[str, Any]) -> str:
    return str(raw.get("baseArxivID") or str(raw.get("extractedID") or "").split("v")[0] or "")


def _year(raw: Dict[str, Any]) -> str:
    match = re.search(r"\d{4}", str(raw.get("published") or raw.get("year") or ""))
    return match.group(0) if match else "n.d."


def _url(raw: Dict[str, Any]) -> str:
    for key in ("url", "absLink", "id"):
        value = raw.get(key)
        if isinstance(value, str) and value.startswith("http"):
            return value
    base = _base_id(raw)
    return f"https://arxiv.org/abs/{base}" if base else ""


def _bibtex_key(raw: Dict[str, Any], ordinal: int) -> str:
    parts = _name_parts(raw)
    last = re.sub(r"\W", "", parts[0][0].lower()) if parts else "anon"
    words = re.findall(r"[A-Za-z0-9]+", str(raw.get("title") or "untitled"))
    word = (words[0].lower() if words else "paper")
    return f"{last}{_year(raw)}{word}" + (f"_{ordinal}" if ordinal else "")


def _bibtex_authors(parts: List[Tuple[str, str]]) -> str:
    return " and ".join(f"{last}, {first}".strip(", ") for last, first in parts)


def _apa_authors(parts: List[Tuple[str, str]]) -> str:
    def initials(first: str) -> str:
        return "".join(f"{token[0]}." for token in first.split() if token)

    formatted = [f"{last}, {initials(first)}".strip() for last, first in parts]
    if len(formatted) == 1:
        return formatted[0]
    if len(formatted) == 2:
        return f"{formatted[0]} & {formatted[1]}"
    return ", ".join(formatted[:-1]) + f", & {formatted[-1]}"


def render_bibtex(raw: Dict[str, Any], ordinal: int = 0) -> str:
    title = str(raw.get("title") or "Untitled")
    journal = str(raw.get("journalRef") or f"arXiv preprint arXiv:{_base_id(raw)}")
    lines = [
        f"@article{{{_bibtex_key(raw, ordinal)},",
        f"  title = {{{title}}},",
        f"  author = {{{_bibtex_authors(_name_parts(raw))}}},",
        f"  journal = {{{journal}}},",
        f"  year = {{{_year(raw)}}}",
    ]
    doi = raw.get("doi")
    if isinstance(doi, str) and doi:
        lines.append(f"  doi = {{{doi}}}")
    url = _url(raw)
    if url:
        lines.append(f"  url = {{{url}}}")
    lines.append("}")
    return "\n".join(lines)


def render_apa(raw: Dict[str, Any]) -> str:
    parts = _name_parts(raw)
    authors = _apa_authors(parts) if parts else "Anonymous"
    title = str(raw.get("title") or "Untitled")
    year = _year(raw)
    venue = str(raw.get("journalRef") or "")
    doi = raw.get("doi")
    if isinstance(doi, str) and doi:
        source = f"https://doi.org/{doi}"
    elif venue:
        source = venue
    else:
        source = _url(raw)
    pieces = [f"{authors} ({year}). {title}."]
    if source:
        pieces.append(f" {source}")
    return "".join(pieces)


def build_citation(paper_ids: List[str], fmt: str) -> str:
    blocks: List[str] = []
    unresolved: List[str] = []
    for paper_id in paper_ids:
        raw = store.resolve(paper_id)
        if raw is None:
            unresolved.append(paper_id)
            continue
        if fmt == "apa":
            blocks.append(render_apa(raw))
        else:
            blocks.append(render_bibtex(raw, len(blocks)))
    if unresolved:
        note = "; ".join(unresolved)
        blocks.append(f"% Paper2Defense: unable to resolve metadata for: {note}")
    return "\n\n".join(blocks)

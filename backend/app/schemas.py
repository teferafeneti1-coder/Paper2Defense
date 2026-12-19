"""Pydantic request/response models matching frontend/index.html exactly."""

from __future__ import annotations

from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class SearchRequest(BaseModel):
    searchFilterString: str = ""
    maxResults: int = Field(default=10, ge=1, le=50)
    sortBy: Literal["relevance", "publishedDate", "citations"] = "relevance"
    sortOrder: Literal["asc", "desc"] = "desc"
    demoMode: bool = False
    synthesisModel: Optional[str] = None


class CitationRequest(BaseModel):
    paperIds: List[str]
    format: Literal["bibtex", "apa"] = "bibtex"
    demoMode: bool = False


class PaperResult(BaseModel):
    paperId: str
    title: str
    authors: List[str]
    year: Optional[int] = None
    abstract: str
    citationCount: int = 0
    fullTextFallback: bool = False
    pdfLink: Optional[str] = None


class DefenseBrief(BaseModel):
    title: str
    subtitle: str
    mitigations: List[str]
    telemetry: List[str]


class SearchResponse(BaseModel):
    sourceMode: Literal["live", "demo"]
    synthesis: Literal["template", "llm"] = "template"
    defenseBrief: DefenseBrief
    papers: List[PaperResult]


class DemoTopicResponse(SearchResponse):
    query: str = ""


class CitationResponse(BaseModel):
    citation: str


class LogEntry(BaseModel):
    endpoint_or_tool: str
    paper_ids_returned: List[str]
    status: str
    timestamp: str


class LogsResponse(BaseModel):
    logs: List[LogEntry]


class PipelineRequest(BaseModel):
    searchFilterString: str = ""
    demoMode: bool = False
    synthesisModel: Optional[str] = None


class PipelineAttackStage(BaseModel):
    stageId: str
    name: str
    tactic: str
    description: str
    citations: List[str]


class PipelineDefenseStage(BaseModel):
    stageId: str
    name: str
    action: str
    detection: str
    citations: List[str]


class PipelineResponse(BaseModel):
    family: str
    title: str
    sourceMode: Literal["live", "demo"]
    synthesis: Literal["template", "llm"] = "template"
    attackStages: List[PipelineAttackStage]
    defenseStages: List[PipelineDefenseStage]
    scene: Optional[PipelineScene] = None


class SceneNode(BaseModel):
    id: str
    label: str = ""
    role: Literal["core", "attack", "defense", "paper", "telemetry"] = "core"
    shape: Literal["sphere", "octahedron", "box"] = "sphere"
    position: List[float] = Field(default_factory=lambda: [0.0, 0.0, 0.0])
    scale: float = 1.0
    clickable: bool = True
    infoTitle: Optional[str] = None
    infoText: Optional[str] = None
    paperId: Optional[str] = None
    citations: List[str] = Field(default_factory=list)


class SceneEdge(BaseModel):
    source: str
    target: str


class PipelineScene(BaseModel):
    title: str = ""
    nodes: List[SceneNode]
    edges: List[SceneEdge] = Field(default_factory=list)
    flow: List[str] = Field(default_factory=list)

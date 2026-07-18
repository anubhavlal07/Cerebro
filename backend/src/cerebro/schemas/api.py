"""Domain and request/response models for the HTTP API."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class SubQuestionModel(BaseModel):
    id: str
    question: str
    rationale: str
    specialist: Literal["web", "academic", "corpus"]


class FindingModel(BaseModel):
    id: str
    sub_question_id: str
    source: str
    title: str
    claim: str
    evidence: str
    confidence: float
    source_type: Literal["web", "academic", "corpus"] = "web"
    locator: str | None = None


class UnsupportedClaimModel(BaseModel):
    claim: str
    reason: str


class CritiqueModel(BaseModel):
    verdict: Literal["pass", "revise"]
    unsupported_claims: list[UnsupportedClaimModel] = Field(default_factory=list)
    notes: str = ""


class MessageModel(BaseModel):
    role: str
    content: str


class RunNodeMetrics(BaseModel):
    """Token/latency usage attributed to a single graph node within a run."""

    node: str
    tokens_in: int = 0
    tokens_out: int = 0
    latency_ms: float = 0.0


class RunMetrics(BaseModel):
    """Per-run token usage, estimated cost, and latency."""

    tokens_in: int = 0
    tokens_out: int = 0
    est_cost_usd: float = 0.0
    latency_ms: float = 0.0
    estimated: bool = False
    per_node: list[RunNodeMetrics] = Field(default_factory=list)


class StateValues(BaseModel):
    """A JSON-safe projection of the graph's ``ResearchState`` channels."""

    research_question: str | None = None
    plan: list[SubQuestionModel] = Field(default_factory=list)
    plan_approved: bool | None = None
    findings: list[FindingModel] = Field(default_factory=list)
    draft_report: str | None = None
    critique: CritiqueModel | None = None
    revision_count: int = 0
    human_decision: dict[str, Any] | None = None
    messages: list[MessageModel] = Field(default_factory=list)


class RunRequest(BaseModel):
    question: str = Field(min_length=1, description="The research question to investigate.")
    document_ids: list[str] | None = Field(
        default=None, description="Optional run scope: restrict corpus retrieval to these uploaded documents."
    )


class ResumeRequest(BaseModel):
    """A human decision that resumes an interrupted run."""

    action: Literal["approve", "edit", "reject", "request_changes"]
    plan: list[SubQuestionModel] | None = None
    draft: str | None = None
    note: str | None = None

    def to_decision(self) -> dict[str, Any]:
        decision: dict[str, Any] = {"action": self.action}
        if self.plan is not None:
            decision["plan"] = [p.model_dump() for p in self.plan]
        if self.draft is not None:
            decision["draft"] = self.draft
        if self.note is not None:
            decision["note"] = self.note
        return decision


class ForkRequest(BaseModel):
    """Fork a new branch from a past checkpoint, optionally editing state first."""

    checkpoint_id: str
    values: dict[str, Any] = Field(default_factory=dict, description="State edits to apply at the checkpoint.")
    as_node: str | None = Field(default=None, description="Attribute the edit to this node (for correct routing).")
    decision: ResumeRequest | None = Field(
        default=None, description="If the fork point awaits input, resume with this."
    )


class CreateThreadResponse(BaseModel):
    thread_id: str


class InterruptInfo(BaseModel):
    id: str
    kind: str
    value: dict[str, Any]


class StateResponse(BaseModel):
    thread_id: str
    checkpoint_id: str | None = None
    next: list[str] = Field(default_factory=list)
    interrupts: list[InterruptInfo] = Field(default_factory=list)
    values: StateValues = Field(default_factory=StateValues)


class CheckpointInfo(BaseModel):
    checkpoint_id: str
    created_at: str | None = None
    next: list[str] = Field(default_factory=list)
    awaiting_input: bool = False
    source: str | None = None
    values: StateValues = Field(default_factory=StateValues)


class HistoryResponse(BaseModel):
    thread_id: str
    checkpoints: list[CheckpointInfo] = Field(default_factory=list)


class ErrorResponse(BaseModel):
    """Structured error envelope."""

    error: str
    detail: str | None = None


class GraphNode(BaseModel):
    id: str


class GraphEdge(BaseModel):
    source: str
    target: str
    conditional: bool = False
    label: str | None = None


class GraphTopology(BaseModel):
    nodes: list[GraphNode] = Field(default_factory=list)
    edges: list[GraphEdge] = Field(default_factory=list)


class ExampleQuestions(BaseModel):
    """A freshly-sampled set of starter questions for the composer."""

    questions: list[str] = Field(default_factory=list)

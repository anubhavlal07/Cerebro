"""Domain and request/response models for the HTTP API."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

# --- Domain models (wire mirrors of the graph's TypedDicts) --------------------


class SubQuestionModel(BaseModel):
    id: str
    question: str
    rationale: str
    specialist: Literal["web", "academic"]


class FindingModel(BaseModel):
    id: str
    sub_question_id: str
    source: str
    title: str
    claim: str
    evidence: str
    confidence: float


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


# --- Requests ------------------------------------------------------------------


class RunRequest(BaseModel):
    question: str = Field(min_length=1, description="The research question to investigate.")


class ResumeRequest(BaseModel):
    """A human decision that resumes an interrupted run.

    ``plan``/``draft`` carry the *edited* state for edit-and-approve; they are folded
    back into the graph via ``Command(resume=...)``.
    """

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


# --- Responses -----------------------------------------------------------------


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


# --- Graph topology (so the UI renders the real graph, not a hardcoded guess) ---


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

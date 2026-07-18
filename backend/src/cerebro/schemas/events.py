"""Server-Sent Event models — the streaming half of the API contract."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field

from cerebro.schemas.api import CritiqueModel, FindingModel, RunMetrics, StateResponse
from cerebro.schemas.documents import IngestionStatus


class RunStartedEvent(BaseModel):
    type: Literal["run_started"] = "run_started"
    thread_id: str


class NodeEvent(BaseModel):
    """A node finished a step (its state delta was committed)."""

    type: Literal["node"] = "node"
    node: str
    namespace: list[str] = Field(default_factory=list)


class NodeStatusEvent(BaseModel):
    """A node reported progress while running (narration for the graph view)."""

    type: Literal["node_status"] = "node_status"
    node: str
    message: str


class FindingEvent(BaseModel):
    type: Literal["finding"] = "finding"
    finding: FindingModel


class TokenEvent(BaseModel):
    type: Literal["token"] = "token"
    text: str


class CritiqueEvent(BaseModel):
    type: Literal["critique"] = "critique"
    critique: CritiqueModel


class InterruptEvent(BaseModel):
    """The run paused at a HITL gate awaiting a decision."""

    type: Literal["interrupt"] = "interrupt"
    kind: Literal["plan", "draft", "final"]
    node: str
    payload: dict[str, Any]
    options: list[str] = Field(default_factory=list)


class MetricsEvent(BaseModel):
    """Per-run token usage, estimated cost, and latency."""

    type: Literal["run_metrics"] = "run_metrics"
    metrics: RunMetrics


class StateEvent(BaseModel):
    type: Literal["state"] = "state"
    state: StateResponse


class DocumentStatusEvent(BaseModel):
    """A document's ingestion pipeline advanced to a new stage."""

    type: Literal["document_status"] = "document_status"
    document_id: str
    status: IngestionStatus
    progress: float | None = None
    error: str | None = None


class DoneEvent(BaseModel):
    type: Literal["done"] = "done"
    thread_id: str
    checkpoint_id: str | None = None


class ErrorEvent(BaseModel):
    type: Literal["error"] = "error"
    message: str


AnyEvent = Annotated[
    RunStartedEvent
    | NodeEvent
    | NodeStatusEvent
    | FindingEvent
    | TokenEvent
    | CritiqueEvent
    | InterruptEvent
    | MetricsEvent
    | StateEvent
    | DocumentStatusEvent
    | DoneEvent
    | ErrorEvent,
    Field(discriminator="type"),
]

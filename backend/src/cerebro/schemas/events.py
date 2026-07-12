"""Server-Sent Event models — the streaming half of the API contract.

Each event carries a literal ``type`` so both sides can treat the stream as a
discriminated union. The union :data:`AnyEvent` is surfaced in the OpenAPI document
(via a schema-anchor endpoint) so the frontend gets generated TypeScript for it.
"""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field

from cerebro.schemas.api import CritiqueModel, FindingModel, StateResponse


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


class StateEvent(BaseModel):
    type: Literal["state"] = "state"
    state: StateResponse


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
    | StateEvent
    | DoneEvent
    | ErrorEvent,
    Field(discriminator="type"),
]

"""Convert LangGraph runtime objects into the JSON-safe API models."""

from __future__ import annotations

from typing import Any

from langchain_core.messages import BaseMessage
from langgraph.types import StateSnapshot

from cerebro.schemas.api import (
    CheckpointInfo,
    CritiqueModel,
    FindingModel,
    InterruptInfo,
    MessageModel,
    StateResponse,
    StateValues,
    SubQuestionModel,
)


def _text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(p.get("text", "") if isinstance(p, dict) else str(p) for p in content)
    return str(content)


def _message(msg: Any) -> MessageModel:
    if isinstance(msg, BaseMessage):
        return MessageModel(role=msg.type, content=_text(msg.content))
    if isinstance(msg, dict):
        return MessageModel(role=str(msg.get("role", "unknown")), content=_text(msg.get("content", "")))
    return MessageModel(role="unknown", content=str(msg))


def _finding(f: dict[str, Any]) -> FindingModel:
    """Map a graph ``Finding`` dict to the wire model."""
    return FindingModel(
        id=f["id"],
        sub_question_id=f["sub_question_id"],
        source=f["source"],
        title=f["title"],
        claim=f["claim"],
        evidence=f["evidence"],
        confidence=f["confidence"],
        source_type=f.get("source_type", "web"),
        locator=f.get("locator"),
    )


def to_state_values(values: dict[str, Any]) -> StateValues:
    critique = values.get("critique")
    return StateValues(
        research_question=values.get("research_question"),
        plan=[SubQuestionModel(**p) for p in values.get("plan", [])],
        plan_approved=values.get("plan_approved"),
        findings=[_finding(f) for f in values.get("findings", [])],
        draft_report=values.get("draft_report"),
        critique=CritiqueModel(**critique) if critique else None,
        revision_count=values.get("revision_count", 0),
        human_decision=values.get("human_decision"),
        messages=[_message(m) for m in values.get("messages", [])],
    )


def _checkpoint_id(snapshot: StateSnapshot) -> str | None:
    return snapshot.config.get("configurable", {}).get("checkpoint_id")


def to_state_response(thread_id: str, snapshot: StateSnapshot) -> StateResponse:
    return StateResponse(
        thread_id=thread_id,
        checkpoint_id=_checkpoint_id(snapshot),
        next=list(snapshot.next),
        interrupts=[
            InterruptInfo(id=str(i.id), kind=str(i.value.get("kind", "?")), value=dict(i.value))
            for i in snapshot.interrupts
            if isinstance(i.value, dict)
        ],
        values=to_state_values(snapshot.values),
    )


def to_checkpoint_info(snapshot: StateSnapshot) -> CheckpointInfo:
    return CheckpointInfo(
        checkpoint_id=_checkpoint_id(snapshot) or "",
        created_at=snapshot.created_at,
        next=list(snapshot.next),
        awaiting_input=bool(snapshot.interrupts) or bool(snapshot.next),
        source=(snapshot.metadata or {}).get("source"),
        values=to_state_values(snapshot.values),
    )

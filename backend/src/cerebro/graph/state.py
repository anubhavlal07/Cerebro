"""Typed state for the Cerebro research graph."""

from __future__ import annotations

from typing import Annotated, Literal, NotRequired, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages

Specialist = Literal["web", "academic", "corpus"]
"""Which specialist agent should answer a sub-question."""


class SubQuestion(TypedDict):
    """A single unit of the research plan, routed to one specialist."""

    id: str
    question: str
    rationale: str
    specialist: Specialist


class Finding(TypedDict):
    """A piece of evidence gathered by a specialist, keyed to a sub-question."""

    id: str
    sub_question_id: str
    source: str
    title: str
    claim: str
    evidence: str
    confidence: float
    source_type: NotRequired[Literal["web", "academic", "corpus"]]
    locator: NotRequired[str | None]


class UnsupportedClaim(TypedDict):
    """A statement in the draft the critic could not ground in the findings."""

    claim: str
    reason: str


class Critique(TypedDict):
    """The critic's verdict on a draft report."""

    verdict: Literal["pass", "revise"]
    unsupported_claims: list[UnsupportedClaim]
    notes: str


def merge_findings(existing: list[Finding] | None, new: list[Finding] | None) -> list[Finding]:
    """Reduce two finding lists into one, de-duplicated by ``(source, claim)``."""
    merged: dict[tuple[str, str], Finding] = {}
    for finding in [*(existing or []), *(new or [])]:
        key = (finding["source"], finding["claim"])
        current = merged.get(key)
        if current is None or finding["confidence"] > current["confidence"]:
            merged[key] = finding
    return list(merged.values())


class ResearchState(TypedDict, total=False):
    """Top-level state for a Cerebro research session."""

    research_question: str
    plan: list[SubQuestion]
    plan_approved: bool
    findings: Annotated[list[Finding], merge_findings]
    draft_report: str
    critique: Critique
    revision_count: int
    human_decision: dict[str, object]
    messages: Annotated[list[AnyMessage], add_messages]
    document_ids: NotRequired[list[str]]


class TeamState(TypedDict, total=False):
    """State for the hierarchical ``research_team`` subgraph."""

    research_question: str
    plan: list[SubQuestion]
    findings: Annotated[list[Finding], merge_findings]
    document_ids: NotRequired[list[str]]


class SpecialistTask(TypedDict):
    """The per-invocation payload handed to a specialist via the ``Send`` API."""

    research_question: str
    sub_question: SubQuestion
    document_ids: NotRequired[list[str]]

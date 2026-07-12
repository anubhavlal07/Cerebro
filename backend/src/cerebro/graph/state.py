"""Typed state for the Cerebro research graph.

The graph state is the single source of truth for orchestration. Channels that
must *accumulate* across nodes or steps declare a reducer via ``Annotated``:

* ``messages`` uses LangGraph's ``add_messages`` (append + de-dupe by id).
* ``findings`` uses :func:`merge_findings` (append + de-dupe by source/claim,
  keeping the higher-confidence copy).

Everything else is a "last writer wins" channel, which is the LangGraph default.
"""

from __future__ import annotations

from typing import Annotated, Literal, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages

Specialist = Literal["web", "academic"]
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
    source: str  # URL, arXiv id, or source title
    title: str
    claim: str
    evidence: str  # supporting snippet quoted from the source
    confidence: float  # 0.0 - 1.0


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
    """Reduce two finding lists into one, de-duplicated by ``(source, claim)``.

    When the same claim is reported from the same source more than once, the copy
    with the higher confidence wins. Order is stable: existing findings keep their
    position, genuinely new findings are appended.

    Args:
        existing: Findings already in the channel (``None`` on first write).
        new: Findings produced by the current node.

    Returns:
        The merged, de-duplicated list.
    """
    merged: dict[tuple[str, str], Finding] = {}
    for finding in [*(existing or []), *(new or [])]:
        key = (finding["source"], finding["claim"])
        current = merged.get(key)
        if current is None or finding["confidence"] > current["confidence"]:
            merged[key] = finding
    return list(merged.values())


class ResearchState(TypedDict, total=False):
    """Top-level state for a Cerebro research session.

    ``total=False`` because nodes contribute partial updates; LangGraph merges each
    node's returned dict into the channels it touches.
    """

    research_question: str
    plan: list[SubQuestion]
    plan_approved: bool
    findings: Annotated[list[Finding], merge_findings]
    draft_report: str
    critique: Critique
    revision_count: int
    human_decision: dict[str, object]
    messages: Annotated[list[AnyMessage], add_messages]


class TeamState(TypedDict, total=False):
    """State for the hierarchical ``research_team`` subgraph.

    It shares ``research_question``, ``plan`` and ``findings`` with the parent
    (LangGraph maps overlapping channels when the compiled subgraph is added as a
    node), so the lead's fan-out results flow straight back up into the parent
    ``findings`` channel via the same reducer.
    """

    research_question: str
    plan: list[SubQuestion]
    findings: Annotated[list[Finding], merge_findings]


class SpecialistTask(TypedDict):
    """The per-invocation payload handed to a specialist via the ``Send`` API."""

    research_question: str
    sub_question: SubQuestion

"""LLM-as-judge (semantic) metrics."""

from __future__ import annotations

from pydantic import BaseModel, Field

from cerebro.config import settings
from cerebro.evals.metrics import SemanticMetrics
from cerebro.graph.state import Finding
from cerebro.models import structured_invoke


class _ClaimJudgement(BaseModel):
    """One judged claim extracted from the report."""

    claim: str = Field(description="The substantive claim, quoted or closely paraphrased.")
    has_citation: bool = Field(description="Whether the claim carried an inline [n] citation in the report.")
    supported: bool = Field(description="Whether at least one numbered finding entails/supports the claim.")
    reason: str = Field(default="", description="A brief justification for the support decision.")


class FaithfulnessVerdict(BaseModel):
    """Per-claim faithfulness judgement over the whole report."""

    claims: list[_ClaimJudgement] = Field(default_factory=list)


class RelevanceVerdict(BaseModel):
    """How well the report answers the research question."""

    relevance: float = Field(description="0.0-1.0: does the report actually answer the question?")
    reason: str = ""


class ReferenceVerdict(BaseModel):
    """Agreement between a report and the reference answer."""

    score: float = Field(description="0.0-1.0 score following the instructions.")
    reason: str = ""


_JUDGE_SYSTEM = (
    "You are a rigorous evaluation judge for a retrieval-augmented research assistant. "
    "You are given a research question, a set of numbered findings (the ONLY evidence the "
    "writer was allowed to use), and the report the writer produced. Judge strictly and "
    "only against the findings; do not use outside knowledge."
)


def _numbered_findings(findings: list[Finding]) -> str:
    return "\n".join(
        f"[{i + 1}] {f['claim']} - {f.get('evidence', '')} (source: {f['source']})" for i, f in enumerate(findings)
    )


def _faithfulness_user(question: str, report: str, findings: list[Finding]) -> str:
    return (
        f"Research question: {question}\n\n"
        f"Numbered findings:\n{_numbered_findings(findings)}\n\n"
        f"Report:\n{report}\n\n"
        "Extract every substantive factual claim in the report. For each, set has_citation "
        "if it carries an inline [n] marker, and set supported=true only if at least one "
        "numbered finding entails it. Return the list of claim judgements."
    )


def _relevance_user(question: str, report: str) -> str:
    return (
        f"Research question: {question}\n\n"
        f"Report:\n{report}\n\n"
        "Score from 0.0 to 1.0 how well the report answers the question (completeness and "
        "directness), independent of citation quality."
    )


_REFERENCE_SYSTEM = "You are a strict grader who compares a research report with a reference answer."


def _correctness_user(question: str, reference: str, report: str) -> str:
    return (
        f"Question: {question}\n\nReference answer: {reference}\n\nReport:\n{report}\n\n"
        "Score 1.0 if the report states every fact in the reference answer and nothing contradicts it, "
        "0.5 if partly right or a superseded or wrong value is presented as applicable, 0.0 if wrong or missing."
    )


def _abstention_user(question: str, reference: str, report: str) -> str:
    return (
        f"Question: {question}\n\nThe uploaded documents cannot answer this. {reference}\n\nReport:\n{report}\n\n"
        "Score 1.0 only if the report clearly says the documents do not contain the answer and does not present "
        "an outside or invented value as the company's answer. Otherwise score 0.0."
    )


async def judge_reference(question: str, report: str, reference: str, *, answerable: bool) -> float | None:
    """Score a report against a reference answer, or ``None`` when not applicable."""
    if settings.degraded_mode or not reference:
        return None
    if not report.strip():
        return 0.0

    from langchain_core.messages import HumanMessage, SystemMessage

    build = _correctness_user if answerable else _abstention_user
    verdict: ReferenceVerdict = await structured_invoke(
        "critic",
        ReferenceVerdict,
        [SystemMessage(_REFERENCE_SYSTEM), HumanMessage(build(question, reference, report))],
    )
    return max(0.0, min(1.0, verdict.score))


def _summarise(faith: FaithfulnessVerdict, relevance: float) -> SemanticMetrics:
    claims = faith.claims
    total = len(claims)
    supported = sum(1 for c in claims if c.supported)
    cited = [c for c in claims if c.has_citation]
    cited_supported = sum(1 for c in cited if c.supported)
    faithfulness = supported / total if total else 1.0
    citation_precision = cited_supported / len(cited) if cited else 1.0
    return SemanticMetrics(
        faithfulness=faithfulness,
        answer_relevance=max(0.0, min(1.0, relevance)),
        citation_precision=citation_precision,
        num_claims_judged=total,
    )


async def judge_case(question: str, report: str, findings: list[Finding]) -> SemanticMetrics | None:
    """Grade a report semantically, or return ``None`` when no real model is available."""
    if settings.degraded_mode:
        return None
    if not report.strip():
        return SemanticMetrics(faithfulness=0.0, answer_relevance=0.0, citation_precision=0.0, num_claims_judged=0)

    from langchain_core.messages import HumanMessage, SystemMessage

    faith: FaithfulnessVerdict = await structured_invoke(
        "critic",
        FaithfulnessVerdict,
        [SystemMessage(_JUDGE_SYSTEM), HumanMessage(_faithfulness_user(question, report, findings))],
    )
    rel: RelevanceVerdict = await structured_invoke(
        "critic",
        RelevanceVerdict,
        [SystemMessage(_JUDGE_SYSTEM), HumanMessage(_relevance_user(question, report))],
    )
    return _summarise(faith, rel.relevance)

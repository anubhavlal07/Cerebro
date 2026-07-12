"""The "brain" behind each node.

Every function here has two paths: a real path that calls the configured LLM, and a
deterministic offline path used in degraded mode. Nodes stay thin by delegating all
model/tool work to these functions. Structured-output calls only ever run on the real
path (the fake model can't do tool-calling).
"""

from __future__ import annotations

import hashlib
from typing import Literal

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from cerebro.config import settings
from cerebro.graph import prompts
from cerebro.graph.state import (
    Critique,
    Finding,
    Specialist,
    SpecialistTask,
    SubQuestion,
    UnsupportedClaim,
)
from cerebro.graph.stream import emit
from cerebro.logging import get_logger
from cerebro.models import FakeStreamingChatModel, get_model, structured_invoke
from cerebro.tools.academic import get_academic_tool
from cerebro.tools.search import SearchResult, SearchTool, get_search_tool

logger = get_logger("cerebro.graph.reasoning")

# --- Pydantic schemas for structured LLM output (real path only) ---------------


class _PlanItem(BaseModel):
    question: str = Field(description="A focused sub-question.")
    rationale: str = Field(description="Why this sub-question matters.")
    specialist: Specialist = Field(description="'web' or 'academic'.")


class _Plan(BaseModel):
    sub_questions: list[_PlanItem]


class _ExtractedFinding(BaseModel):
    claim: str
    evidence: str
    source: str
    confidence: float


class _Extraction(BaseModel):
    findings: list[_ExtractedFinding]


class _UnsupportedClaim(BaseModel):
    claim: str
    reason: str


class _Critique(BaseModel):
    verdict: str = Field(description="'pass' or 'revise'.")
    unsupported_claims: list[_UnsupportedClaim] = Field(default_factory=list)
    notes: str = ""


# --- Small deterministic id helpers --------------------------------------------


def _sid(question: str, index: int) -> str:
    return "sq_" + hashlib.sha256(f"{question}|{index}".encode()).hexdigest()[:8]


def _fid(sub_question_id: str, source: str, claim: str) -> str:
    return "f_" + hashlib.sha256(f"{sub_question_id}|{source}|{claim}".encode()).hexdigest()[:8]


# --- Planner --------------------------------------------------------------------


async def make_plan(question: str) -> list[SubQuestion]:
    """Decompose ``question`` into a routed research plan."""
    if settings.degraded_mode:
        return _mock_plan(question)

    plan: _Plan = await structured_invoke(
        "planner",
        _Plan,
        [SystemMessage(prompts.PLANNER_SYSTEM), HumanMessage(prompts.planner_user(question))],
    )
    return [
        SubQuestion(
            id=_sid(question, i),
            question=item.question,
            rationale=item.rationale,
            specialist=item.specialist if item.specialist in ("web", "academic") else "web",
        )
        for i, item in enumerate(plan.sub_questions)
    ]


def _mock_plan(question: str) -> list[SubQuestion]:
    topic = question.strip().rstrip("?").strip()
    blueprint: list[tuple[str, str, Specialist]] = [
        (f"What is the current state of the art in {topic}?", "Establish the baseline landscape.", "web"),
        (f"What do recent papers report about {topic}?", "Ground claims in peer-reviewed work.", "academic"),
        (f"What are the main practical trade-offs in {topic}?", "Surface engineering constraints.", "web"),
        (f"What open problems remain in {topic}?", "Identify gaps and future directions.", "academic"),
    ]
    return [
        SubQuestion(id=_sid(question, i), question=q, rationale=r, specialist=s)
        for i, (q, r, s) in enumerate(blueprint)
    ]


# --- Specialists ----------------------------------------------------------------


def _get_tool(specialist: Specialist) -> SearchTool:
    return get_academic_tool() if specialist == "academic" else get_search_tool()


def _sources_block(results: list[SearchResult]) -> str:
    return "\n".join(f"[{i + 1}] {r.title} ({r.url})\n{r.snippet}" for i, r in enumerate(results))


async def run_specialist(task: SpecialistTask) -> list[Finding]:
    """Gather grounded findings for one sub-question, emitting each as it arrives.

    A single specialist's failure (a flaky search API, a rate limit, an extraction
    error) must never crash the whole run: on any error we log it, tell the UI, and
    return no findings so the team continues with whatever the other specialists found.
    """
    sub = task["sub_question"]
    agent = "academic_agent" if sub["specialist"] == "academic" else "web_search_agent"
    tool = _get_tool(sub["specialist"])
    max_results = settings.academic_max_results if sub["specialist"] == "academic" else settings.search_max_results

    try:
        results = await tool.search(sub["question"], max_results)
        if settings.degraded_mode:
            findings = _mock_findings(sub, results)
        else:
            findings = await _extract_findings(task["research_question"], sub, results)
    except Exception as exc:
        logger.warning("specialist.failed", agent=agent, tool=tool.name, sub_question=sub["id"], error=str(exc))
        emit("note", node=agent, message=f"{tool.name} was unavailable for this sub-question; continuing without it.")
        return []

    for finding in findings:
        emit("finding", finding=finding)
    return findings


def _mock_findings(sub: SubQuestion, results: list[SearchResult]) -> list[Finding]:
    findings: list[Finding] = []
    for r in results:
        claim = r.title
        findings.append(
            Finding(
                id=_fid(sub["id"], r.url, claim),
                sub_question_id=sub["id"],
                source=r.url,
                title=r.title,
                claim=claim,
                evidence=r.snippet,
                confidence=r.score,
            )
        )
    return findings


async def _extract_findings(question: str, sub: SubQuestion, results: list[SearchResult]) -> list[Finding]:
    if not results:
        return []
    extraction: _Extraction = await structured_invoke(
        "specialist",
        _Extraction,
        [
            SystemMessage(prompts.SPECIALIST_SYSTEM),
            HumanMessage(prompts.specialist_user(question, sub["question"], _sources_block(results))),
        ],
    )
    url_by_index = {str(i + 1): r.url for i, r in enumerate(results)}
    title_by_url = {r.url: r.title for r in results}
    findings: list[Finding] = []
    for ef in extraction.findings:
        source = url_by_index.get(ef.source.strip("[]"), ef.source)
        findings.append(
            Finding(
                id=_fid(sub["id"], source, ef.claim),
                sub_question_id=sub["id"],
                source=source,
                title=title_by_url.get(source, sub["question"]),
                claim=ef.claim,
                evidence=ef.evidence,
                confidence=max(0.0, min(1.0, ef.confidence)),
            )
        )
    return findings


# --- Synthesizer ----------------------------------------------------------------


def _numbered_findings(findings: list[Finding]) -> str:
    return "\n".join(
        f"[{i + 1}] {f['claim']} — {f['title']} ({f['source']}) [conf {f['confidence']:.2f}]"
        for i, f in enumerate(findings)
    )


def synthesizer_model_and_messages(question: str, findings: list[Finding]) -> tuple[BaseChatModel, list[BaseMessage]]:
    """Return the model + messages to stream for the draft report.

    In degraded mode this returns a fake model preloaded with a deterministic,
    fully-grounded report so streaming behaves identically to the real path.
    """
    findings_block = _numbered_findings(findings)
    messages: list[BaseMessage] = [
        SystemMessage(prompts.SYNTHESIZER_SYSTEM),
        HumanMessage(prompts.synthesizer_user(question, findings_block)),
    ]
    if settings.degraded_mode:
        return FakeStreamingChatModel(text=build_report(question, findings)), messages
    return get_model("synthesizer"), messages


def build_report(question: str, findings: list[Finding]) -> str:
    """Deterministically compose a cited markdown report from findings (offline path)."""
    topic = question.strip().rstrip("?").strip()
    lines: list[str] = [f"# {topic.capitalize()}\n"]
    lines.append(
        f"**Summary.** This report synthesizes {len(findings)} findings gathered by the research "
        f"team to answer: *{question}* The evidence below is drawn from web and academic sources, "
        f"each mapped to a numbered citation.\n"
    )
    if not findings:
        lines.append("_No findings were gathered, so no grounded answer can be given yet._\n")
        return "\n".join(lines)

    lines.append("## Key findings\n")
    for i, f in enumerate(findings):
        lines.append(f"- {f['claim']} [{i + 1}]. {f['evidence']}")
    lines.append("\n## Assessment\n")
    lines.append(
        "Taken together, the sources broadly agree on the central claims, with higher-confidence "
        "findings concentrated in the peer-reviewed material. Remaining uncertainty is noted where "
        "confidence is lower.\n"
    )
    lines.append("## Citations\n")
    for i, f in enumerate(findings):
        lines.append(f"[{i + 1}] {f['title']} — {f['source']}")
    return "\n".join(lines)


# --- Critic ---------------------------------------------------------------------


async def critique(question: str, draft: str, findings: list[Finding], revision_count: int) -> Critique:
    """Verify each claim in ``draft`` against ``findings``."""
    if settings.degraded_mode:
        return _mock_critique(findings, revision_count)

    result: _Critique = await structured_invoke(
        "critic",
        _Critique,
        [
            SystemMessage(prompts.CRITIC_SYSTEM),
            HumanMessage(prompts.critic_user(question, draft, _numbered_findings(findings))),
        ],
    )
    verdict: Literal["pass", "revise"] = "revise" if result.verdict.lower().startswith("rev") else "pass"
    return Critique(
        verdict=verdict,
        unsupported_claims=[UnsupportedClaim(claim=u.claim, reason=u.reason) for u in result.unsupported_claims],
        notes=result.notes,
    )


def _mock_critique(findings: list[Finding], revision_count: int) -> Critique:
    # Flag one weak claim on the first pass so the critic->team loop is visible on
    # stage, then pass on the next pass. Deterministic and bounded.
    if revision_count == 0 and findings:
        weakest = min(findings, key=lambda f: f["confidence"])
        return Critique(
            verdict="revise",
            unsupported_claims=[
                UnsupportedClaim(
                    claim=weakest["claim"],
                    reason="Confidence is low and only a single source supports this claim.",
                )
            ],
            notes="One claim needs stronger support; sending the team back for another pass.",
        )
    return Critique(verdict="pass", unsupported_claims=[], notes="All claims are grounded in findings.")

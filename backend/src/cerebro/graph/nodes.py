"""Parent-graph nodes: the planner supervisor, three HITL gates, synthesizer, bounded critic loop, and finalizer."""

from __future__ import annotations

from typing import Literal

from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.runnables import RunnableConfig
from langgraph.constants import END
from langgraph.types import Command, interrupt

from cerebro.config import settings
from cerebro.corpus import get_corpus_store
from cerebro.graph.reasoning import critique, make_plan, synthesizer_model_and_messages
from cerebro.graph.state import ResearchState
from cerebro.graph.stream import emit
from cerebro.logging import get_logger, log_resume

logger = get_logger("cerebro.graph.nodes")


async def _corpus_available(document_ids: list[str] | None) -> bool:
    """Whether document-grounded retrieval is possible for this run."""
    if document_ids is not None:
        return bool(document_ids)
    try:
        docs = await get_corpus_store().list_documents()
    except Exception:
        return False
    return any(doc.status == "ready" for doc in docs)


def _thread_id(config: RunnableConfig) -> str:
    return str(config.get("configurable", {}).get("thread_id", "?"))


def _text(content: object) -> str:
    """Coerce a message chunk's content (str or list of blocks) to text."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(part.get("text", "") if isinstance(part, dict) else str(part) for part in content)
    return str(content)


async def planner(state: ResearchState) -> dict[str, object]:
    """Decompose the question into a routed research plan."""
    question = state["research_question"]
    document_ids = state.get("document_ids")
    corpus_available = await _corpus_available(document_ids)
    emit("note", node="planner", message="Decomposing the question into a research plan.")
    plan = await make_plan(question, corpus_available=corpus_available, document_ids=document_ids)
    logger.info("planner.plan", count=len(plan), corpus_available=corpus_available)
    return {
        "plan": plan,
        "plan_approved": False,
        "revision_count": 0,
        "messages": [AIMessage(content=f"Proposed a {len(plan)}-part research plan.")],
    }


async def plan_gate(state: ResearchState, config: RunnableConfig) -> Command[Literal["planner", "research_team"]]:
    """HITL gate #1 — approve / edit-and-approve / reject the plan."""
    decision = interrupt(
        {
            "kind": "plan",
            "question": "Approve the research plan?",
            "plan": state["plan"],
            "options": ["approve", "edit", "reject"],
        }
    )
    action = str(decision.get("action", "approve"))
    log_resume(_thread_id(config), kind="plan", action=action)

    if action == "reject":
        return Command(goto="planner", update={"plan_approved": False, "human_decision": decision})

    edited_plan = decision.get("plan") or state["plan"]
    return Command(
        goto="research_team",
        update={"plan_approved": True, "plan": edited_plan, "human_decision": decision},
    )


async def synthesizer(state: ResearchState) -> dict[str, object]:
    """Draft a cited report from the findings, streaming tokens as they are produced."""
    question = state["research_question"]
    findings = state.get("findings", [])
    revision = state.get("revision_count", 0)
    emit(
        "note",
        node="synthesizer",
        message=("Revising the report." if revision else "Drafting the report from findings."),
    )
    model, messages = synthesizer_model_and_messages(question, findings)
    chunks: list[str] = []
    async for chunk in model.astream(messages):
        piece = _text(chunk.content)
        if piece:
            chunks.append(piece)
            emit("report_token", text=piece)
    draft = "".join(chunks)
    logger.info("synthesizer.draft", chars=len(draft), revision=revision)
    return {"draft_report": draft, "messages": [AIMessage(content="Draft report ready for review.")]}


def route_after_synth(state: ResearchState) -> Literal["draft_gate", "critic"]:
    """First draft goes to the human gate; revisions skip straight to the critic."""
    return "critic" if state.get("revision_count", 0) > 0 else "draft_gate"


async def draft_gate(state: ResearchState, config: RunnableConfig) -> Command[Literal["research_team", "critic"]]:
    """HITL gate #2 — review / edit the draft before verification."""
    decision = interrupt(
        {
            "kind": "draft",
            "question": "Review the draft report before verification.",
            "draft": state.get("draft_report", ""),
            "options": ["approve", "edit", "reject"],
        }
    )
    action = str(decision.get("action", "approve"))
    log_resume(_thread_id(config), kind="draft", action=action)

    if action == "reject":
        return Command(goto="research_team", update={"human_decision": decision})

    edited_draft = decision.get("draft") or state.get("draft_report", "")
    return Command(goto="critic", update={"draft_report": edited_draft, "human_decision": decision})


async def critic(state: ResearchState) -> dict[str, object]:
    """Verify each claim against the findings; flag unsupported statements."""
    question = state["research_question"]
    draft = state.get("draft_report", "")
    findings = state.get("findings", [])
    revision = state.get("revision_count", 0)
    emit("note", node="critic", message="Verifying claims against findings.")
    result = await critique(question, draft, findings, revision)
    emit("critique", critique=result)
    logger.info("critic.verdict", verdict=result["verdict"], flagged=len(result["unsupported_claims"]))
    return {"critique": result, "revision_count": revision + 1}


def route_after_critic(state: ResearchState) -> Literal["synthesizer", "finalize"]:
    """Loop back to re-draft if verification failed and we're under the revision bound."""
    crit = state.get("critique")
    revision = state.get("revision_count", 0)
    if crit and crit["verdict"] == "revise" and revision <= settings.max_revisions:
        return "synthesizer"
    return "finalize"


async def finalize(state: ResearchState, config: RunnableConfig) -> Command[str]:
    """HITL gate #3 — final approval, then emit the finished report."""
    decision = interrupt(
        {
            "kind": "final",
            "question": "Approve the final report?",
            "report": state.get("draft_report", ""),
            "critique": state.get("critique"),
            "options": ["approve", "request_changes"],
        }
    )
    action = str(decision.get("action", "approve"))
    log_resume(_thread_id(config), kind="final", action=action)

    if action == "request_changes":
        return Command(goto="synthesizer", update={"human_decision": decision, "revision_count": 0})

    messages: list[BaseMessage] = [AIMessage(content="Report approved and finalized.")]
    return Command(goto=END, update={"human_decision": decision, "messages": messages})

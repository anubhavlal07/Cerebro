"""The hierarchical ``research_team`` subgraph."""

from __future__ import annotations

from typing import Any

from langgraph.constants import END, START
from langgraph.graph import StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Send

from cerebro.graph.reasoning import run_specialist
from cerebro.graph.state import SpecialistTask, SubQuestion, TeamState
from cerebro.graph.stream import emit
from cerebro.logging import get_logger

logger = get_logger("cerebro.graph.team")

WEB_AGENT = "web_search_agent"
ACADEMIC_AGENT = "academic_agent"
CORPUS_AGENT = "corpus_agent"


async def lead(state: TeamState) -> dict[str, object]:
    """Team lead: announces the fan-out. Routing itself happens on the edge."""
    plan = state.get("plan", [])
    emit("note", node="lead", message=f"Dispatching {len(plan)} sub-questions to specialists.")
    logger.info("team.dispatch", count=len(plan))
    return {}


def route_to_specialists(state: TeamState) -> list[Send]:
    """Map step: one ``Send`` per sub-question, routed to the right specialist."""
    question = state.get("research_question", "")
    document_ids = state.get("document_ids")
    sends: list[Send] = []
    for sub in state.get("plan", []):
        if sub["specialist"] == "corpus":
            target = CORPUS_AGENT
        elif sub["specialist"] == "academic":
            target = ACADEMIC_AGENT
        else:
            target = WEB_AGENT
        task: SpecialistTask = {"research_question": question, "sub_question": sub}
        if document_ids:
            task["document_ids"] = document_ids
        sends.append(Send(target, task))
    return sends


async def _work(task: SpecialistTask, agent: str) -> dict[str, object]:
    sub: SubQuestion = task["sub_question"]
    emit("note", node=agent, message=f"Researching: {sub['question']}")
    findings = await run_specialist(task)
    logger.info("specialist.findings", agent=agent, sub_question=sub["id"], count=len(findings))
    return {"findings": findings}


async def web_search_agent(task: SpecialistTask) -> dict[str, object]:
    """Specialist: answers 'web' sub-questions via the web search tool."""
    return await _work(task, WEB_AGENT)


async def academic_agent(task: SpecialistTask) -> dict[str, object]:
    """Specialist: answers 'academic' sub-questions via the arXiv tool."""
    return await _work(task, ACADEMIC_AGENT)


async def corpus_agent(task: SpecialistTask) -> dict[str, object]:
    """Specialist: answers 'corpus' sub-questions via the uploaded-document retriever."""
    return await _work(task, CORPUS_AGENT)


async def reduce(state: TeamState) -> dict[str, object]:
    """Reduce step: findings are already merged/de-duped by the channel reducer."""
    findings = state.get("findings", [])
    emit("note", node="reduce", message=f"Collected {len(findings)} de-duplicated findings.")
    logger.info("team.reduce", count=len(findings))
    return {}


def build_research_team() -> CompiledStateGraph[Any, Any, Any, Any]:
    """Build and compile the hierarchical research-team subgraph."""
    builder = StateGraph(TeamState)
    builder.add_node("lead", lead)
    builder.add_node(WEB_AGENT, web_search_agent)  # type: ignore[arg-type]
    builder.add_node(ACADEMIC_AGENT, academic_agent)  # type: ignore[arg-type]
    builder.add_node(CORPUS_AGENT, corpus_agent)  # type: ignore[arg-type]
    builder.add_node("reduce", reduce)

    builder.add_edge(START, "lead")
    builder.add_conditional_edges("lead", route_to_specialists, [WEB_AGENT, ACADEMIC_AGENT, CORPUS_AGENT])
    builder.add_edge(WEB_AGENT, "reduce")
    builder.add_edge(ACADEMIC_AGENT, "reduce")
    builder.add_edge(CORPUS_AGENT, "reduce")
    builder.add_edge("reduce", END)
    return builder.compile()

"""Start a run and resume from an interrupt — both stream over SSE."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from langchain_core.messages import HumanMessage
from langchain_core.runnables import RunnableConfig
from langgraph.types import Command
from sse_starlette import EventSourceResponse

from cerebro.api.deps import GraphDep
from cerebro.api.limits import limit_runs, limit_steps
from cerebro.api.stream import event_stream
from cerebro.logging import get_logger
from cerebro.schemas.api import ResumeRequest, RunRequest

router = APIRouter(prefix="/threads", tags=["runs"])
logger = get_logger("cerebro.api.runs")


@router.post("/{thread_id}/runs", dependencies=[Depends(limit_runs)])
async def start_run(thread_id: str, body: RunRequest, graph: GraphDep) -> EventSourceResponse:
    """Start (or restart) a research run for ``thread_id`` and stream its events."""
    logger.info("run.start", thread_id=thread_id, document_ids=len(body.document_ids or []))
    config: RunnableConfig = {"configurable": {"thread_id": thread_id}}
    graph_input: Any = {"research_question": body.question, "messages": [HumanMessage(content=body.question)]}
    if body.document_ids:
        graph_input["document_ids"] = body.document_ids
    return EventSourceResponse(event_stream(graph, graph_input, config, thread_id, new_run=True))


@router.post("/{thread_id}/resume", dependencies=[Depends(limit_steps)])
async def resume_run(thread_id: str, body: ResumeRequest, graph: GraphDep) -> EventSourceResponse:
    """Resume an interrupted run with a human decision (and any edited state)."""
    logger.info("run.resume", thread_id=thread_id, action=body.action)
    config: RunnableConfig = {"configurable": {"thread_id": thread_id}}
    graph_input: Any = Command(resume=body.to_decision())
    return EventSourceResponse(event_stream(graph, graph_input, config, thread_id))

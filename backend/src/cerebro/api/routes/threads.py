"""Thread lifecycle, state inspection, checkpoint history, and forking."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter
from langchain_core.runnables import RunnableConfig
from langgraph.types import Command
from sse_starlette import EventSourceResponse

from cerebro.api.deps import GraphDep
from cerebro.api.stream import event_stream
from cerebro.logging import get_logger
from cerebro.schemas.api import (
    CreateThreadResponse,
    ForkRequest,
    HistoryResponse,
    StateResponse,
)
from cerebro.schemas.convert import to_checkpoint_info, to_state_response

router = APIRouter(prefix="/threads", tags=["threads"])
logger = get_logger("cerebro.api.threads")


@router.post("", response_model=CreateThreadResponse, status_code=201)
async def create_thread() -> CreateThreadResponse:
    """Create a new research session and return its ``thread_id``."""
    thread_id = f"thread-{uuid.uuid4().hex[:12]}"
    logger.info("thread.created", thread_id=thread_id)
    return CreateThreadResponse(thread_id=thread_id)


@router.get("/{thread_id}/state", response_model=StateResponse)
async def get_state(thread_id: str, graph: GraphDep) -> StateResponse:
    """Return the current graph state for a thread."""
    config: RunnableConfig = {"configurable": {"thread_id": thread_id}}
    snapshot = await graph.aget_state(config)
    return to_state_response(thread_id, snapshot)


@router.get("/{thread_id}/history", response_model=HistoryResponse)
async def get_history(thread_id: str, graph: GraphDep) -> HistoryResponse:
    """Return the checkpoint history (newest first) for the time-travel timeline."""
    config: RunnableConfig = {"configurable": {"thread_id": thread_id}}
    checkpoints = [to_checkpoint_info(snap) async for snap in graph.aget_state_history(config)]
    return HistoryResponse(thread_id=thread_id, checkpoints=checkpoints)


@router.post("/{thread_id}/fork")
async def fork(thread_id: str, body: ForkRequest, graph: GraphDep) -> EventSourceResponse:
    """Branch from a past checkpoint: apply state edits, then stream the continuation."""
    base_config: RunnableConfig = {
        "configurable": {"thread_id": thread_id, "checkpoint_id": body.checkpoint_id, "checkpoint_ns": ""}
    }
    fork_config = await graph.aupdate_state(base_config, body.values, as_node=body.as_node)
    logger.info("thread.forked", thread_id=thread_id, from_checkpoint=body.checkpoint_id)
    graph_input: Any = Command(resume=body.decision.to_decision()) if body.decision else None
    return EventSourceResponse(event_stream(graph, graph_input, fork_config, thread_id))

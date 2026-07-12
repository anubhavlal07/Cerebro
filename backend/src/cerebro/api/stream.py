"""Translate a LangGraph run into a stream of typed Server-Sent Events.

The parent graph is streamed with ``stream_mode=["updates", "custom"]`` and
``subgraphs=True``, so each event is a ``(namespace, mode, data)`` triple:

* ``updates`` → per-node state deltas, plus the special ``__interrupt__`` marker
  when a HITL gate pauses the run;
* ``custom`` → the domain events nodes emit via the stream writer (``note``,
  ``finding``, ``report_token``, ``critique``).

After the run yields (finishes or pauses), a final ``state`` snapshot is emitted, and
``done`` iff the graph reached the end.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

from langchain_core.runnables import RunnableConfig
from langgraph.graph.state import CompiledStateGraph

from cerebro.logging import get_logger
from cerebro.schemas.api import CritiqueModel, FindingModel
from cerebro.schemas.convert import to_state_response
from cerebro.schemas.events import (
    CritiqueEvent,
    DoneEvent,
    ErrorEvent,
    FindingEvent,
    InterruptEvent,
    NodeEvent,
    NodeStatusEvent,
    RunStartedEvent,
    StateEvent,
    TokenEvent,
)

logger = get_logger("cerebro.api.stream")

_KIND_TO_NODE = {"plan": "plan_gate", "draft": "draft_gate", "final": "finalize"}


def _sse(event: Any) -> dict[str, str]:
    """Format a Pydantic event model as an sse-starlette dict."""
    return {"event": event.type, "data": event.model_dump_json()}


async def event_stream(
    graph: CompiledStateGraph[Any, Any, Any, Any],
    graph_input: Any,
    run_config: RunnableConfig,
    thread_id: str,
) -> AsyncIterator[dict[str, str]]:
    """Yield SSE dicts for a single run/resume/fork of the graph."""
    thread_config: RunnableConfig = {"configurable": {"thread_id": thread_id}}
    try:
        yield _sse(RunStartedEvent(thread_id=thread_id))
        events: AsyncIterator[Any] = graph.astream(
            graph_input, run_config, stream_mode=["updates", "custom"], subgraphs=True
        )
        async for namespace, mode, data in events:
            ns = [str(n) for n in namespace] if namespace else []
            if mode == "updates":
                if "__interrupt__" in data:
                    interrupt = data["__interrupt__"][0]
                    payload = interrupt.value if isinstance(interrupt.value, dict) else {"value": interrupt.value}
                    kind = str(payload.get("kind", "plan"))
                    logger.info("interrupt.emitted", thread_id=thread_id, kind=kind)
                    yield _sse(
                        InterruptEvent(
                            kind=kind,  # graph only ever emits plan/draft/final
                            node=_KIND_TO_NODE.get(kind, kind),
                            payload=payload,
                            options=list(payload.get("options", [])),
                        )
                    )
                else:
                    for node in data:
                        yield _sse(NodeEvent(node=node, namespace=ns))
            elif mode == "custom":
                kind = data.get("type")
                if kind == "note":
                    yield _sse(NodeStatusEvent(node=str(data.get("node", "?")), message=str(data.get("message", ""))))
                elif kind == "finding":
                    yield _sse(FindingEvent(finding=FindingModel(**data["finding"])))
                elif kind == "report_token":
                    yield _sse(TokenEvent(text=str(data.get("text", ""))))
                elif kind == "critique":
                    yield _sse(CritiqueEvent(critique=CritiqueModel(**data["critique"])))

        snapshot = await graph.aget_state(thread_config)
        yield _sse(StateEvent(state=to_state_response(thread_id, snapshot)))
        if not snapshot.next:
            checkpoint_id = snapshot.config.get("configurable", {}).get("checkpoint_id")
            yield _sse(DoneEvent(thread_id=thread_id, checkpoint_id=checkpoint_id))
    except Exception as exc:  # surface as a terminal SSE error rather than a broken stream
        logger.exception("run.failed", thread_id=thread_id)
        yield _sse(ErrorEvent(message=f"{type(exc).__name__}: {exc}"))

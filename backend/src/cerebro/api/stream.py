"""Translate a LangGraph run into a stream of typed Server-Sent Events."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

from langchain_core.runnables import RunnableConfig
from langgraph.graph.state import CompiledStateGraph

from cerebro.logging import get_logger, log_run_metrics
from cerebro.observability import (
    RunMetricsContext,
    commit_segment,
    cumulative_snapshot,
    reset_thread_metrics,
)
from cerebro.schemas.api import CritiqueModel, FindingModel, RunMetrics
from cerebro.schemas.convert import to_state_response
from cerebro.schemas.events import (
    CritiqueEvent,
    DoneEvent,
    ErrorEvent,
    FindingEvent,
    InterruptEvent,
    MetricsEvent,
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


def _with_metrics_callback(run_config: RunnableConfig, metrics: RunMetricsContext) -> RunnableConfig:
    """Append the metrics handler to the run config's callbacks (LangSmith-safe)."""
    existing = run_config.get("callbacks")
    callbacks: list[Any] = list(existing) if isinstance(existing, list) else ([] if existing is None else [existing])
    callbacks.append(metrics.handler)
    return {**run_config, "callbacks": callbacks}


def _is_fork(run_config: RunnableConfig) -> bool:
    """A fork/branch pins a ``checkpoint_id`` in its config; a plain run/resume does not."""
    return bool(run_config.get("configurable", {}).get("checkpoint_id"))


def _metrics_event(thread_id: str, metrics: RunMetricsContext) -> dict[str, str]:
    """MetricsEvent with the thread's CUMULATIVE totals so far (never raises)."""
    return _sse(MetricsEvent(metrics=RunMetrics(**cumulative_snapshot(thread_id, metrics))))


async def event_stream(
    graph: CompiledStateGraph[Any, Any, Any, Any],
    graph_input: Any,
    run_config: RunnableConfig,
    thread_id: str,
    *,
    new_run: bool = False,
) -> AsyncIterator[dict[str, str]]:
    """Yield SSE dicts for a single run/resume/fork of the graph."""
    thread_config: RunnableConfig = {"configurable": {"thread_id": thread_id}}
    metrics = RunMetricsContext.create()
    run_config = _with_metrics_callback(run_config, metrics)
    if new_run or _is_fork(run_config):
        reset_thread_metrics(thread_id)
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
                            kind=kind,
                            node=_KIND_TO_NODE.get(kind, kind),
                            payload=payload,
                            options=list(payload.get("options", [])),
                        )
                    )
                else:
                    for node in data:
                        yield _sse(NodeEvent(node=node, namespace=ns))
                    yield _metrics_event(thread_id, metrics)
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
        final = cumulative_snapshot(thread_id, metrics)
        log_run_metrics(thread_id, final)
        yield _sse(MetricsEvent(metrics=RunMetrics(**final)))
        if not snapshot.next:
            checkpoint_id = snapshot.config.get("configurable", {}).get("checkpoint_id")
            yield _sse(DoneEvent(thread_id=thread_id, checkpoint_id=checkpoint_id))
    except Exception as exc:
        logger.exception("run.failed", thread_id=thread_id)
        yield _sse(ErrorEvent(message=f"{type(exc).__name__}: {exc}"))
    finally:
        commit_segment(thread_id, metrics)

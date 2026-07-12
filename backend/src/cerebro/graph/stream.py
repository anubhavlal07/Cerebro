"""Helpers for emitting domain events on LangGraph's ``custom`` stream.

Nodes call :func:`emit` to push fine-grained events (a finding arrived, a report
token was produced) to any streaming consumer. These surface via
``astream(..., stream_mode="custom")`` and are mapped to SSE events by the API.
Outside a streaming run (e.g. unit tests, plain ``ainvoke``) the call is a no-op.
"""

from __future__ import annotations

from typing import Any

from langgraph.config import get_stream_writer


def emit(event_type: str, **data: Any) -> None:
    """Emit a custom stream event ``{"type": event_type, **data}`` if streaming."""
    try:
        writer = get_stream_writer()
    except Exception:  # not inside a streaming run
        return
    writer({"type": event_type, **data})

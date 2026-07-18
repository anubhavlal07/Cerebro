"""Helpers for emitting domain events on LangGraph's ``custom`` stream."""

from __future__ import annotations

from typing import Any

from langgraph.config import get_stream_writer


def emit(event_type: str, **data: Any) -> None:
    """Emit a custom stream event ``{"type": event_type, **data}`` if streaming."""
    try:
        writer = get_stream_writer()
    except Exception:
        return
    writer({"type": event_type, **data})

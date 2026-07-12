"""FastAPI dependencies."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import Depends, Request
from langgraph.graph.state import CompiledStateGraph


def get_graph(request: Request) -> CompiledStateGraph[Any, Any, Any, Any]:
    """Return the process-wide compiled graph held on app state (see the lifespan)."""
    return request.app.state.graph  # type: ignore[no-any-return]


GraphDep = Annotated[CompiledStateGraph[Any, Any, Any, Any], Depends(get_graph)]

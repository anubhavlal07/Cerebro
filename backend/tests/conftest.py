"""Shared pytest fixtures.

Every test runs the graph in **offline deterministic mode** (no provider/search
keys) against an in-memory checkpointer, so the suite is fast, hermetic, and
independent of whatever keys happen to be in the developer's environment.
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph.state import CompiledStateGraph

from cerebro.config import settings
from cerebro.graph.build import compile_graph


@pytest.fixture(autouse=True)
def offline(monkeypatch: pytest.MonkeyPatch) -> None:
    """Force degraded (mock) mode regardless of local env keys."""
    monkeypatch.setattr(settings, "google_api_key", None)
    monkeypatch.setattr(settings, "anthropic_api_key", None)
    monkeypatch.setattr(settings, "tavily_api_key", None)


@pytest.fixture
def graph() -> Iterator[CompiledStateGraph]:
    """A freshly compiled graph backed by an in-memory checkpointer."""
    yield compile_graph(MemorySaver())

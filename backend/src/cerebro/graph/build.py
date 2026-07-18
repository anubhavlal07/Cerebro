"""Assemble and compile the top-level Cerebro research graph."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.constants import END, START
from langgraph.graph import StateGraph
from langgraph.graph.state import CompiledStateGraph

from cerebro.graph.checkpointer import checkpointer_cm
from cerebro.graph.nodes import (
    critic,
    draft_gate,
    finalize,
    plan_gate,
    planner,
    route_after_critic,
    route_after_synth,
    synthesizer,
)
from cerebro.graph.research_team import build_research_team
from cerebro.graph.state import ResearchState


def build_graph_builder() -> StateGraph[Any, Any, Any, Any]:
    """Construct (but do not compile) the parent graph."""
    builder = StateGraph(ResearchState)
    builder.add_node("planner", planner)
    builder.add_node("plan_gate", plan_gate)
    builder.add_node("research_team", build_research_team())
    builder.add_node("synthesizer", synthesizer)
    builder.add_node("draft_gate", draft_gate)
    builder.add_node("critic", critic)
    builder.add_node("finalize", finalize, destinations={"synthesizer": "request changes", END: "approve"})

    builder.add_edge(START, "planner")
    builder.add_edge("planner", "plan_gate")
    builder.add_edge("research_team", "synthesizer")
    builder.add_conditional_edges("synthesizer", route_after_synth, ["draft_gate", "critic"])
    builder.add_conditional_edges("critic", route_after_critic, ["synthesizer", "finalize"])
    return builder


def compile_graph(checkpointer: BaseCheckpointSaver[Any]) -> CompiledStateGraph[Any, Any, Any, Any]:
    """Compile the parent graph with a checkpointer (required for HITL + time-travel)."""
    return build_graph_builder().compile(checkpointer=checkpointer)


@asynccontextmanager
async def build_graph() -> AsyncIterator[CompiledStateGraph[Any, Any, Any, Any]]:
    """Yield a compiled, persistence-backed graph for the scope of the context."""
    async with checkpointer_cm() as checkpointer:
        yield compile_graph(checkpointer)

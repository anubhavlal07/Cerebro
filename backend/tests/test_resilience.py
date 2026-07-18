"""A failing specialist tool must degrade gracefully, never crash the run."""

from __future__ import annotations

from langchain_core.messages import HumanMessage
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Command

from cerebro.graph import reasoning
from cerebro.tools.search import get_search_tool


class _BoomTool:
    """A tool that always fails, standing in for a flaky/rate-limited search API."""

    name = "boom-arxiv"

    async def search(self, query: str, max_results: int) -> list:
        raise RuntimeError("simulated arXiv HTTP 500")


async def test_run_specialist_swallows_tool_failure(monkeypatch) -> None:
    monkeypatch.setattr(reasoning, "_get_tool", lambda spec, document_ids=None: _BoomTool())
    task = {
        "research_question": "q",
        "sub_question": {"id": "sq1", "question": "why?", "rationale": "r", "specialist": "academic"},
    }
    assert await reasoning.run_specialist(task) == []


async def test_run_completes_when_one_specialist_fails(graph: CompiledStateGraph, monkeypatch) -> None:
    def flaky_get_tool(specialist: str, document_ids=None):
        return _BoomTool() if specialist == "academic" else get_search_tool()

    monkeypatch.setattr(reasoning, "_get_tool", flaky_get_tool)

    config = {"configurable": {"thread_id": "t-resilient"}}
    next_input: object = {"research_question": "vector databases", "messages": [HumanMessage("q")]}
    while True:
        await graph.ainvoke(next_input, config)
        state = await graph.aget_state(config)
        if not state.next:
            break
        next_input = Command(resume={"action": "approve"})

    state = await graph.aget_state(config)
    assert not state.next, "the run must finish, not crash, when a specialist fails"
    assert state.values["findings"], "web specialists should still have contributed findings"
    assert state.values["draft_report"]

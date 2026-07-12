"""The graph pauses at the three HITL gates in order and completes cleanly."""

from __future__ import annotations

from langchain_core.messages import HumanMessage
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Command


async def test_three_gates_in_order_then_done(graph: CompiledStateGraph) -> None:
    config = {"configurable": {"thread_id": "t-order"}}
    start = {"research_question": "What is speculative decoding?", "messages": [HumanMessage("q")]}

    # Run to the first interrupt: the plan gate.
    await graph.ainvoke(start, config)
    state = await graph.aget_state(config)
    assert state.next == ("plan_gate",)
    assert state.interrupts and state.interrupts[0].value["kind"] == "plan"
    assert len(state.values["plan"]) >= 2

    # Approve the plan → team fans out → synthesizer → draft gate.
    await graph.ainvoke(Command(resume={"action": "approve"}), config)
    state = await graph.aget_state(config)
    assert state.interrupts[0].value["kind"] == "draft"
    assert state.values["findings"], "the team should have gathered findings"

    # Approve the draft → critic loop runs (bounded) → final gate.
    await graph.ainvoke(Command(resume={"action": "approve"}), config)
    state = await graph.aget_state(config)
    assert state.interrupts[0].value["kind"] == "final"
    assert state.values["revision_count"] >= 1, "the critic should have run at least once"

    # Approve the final report → END.
    await graph.ainvoke(Command(resume={"action": "approve"}), config)
    state = await graph.aget_state(config)
    assert not state.next, "the graph should be finished"
    assert state.values["draft_report"]
    assert state.values["human_decision"] == {"action": "approve"}


async def test_findings_are_deduplicated(graph: CompiledStateGraph) -> None:
    config = {"configurable": {"thread_id": "t-dedup"}}
    await graph.ainvoke(
        {"research_question": "vector search", "messages": [HumanMessage("q")]}, config
    )
    await graph.ainvoke(Command(resume={"action": "approve"}), config)
    state = await graph.aget_state(config)
    findings = state.values["findings"]
    keys = [(f["source"], f["claim"]) for f in findings]
    assert len(keys) == len(set(keys)), "findings must be de-duplicated by (source, claim)"

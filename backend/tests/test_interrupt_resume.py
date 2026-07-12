"""An interrupt → resume cycle where the human's edit actually mutates state."""

from __future__ import annotations

from langchain_core.messages import HumanMessage
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Command


async def test_edit_at_plan_gate_changes_the_resumed_run(graph: CompiledStateGraph) -> None:
    config = {"configurable": {"thread_id": "t-edit"}}
    await graph.ainvoke(
        {"research_question": "graph neural networks", "messages": [HumanMessage("q")]}, config
    )
    state = await graph.aget_state(config)
    original_plan = state.interrupts[0].value["plan"]
    assert len(original_plan) >= 2

    # Edit-and-approve: keep only the first sub-question.
    edited_plan = original_plan[:1]
    await graph.ainvoke(Command(resume={"action": "edit", "plan": edited_plan}), config)

    state = await graph.aget_state(config)
    assert state.values["plan_approved"] is True
    assert len(state.values["plan"]) == 1, "the edited (1-item) plan must be what the run used"

    # The team should only have researched the single retained sub-question.
    retained_id = edited_plan[0]["id"]
    assert state.values["findings"]
    assert all(f["sub_question_id"] == retained_id for f in state.values["findings"])


async def test_reject_at_plan_gate_loops_back_to_planner(graph: CompiledStateGraph) -> None:
    config = {"configurable": {"thread_id": "t-reject"}}
    await graph.ainvoke(
        {"research_question": "diffusion models", "messages": [HumanMessage("q")]}, config
    )
    # Reject → planner re-plans and we pause at the plan gate again.
    await graph.ainvoke(Command(resume={"action": "reject"}), config)
    state = await graph.aget_state(config)
    assert state.next == ("plan_gate",)
    assert state.interrupts[0].value["kind"] == "plan"

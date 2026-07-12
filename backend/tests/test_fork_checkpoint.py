"""Time-travel: fork a new branch from a past checkpoint with edited state."""

from __future__ import annotations

from langchain_core.messages import HumanMessage
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Command


async def _run_to_completion(graph: CompiledStateGraph, question: str, config: dict) -> None:
    next_input: object = {"research_question": question, "messages": [HumanMessage(question)]}
    while True:
        await graph.ainvoke(next_input, config)
        state = await graph.aget_state(config)
        if not state.next:
            return
        next_input = Command(resume={"action": "approve"})


async def test_fork_from_checkpoint_diverges(graph: CompiledStateGraph) -> None:
    config = {"configurable": {"thread_id": "t-fork"}}
    await _run_to_completion(graph, "original question", config)

    # Find the checkpoint captured just after the planner ran (about to hit the plan gate).
    history = [snap async for snap in graph.aget_state_history(config)]
    target = next((s for s in history if s.next == ("plan_gate",)), None)
    assert target is not None, "expected a checkpoint where the plan gate is pending"
    assert len(target.values["plan"]) >= 2

    # Fork: rewrite the plan at that checkpoint, as if the planner had produced it.
    forked_plan = [
        {"id": "forked", "question": "a completely different angle", "rationale": "r", "specialist": "web"}
    ]
    fork_config = await graph.aupdate_state(target.config, {"plan": forked_plan}, as_node="planner")

    # Advance the forked branch through the plan gate (resume approves the upcoming interrupt).
    await graph.ainvoke(Command(resume={"action": "approve"}), fork_config)

    # The thread's latest state is now the forked branch's head.
    branch = await graph.aget_state(config)
    assert len(branch.values["plan"]) == 1
    assert branch.values["plan"][0]["question"] == "a completely different angle"
    assert branch.values["findings"]
    assert all(f["sub_question_id"] == "forked" for f in branch.values["findings"])

    # And the original completed run is still in history (branching, not overwriting).
    assert any(s.values.get("draft_report") for s in history)

"""Command-line driver for a full Cerebro research loop.

Runs the graph end-to-end, pausing at each HITL gate to read a decision from stdin
(or auto-approving with ``--auto``). This is Milestone A's runnable surface: it proves
the graph, checkpointer, interrupts, fan-out, critic loop and resume all work without
any web layer.

Usage::

    uv run cerebro "How does speculative decoding speed up LLM inference?"
    uv run cerebro --auto "..."      # auto-approve every gate (non-interactive)
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import sys
import uuid
from collections.abc import AsyncIterator
from typing import Any

from langchain_core.messages import HumanMessage
from langchain_core.runnables import RunnableConfig
from langgraph.types import Command

from cerebro.config import settings
from cerebro.graph.build import build_graph
from cerebro.logging import configure_logging

_DIM = "\033[2m"
_BOLD = "\033[1m"
_ACCENT = "\033[38;5;69m"
_AMBER = "\033[38;5;178m"
_GREEN = "\033[38;5;36m"
_RESET = "\033[0m"


def _c(text: str, color: str) -> str:
    return f"{color}{text}{_RESET}" if sys.stdout.isatty() else text


with contextlib.suppress(Exception):  # keep output robust on Windows consoles (cp1252)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]


async def _prompt_decision(payload: dict[str, Any], auto: bool) -> dict[str, Any]:
    kind = payload.get("kind", "?")
    print()
    print(_c(f">> INTERRUPT [{kind}] - {payload.get('question', '')}", _AMBER))

    if kind == "plan":
        for i, sub in enumerate(payload.get("plan", [])):
            print(f"  {i + 1}. [{sub['specialist']}] {sub['question']}")
    elif kind == "draft":
        print(_c("  --- draft ---", _DIM))
        print("\n".join(f"  {line}" for line in payload.get("draft", "").splitlines()[:20]))
    elif kind == "final":
        crit = payload.get("critique") or {}
        print(_c(f"  critic verdict: {crit.get('verdict', 'n/a')}", _DIM))

    if auto:
        action = "approve"
        print(_c("  [auto] → approve", _GREEN))
    else:
        options = "/".join(payload.get("options", ["approve", "reject"]))
        raw = (await asyncio.to_thread(input, f"  decision ({options}) [approve]: ")).strip().lower()
        action = {"a": "approve", "e": "edit", "r": "reject", "": "approve"}.get(raw, raw or "approve")

    decision: dict[str, Any] = {"action": action}
    # Demonstrate that an edit actually mutates the resumed state.
    if action == "edit" and kind == "plan":
        plan = list(payload.get("plan", []))
        if len(plan) > 1:
            plan = plan[:-1]  # drop the last sub-question
        decision["plan"] = plan
    elif action == "edit" and kind == "draft":
        decision["draft"] = payload.get("draft", "") + "\n\n_(edited by researcher)_"
    return decision


async def _run(question: str, auto: bool) -> None:
    configure_logging()
    print(
        _c("Cerebro", _BOLD), _c(f"· provider={settings.active_provider} · checkpointer={settings.checkpointer}", _DIM)
    )
    if settings.degraded_mode:
        print(_c("Running in offline demo mode (no provider key set).", _DIM))
    print(_c(f"Question: {question}", _ACCENT))

    thread_id = f"cli-{uuid.uuid4().hex[:8]}"
    config: RunnableConfig = {"configurable": {"thread_id": thread_id}}

    async with build_graph() as graph:
        next_input: Any = {"research_question": question, "messages": [HumanMessage(content=question)]}
        while True:
            interrupt_payload: dict[str, Any] | None = None
            streaming_report = False
            # subgraphs=True + list stream_mode yields (namespace, mode, data) triples.
            events: AsyncIterator[Any] = graph.astream(
                next_input, config, stream_mode=["updates", "custom"], subgraphs=True
            )
            async for _ns, mode, data in events:
                if mode == "updates":
                    if "__interrupt__" in data:
                        interrupt_payload = data["__interrupt__"][0].value
                    else:
                        for node in data:
                            print(_c(f"-> {node}", _ACCENT))
                elif mode == "custom":
                    kind = data.get("type")
                    if kind == "note":
                        print(_c(f"   · {data.get('message', '')}", _DIM))
                    elif kind == "finding":
                        f = data["finding"]
                        print(_c(f"   + finding [{f['confidence']:.2f}] {f['claim']}", _GREEN))
                    elif kind == "report_token":
                        if not streaming_report:
                            print(_c("   --- report ---", _DIM))
                            streaming_report = True
                        print(data.get("text", ""), end="", flush=True)
                    elif kind == "critique":
                        crit = data["critique"]
                        print(
                            _c(f"\n   ! critic: {crit['verdict']} ({len(crit['unsupported_claims'])} flagged)", _AMBER)
                        )
            if streaming_report:
                print()
            if interrupt_payload is None:
                break
            decision = await _prompt_decision(interrupt_payload, auto)
            next_input = Command(resume=decision)

        final = await graph.aget_state(config)
        print()
        print(
            _c("Done.", _GREEN),
            _c(
                f"findings={len(final.values.get('findings', []))} revisions={final.values.get('revision_count', 0)}",
                _DIM,
            ),
        )


def main() -> None:
    parser = argparse.ArgumentParser(prog="cerebro", description="Run a Cerebro research loop from the CLI.")
    parser.add_argument("question", help="The research question.")
    parser.add_argument("--auto", action="store_true", help="Auto-approve every HITL gate.")
    args = parser.parse_args()
    asyncio.run(_run(args.question, args.auto))


if __name__ == "__main__":
    main()

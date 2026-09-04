"""API-level tests: drive the FastAPI app in-process over its real SSE endpoints."""

from __future__ import annotations

import json

import httpx
from langgraph.checkpoint.memory import MemorySaver

from cerebro.api.main import create_app
from cerebro.graph.build import compile_graph


def _client() -> httpx.AsyncClient:
    """An in-process client whose app is wired to an in-memory graph (no lifespan)."""
    app = create_app()
    app.state.graph = compile_graph(MemorySaver())
    transport = httpx.ASGITransport(app=app)
    return httpx.AsyncClient(transport=transport, base_url="http://test", timeout=30)


async def _first_interrupt(client: httpx.AsyncClient, url: str, body: dict) -> dict | None:
    """Consume an SSE stream only until the first `interrupt` event, then stop."""
    event: str | None = None
    async with client.stream("POST", url, json=body) as resp:
        resp.raise_for_status()
        async for line in resp.aiter_lines():
            if line.startswith("event:"):
                event = line.split(":", 1)[1].strip()
            elif line.startswith("data:") and event == "interrupt":
                return json.loads(line.split(":", 1)[1].strip())
    return None


async def test_run_then_resume_streams_interrupts() -> None:
    async with _client() as client:
        thread_id = (await client.post("/threads")).json()["thread_id"]

        plan = await _first_interrupt(client, f"/threads/{thread_id}/runs", {"question": "test question"})
        assert plan and plan["kind"] == "plan" and plan["node"] == "plan_gate"
        assert len(plan["payload"]["plan"]) >= 2

        draft = await _first_interrupt(client, f"/threads/{thread_id}/resume", {"action": "approve"})
        assert draft and draft["kind"] == "draft"

        state = (await client.get(f"/threads/{thread_id}/state")).json()
        assert state["values"]["findings"], "findings should be present after the team ran"

        history = (await client.get(f"/threads/{thread_id}/history")).json()
        assert len(history["checkpoints"]) > 0


async def test_meta_graph_exposes_real_topology() -> None:
    async with _client() as client:
        topology = (await client.get("/meta/graph")).json()
        node_ids = {n["id"] for n in topology["nodes"]}
        assert {"planner", "plan_gate", "research_team", "synthesizer", "critic", "finalize"} <= node_ids
        assert any(e["source"] == "research_team" and e["target"] == "synthesizer" for e in topology["edges"])


async def test_root_identifies_the_service_and_points_at_the_docs() -> None:
    async with _client() as client:
        response = await client.get("/")
        assert response.status_code == 200
        body = response.json()
        assert body["service"] == "cerebro"
        assert body["docs"] == "/docs"
        assert body["health"] == "/health"


async def test_health_reports_degraded_mode() -> None:
    async with _client() as client:
        health = (await client.get("/health")).json()
        assert health["status"] == "ok"
        assert health["degraded_mode"] is True


async def test_meta_examples_samples_from_the_pool() -> None:
    from cerebro.config import settings

    pool = set(settings.example_questions)
    async with _client() as client:
        body = (await client.get("/meta/examples?count=4")).json()
        assert len(body["questions"]) == 4
        assert set(body["questions"]) <= pool
        assert len(set(body["questions"])) == 4  # no duplicates within a draw

        capped = (await client.get(f"/meta/examples?count={len(pool) + 10}")).json()
        assert len(capped["questions"]) == len(pool)  # never more than the pool

"""FastAPI application factory.

One compiled, persistence-backed graph is created at startup (its checkpointer
connection is held open for the app's lifetime) and shared across requests.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from cerebro.api.routes import runs, threads
from cerebro.config import settings
from cerebro.graph.build import compile_graph
from cerebro.graph.checkpointer import checkpointer_cm
from cerebro.logging import configure_logging, get_logger
from cerebro.schemas.api import ErrorResponse, GraphEdge, GraphNode, GraphTopology
from cerebro.schemas.events import AnyEvent

logger = get_logger("cerebro.api")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    configure_logging()
    async with checkpointer_cm() as checkpointer:
        app.state.graph = compile_graph(checkpointer)
        logger.info(
            "app.ready",
            provider=settings.active_provider,
            checkpointer=settings.checkpointer,
            degraded=settings.degraded_mode,
        )
        yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="Cerebro",
        version="0.1.0",
        summary="A hierarchical, human-in-the-loop deep-research agent built on LangGraph.",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(threads.router)
    app.include_router(runs.router)

    @app.exception_handler(Exception)
    async def on_error(request: Request, exc: Exception) -> JSONResponse:  # pragma: no cover
        logger.exception("request.unhandled", path=request.url.path)
        envelope = ErrorResponse(error="internal_error", detail=str(exc))
        return JSONResponse(status_code=500, content=envelope.model_dump())

    @app.get("/health", tags=["meta"])
    async def health() -> dict[str, object]:
        return {
            "status": "ok",
            "provider": settings.active_provider,
            "degraded_mode": settings.degraded_mode,
            "checkpointer": settings.checkpointer,
        }

    @app.get("/meta/event-schema", response_model=list[AnyEvent], tags=["meta"])
    async def event_schema() -> list[AnyEvent]:
        """Schema anchor: surfaces every SSE event type in OpenAPI for TS codegen."""
        return []

    @app.get("/meta/graph", response_model=GraphTopology, tags=["meta"])
    async def graph_topology(request: Request) -> GraphTopology:
        """The compiled graph's real node/edge topology, for the live graph view."""
        drawable = request.app.state.graph.get_graph()
        return GraphTopology(
            nodes=[GraphNode(id=str(node_id)) for node_id in drawable.nodes],
            edges=[
                GraphEdge(
                    source=edge.source,
                    target=edge.target,
                    conditional=bool(getattr(edge, "conditional", False)),
                    label=getattr(edge, "data", None),
                )
                for edge in drawable.edges
            ],
        )

    return app


app = create_app()


def run() -> None:
    """Console entrypoint: ``uv run cerebro-api``."""
    import uvicorn

    uvicorn.run("cerebro.api.main:app", host=settings.api_host, port=settings.api_port, reload=False)


if __name__ == "__main__":
    run()

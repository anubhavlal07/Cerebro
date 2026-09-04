"""FastAPI application factory."""

from __future__ import annotations

import random
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from cerebro.api.routes import documents, runs, threads
from cerebro.api.routes.documents import DocumentError
from cerebro.config import settings
from cerebro.corpus import get_corpus_store
from cerebro.graph.build import compile_graph
from cerebro.graph.checkpointer import checkpointer_cm
from cerebro.ingestion.queue import InProcessIngestionQueue
from cerebro.logging import configure_logging, get_logger
from cerebro.schemas.api import (
    ErrorResponse,
    ExampleQuestions,
    GraphEdge,
    GraphNode,
    GraphTopology,
)
from cerebro.schemas.events import AnyEvent

logger = get_logger("cerebro.api")


# Starlette fully buffers a multipart body (spooling it to a temp file) *before* the
# upload handler runs, so the per-file/count checks there cannot stop a DoS: a 5 GB body
# is read off the socket first. This ASGI middleware bounds the request body of the
# upload endpoint *before* it is consumed -- it fails fast on an oversized
# ``Content-Length`` and, because a chunked body may omit or understate it, also meters
# the streamed bytes and aborts once the cap is breached.

_UPLOAD_PATH = "/documents"
_MULTIPART_PART_OVERHEAD = 8 * 1024
_MULTIPART_BASE_OVERHEAD = 8 * 1024


def _max_upload_body_bytes() -> int:
    """Largest request body the upload endpoint accepts, derived from existing settings."""
    return (
        settings.upload_max_files * settings.upload_max_bytes
        + settings.upload_max_files * _MULTIPART_PART_OVERHEAD
        + _MULTIPART_BASE_OVERHEAD
    )


class _RequestBodyTooLarge(BaseException):
    """Signals the metered body exceeded the cap mid-stream."""

    # BaseException (not Exception) on purpose: FastAPI wraps body parsing in
    # ``except Exception`` and would otherwise mask this, preventing the middleware's 413.


def _is_upload_request(scope: Scope) -> bool:
    return bool(scope["method"] == "POST" and scope["path"].rstrip("/") == _UPLOAD_PATH)


def _declared_content_length(scope: Scope) -> int | None:
    for name, value in scope["headers"]:
        if name == b"content-length":
            try:
                return int(value)
            except ValueError:
                return None
    return None


class UploadBodySizeLimitMiddleware:
    """Reject oversized upload requests before their body is buffered (see module note)."""

    def __init__(self, app: ASGIApp, *, max_body_bytes: int) -> None:
        self._app = app
        self._max_body_bytes = max_body_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not _is_upload_request(scope):
            await self._app(scope, receive, send)
            return

        declared = _declared_content_length(scope)
        if declared is not None and declared > self._max_body_bytes:
            await self._send_too_large(send)
            return

        # Slow path: Content-Length may be absent (chunked) or lie, so meter actual bytes.
        seen = 0
        response_started = False

        async def limited_receive() -> Message:
            nonlocal seen
            message = await receive()
            if message["type"] == "http.request":
                seen += len(message.get("body", b""))
                if seen > self._max_body_bytes:
                    raise _RequestBodyTooLarge
            return message

        async def tracking_send(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self._app(scope, limited_receive, tracking_send)
        except _RequestBodyTooLarge:
            if response_started:
                raise
            await self._send_too_large(send)

    async def _send_too_large(self, send: Send) -> None:
        """Emit the shared error envelope as a 413, matching the DocumentError handler."""
        envelope = ErrorResponse(
            error="request_too_large",
            detail=f"Upload request body exceeds the {self._max_body_bytes}-byte limit.",
        )
        body = envelope.model_dump_json().encode("utf-8")
        await send(
            {
                "type": "http.response.start",
                "status": 413,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(body)).encode("ascii")),
                    # Body may be unread; signal close to avoid an HTTP/1.1 keep-alive desync.
                    (b"connection", b"close"),
                ],
            }
        )
        await send({"type": "http.response.body", "body": body})


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    configure_logging()
    async with checkpointer_cm() as checkpointer:
        app.state.graph = compile_graph(checkpointer)

        store = get_corpus_store()
        await store.setup()
        Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
        queue = InProcessIngestionQueue()
        await queue.start()
        await queue.reconcile_orphans(store)
        app.state.corpus_store = store
        app.state.ingestion_queue = queue

        logger.info(
            "app.ready",
            provider=settings.active_provider,
            checkpointer=settings.checkpointer,
            corpus_backend=settings.corpus_backend,
            degraded=settings.degraded_mode,
        )
        try:
            yield
        finally:
            await queue.stop()


def create_app() -> FastAPI:
    app = FastAPI(
        title="Cerebro",
        version="0.1.0",
        summary="A hierarchical, human-in-the-loop deep-research agent built on LangGraph.",
        lifespan=lifespan,
    )
    app.add_middleware(UploadBodySizeLimitMiddleware, max_body_bytes=_max_upload_body_bytes())
    origin_regex = None if settings.is_production else r"https?://(localhost|127\.0\.0\.1)(:\d+)?"
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_origin_regex=origin_regex,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(threads.router)
    app.include_router(runs.router)
    app.include_router(documents.router)

    @app.exception_handler(DocumentError)
    async def on_document_error(request: Request, exc: DocumentError) -> JSONResponse:
        """Render document 4xx errors in the standard structured envelope."""
        envelope = ErrorResponse(error=exc.error, detail=exc.detail)
        return JSONResponse(status_code=exc.status_code, content=envelope.model_dump())

    @app.exception_handler(Exception)
    async def on_error(request: Request, exc: Exception) -> JSONResponse:  # pragma: no cover
        logger.exception("request.unhandled", path=request.url.path)
        envelope = ErrorResponse(error="internal_error", detail=str(exc))
        return JSONResponse(status_code=500, content=envelope.model_dump())

    @app.get("/", tags=["meta"])
    async def root() -> dict[str, object]:
        """Service index, so hitting the bare API host says what this is and where to go."""
        return {
            "service": "cerebro",
            "version": app.version,
            "status": "ok",
            "docs": "/docs",
            "openapi": "/openapi.json",
            "health": "/health",
        }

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

    @app.get("/meta/examples", response_model=ExampleQuestions, tags=["meta"])
    async def example_questions(count: int = 4) -> ExampleQuestions:
        """A fresh, randomly-sampled set of starter questions for the composer.

        Sampled per request from ``settings.example_questions`` so the composer's
        "Try one" prompts differ each visit.
        """
        pool = list(settings.example_questions)
        n = max(1, min(count, len(pool))) if pool else 0
        return ExampleQuestions(questions=random.sample(pool, n) if n else [])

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

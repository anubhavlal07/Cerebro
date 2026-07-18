"""FastAPI dependencies."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import Depends, Request
from langgraph.graph.state import CompiledStateGraph

from cerebro.corpus import CorpusStore
from cerebro.ingestion.queue import IngestionQueue


def get_graph(request: Request) -> CompiledStateGraph[Any, Any, Any, Any]:
    """Return the process-wide compiled graph held on app state (see the lifespan)."""
    return request.app.state.graph  # type: ignore[no-any-return]


GraphDep = Annotated[CompiledStateGraph[Any, Any, Any, Any], Depends(get_graph)]


def get_corpus_store(request: Request) -> CorpusStore:
    """Return the process-wide corpus store held on app state (see the lifespan)."""
    return request.app.state.corpus_store  # type: ignore[no-any-return]


CorpusStoreDep = Annotated[CorpusStore, Depends(get_corpus_store)]


def get_ingestion_queue(request: Request) -> IngestionQueue:
    """Return the process-wide ingestion queue held on app state (see the lifespan)."""
    return request.app.state.ingestion_queue  # type: ignore[no-any-return]


IngestionQueueDep = Annotated[IngestionQueue, Depends(get_ingestion_queue)]

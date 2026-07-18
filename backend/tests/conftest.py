"""Shared pytest fixtures."""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Iterator, Sequence

import pytest
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph.state import CompiledStateGraph

from cerebro.config import settings
from cerebro.corpus import ChunkRecord, CorpusStore, DocumentRecord, chunk_pages
from cerebro.corpus import store as corpus_store_module
from cerebro.embeddings import get_embedder
from cerebro.graph.build import compile_graph


@pytest.fixture(autouse=True)
def offline(monkeypatch: pytest.MonkeyPatch) -> None:
    """Force degraded (mock) mode regardless of local env keys."""
    monkeypatch.setattr(settings, "google_api_key", None)
    monkeypatch.setattr(settings, "anthropic_api_key", None)
    monkeypatch.setattr(settings, "tavily_api_key", None)
    monkeypatch.setattr(settings, "database_url", None)


@pytest.fixture(autouse=True)
def reset_corpus_store() -> Iterator[None]:
    """Reset the process-wide in-memory corpus store singleton around each test."""
    corpus_store_module._memory_store.cache_clear()
    yield
    corpus_store_module._memory_store.cache_clear()


@pytest.fixture
def graph() -> Iterator[CompiledStateGraph]:
    """A freshly compiled graph backed by an in-memory checkpointer."""
    yield compile_graph(MemorySaver())


@pytest.fixture
def seed_document() -> Callable[..., Awaitable[DocumentRecord]]:
    """Return an async helper that ingests a document into a corpus store."""

    async def _seed(
        store: CorpusStore,
        *,
        doc_id: str,
        pages: Sequence[str],
        filename: str = "doc.txt",
        mime_type: str = "text/plain",
        status: str = "ready",
    ) -> DocumentRecord:
        record = DocumentRecord(
            id=doc_id,
            filename=filename,
            mime_type=mime_type,
            size_bytes=sum(len(p) for p in pages),
            status="pending",
        )
        await store.add_document(record)
        chunks = chunk_pages(list(pages))
        embedder = get_embedder()
        embeddings = await embedder.embed_documents([c.content for c in chunks])
        await store.add_chunks(
            [
                ChunkRecord(
                    document_id=doc_id,
                    ordinal=c.ordinal,
                    content=c.content,
                    locator=c.locator,
                    token_count=c.token_count,
                    content_sha=c.content_sha,
                    embedding=emb,
                )
                for c, emb in zip(chunks, embeddings, strict=True)
            ]
        )
        await store.update_status(doc_id, status, page_count=len(pages), chunk_count=len(chunks))
        stored = await store.get_document(doc_id)
        assert stored is not None
        return stored

    return _seed

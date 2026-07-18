"""pgvector <-> in-memory parity: both backends must rank identically via shared RRF."""

from __future__ import annotations

import importlib.util
import os
import uuid
from collections.abc import Awaitable, Callable

import pytest

from cerebro.corpus import ChunkRecord, DocumentRecord, InMemoryCorpusStore, SearchHit, chunk_text
from cerebro.embeddings import get_embedder

_DATABASE_URL = os.environ.get("DATABASE_URL")
_HAVE_PG = importlib.util.find_spec("psycopg") is not None and importlib.util.find_spec("pgvector") is not None

pytestmark = [
    pytest.mark.pg,
    pytest.mark.skipif(not _DATABASE_URL, reason="DATABASE_URL not set"),
    pytest.mark.skipif(not _HAVE_PG, reason="postgres extra (psycopg + pgvector) not installed"),
]

_FIXTURE: dict[str, list[str]] = {
    "doc-alpha": ["zephyr quokka lattice orbit"],
    "doc-beta": ["marigold pontoon velvet cascade"],
    "doc-gamma": ["reciprocal rank fusion hybrid retrieval"],
}
_QUERY = "reciprocal rank fusion"


async def _seed(store: object, seed_document: Callable[..., Awaitable[DocumentRecord]]) -> None:
    for doc_id, pages in _FIXTURE.items():
        await seed_document(store, doc_id=doc_id, pages=pages, filename=f"{doc_id}.txt")  # type: ignore[arg-type]


def _keys(hits: list[SearchHit]) -> list[tuple[str, int]]:
    return [(h.document_id, h.ordinal) for h in hits]


async def test_pg_and_memory_rank_identically(
    seed_document: Callable[..., Awaitable[DocumentRecord]],
) -> None:
    from cerebro.corpus.pg_store import PgCorpusStore

    assert _DATABASE_URL is not None
    embedder = get_embedder()
    query_embedding = await embedder.embed_query(_QUERY)
    k = 10

    mem = InMemoryCorpusStore()
    await _seed(mem, seed_document)
    mem_hits = await mem.hybrid_search(_QUERY, query_embedding, k=k)

    pg = PgCorpusStore(_DATABASE_URL)
    await pg.setup()
    suffix = uuid.uuid4().hex[:8]
    id_map = {doc_id: f"{doc_id}-{suffix}" for doc_id in _FIXTURE}
    try:
        for doc_id, pages in _FIXTURE.items():
            pg_id = id_map[doc_id]
            await pg.add_document(
                DocumentRecord(id=pg_id, filename=f"{doc_id}.txt", mime_type="text/plain", size_bytes=1, status="ready")
            )
            chunks = chunk_text(pages[0], locator="p.1")
            embeddings = await embedder.embed_documents([c.content for c in chunks])
            await pg.add_chunks(
                [
                    ChunkRecord(
                        document_id=pg_id,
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
        pg_hits = await pg.hybrid_search(_QUERY, query_embedding, k=k)
    finally:
        for pg_id in id_map.values():
            await pg.delete_document(pg_id)

    reverse = {v: key for key, v in id_map.items()}
    pg_keys = [(reverse[doc_id], ordinal) for doc_id, ordinal in _keys(pg_hits)]
    mem_keys = _keys(mem_hits)

    assert pg_keys == mem_keys, "pgvector and in-memory must produce the same fused ordering"
    assert mem_keys[0] == ("doc-gamma", 0), "the lexically + semantically matching chunk ranks first"

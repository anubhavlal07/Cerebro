"""Corpus store abstraction: records, the store Protocol, and the in-memory impl."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from functools import lru_cache
from typing import Protocol, runtime_checkable

from cerebro.config import settings
from cerebro.corpus.fusion import reciprocal_rank_fusion
from cerebro.embeddings import active_embedder_signature
from cerebro.logging import get_logger

logger = get_logger("cerebro.corpus.store")


def _now() -> datetime:
    return datetime.now(UTC)


def _chunk_key(document_id: str, ordinal: int) -> str:
    """Stable fusion/lookup key for a chunk."""
    return f"{document_id}#{ordinal}"


@dataclass(slots=True)
class DocumentRecord:
    """A document row as the store sees it (independent of the API model)."""

    id: str
    filename: str
    mime_type: str
    size_bytes: int
    status: str
    error: str | None = None
    page_count: int | None = None
    chunk_count: int | None = None
    created_at: datetime = field(default_factory=_now)
    updated_at: datetime = field(default_factory=_now)


@dataclass(slots=True)
class ChunkRecord:
    """A chunk row with its embedding, ready to persist."""

    document_id: str
    ordinal: int
    content: str
    locator: str | None
    token_count: int
    content_sha: str
    embedding: list[float]


@dataclass(slots=True, frozen=True)
class SearchHit:
    """One fused retrieval hit returned by :meth:`CorpusStore.hybrid_search`."""

    document_id: str
    filename: str
    ordinal: int
    content: str
    locator: str | None
    score: float


@runtime_checkable
class CorpusStore(Protocol):
    """Persistence + retrieval contract for the document corpus."""

    async def setup(self) -> None:
        """Idempotently prepare the store (schema/extension for pgvector; no-op otherwise)."""
        ...

    async def add_document(self, document: DocumentRecord) -> None:
        """Insert (or upsert) a document row."""
        ...

    async def update_status(
        self,
        document_id: str,
        status: str,
        *,
        error: str | None = None,
        page_count: int | None = None,
        chunk_count: int | None = None,
    ) -> None:
        """Advance a document's ingestion status and optional counters/error."""
        ...

    async def add_chunks(self, chunks: Sequence[ChunkRecord]) -> None:
        """Persist a batch of chunks (with embeddings) for a document."""
        ...

    async def list_documents(self) -> list[DocumentRecord]:
        """Return all documents, newest first."""
        ...

    async def get_document(self, document_id: str) -> DocumentRecord | None:
        """Return one document, or ``None`` if unknown."""
        ...

    async def get_chunk(self, document_id: str, ordinal: int) -> ChunkRecord | None:
        """Return one chunk by ``(document_id, ordinal)``, or ``None`` if unknown."""
        ...

    async def delete_document(self, document_id: str) -> bool:
        """Delete a document and its chunks; return whether a row was removed."""
        ...

    async def hybrid_search(
        self,
        query_text: str,
        query_embedding: list[float],
        k: int,
        document_ids: list[str] | None = None,
    ) -> list[SearchHit]:
        """Return up to ``k`` fused hits (dense + sparse), optionally scoped to docs."""
        ...


def _tokenize(text: str) -> list[str]:
    return [t for t in "".join(c.lower() if c.isalnum() else " " for c in text).split() if t]


def _cosine(a: Sequence[float], b: Sequence[float]) -> float:
    # Guard equal length: a mismatched pair means the query and stored vectors came
    # from different embedders/dims. Returning 0.0 (no similarity) is the safe option --
    # it never silently truncates the longer vector the way ``zip(..., strict=False)``
    # would. add_chunks already rejects wrong-dim rows at write time; this is defence in
    # depth for the query side.
    if len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return dot / (na * nb)


class InMemoryCorpusStore:
    """Process-local corpus store: cosine dense arm + keyword-overlap sparse arm."""

    def __init__(self) -> None:
        self._documents: dict[str, DocumentRecord] = {}
        self._chunks: dict[str, dict[int, ChunkRecord]] = {}
        self._embedder_sig: str | None = None

    def _check_embedder_provenance(self, *, record: bool) -> None:
        """Record the embedder signature on first write; warn on later drift."""
        current = active_embedder_signature()
        if self._embedder_sig is None:
            if record:
                self._embedder_sig = current
            return
        if current != self._embedder_sig:
            logger.warning(
                "corpus.embedder_mismatch",
                recorded=self._embedder_sig,
                current=current,
                hint="corpus was embedded with a different provider/model at the same dim; "
                "re-embed/reindex to avoid degraded retrieval",
            )

    async def setup(self) -> None:
        return None

    async def add_document(self, document: DocumentRecord) -> None:
        self._documents[document.id] = document
        self._chunks.setdefault(document.id, {})

    async def update_status(
        self,
        document_id: str,
        status: str,
        *,
        error: str | None = None,
        page_count: int | None = None,
        chunk_count: int | None = None,
    ) -> None:
        doc = self._documents.get(document_id)
        if doc is None:
            return
        doc.status = status
        doc.updated_at = _now()
        if error is not None:
            doc.error = error
        if page_count is not None:
            doc.page_count = page_count
        if chunk_count is not None:
            doc.chunk_count = chunk_count

    async def add_chunks(self, chunks: Sequence[ChunkRecord]) -> None:
        if not chunks:
            return
        # Reject any wrong-width embedding BEFORE mutating state, so a dim/provider swap
        # fails cleanly (the ingestion pipeline turns this into status=failed) instead of
        # corrupting the corpus with vectors that can't be compared.
        for chunk in chunks:
            if len(chunk.embedding) != settings.embedding_dim:
                raise ValueError(
                    f"embedding dim {len(chunk.embedding)} != expected {settings.embedding_dim}; "
                    "corpus needs re-embed/reindex"
                )
        self._check_embedder_provenance(record=True)
        for chunk in chunks:
            self._chunks.setdefault(chunk.document_id, {})[chunk.ordinal] = chunk

    async def list_documents(self) -> list[DocumentRecord]:
        return sorted(self._documents.values(), key=lambda d: (d.created_at, d.id), reverse=True)

    async def get_document(self, document_id: str) -> DocumentRecord | None:
        return self._documents.get(document_id)

    async def get_chunk(self, document_id: str, ordinal: int) -> ChunkRecord | None:
        return self._chunks.get(document_id, {}).get(ordinal)

    async def delete_document(self, document_id: str) -> bool:
        existed = self._documents.pop(document_id, None) is not None
        self._chunks.pop(document_id, None)
        return existed

    def _candidate_chunks(self, document_ids: list[str] | None) -> list[ChunkRecord]:
        scope = document_ids or list(self._chunks.keys())
        out: list[ChunkRecord] = []
        for doc_id in scope:
            out.extend(self._chunks.get(doc_id, {}).values())
        return out

    async def hybrid_search(
        self,
        query_text: str,
        query_embedding: list[float],
        k: int,
        document_ids: list[str] | None = None,
    ) -> list[SearchHit]:
        chunks = self._candidate_chunks(document_ids)
        if not chunks:
            return []

        self._check_embedder_provenance(record=False)

        by_key: dict[str, ChunkRecord] = {_chunk_key(c.document_id, c.ordinal): c for c in chunks}

        dense = sorted(
            by_key.items(),
            key=lambda kv: (-_cosine(query_embedding, kv[1].embedding), kv[0]),
        )
        dense_keys = [key for key, _ in dense[:k]]

        query_terms = set(_tokenize(query_text))
        overlap: list[tuple[str, int]] = [
            (key, len(query_terms & set(_tokenize(chunk.content)))) for key, chunk in by_key.items()
        ]
        sparse_ranked = sorted(overlap, key=lambda kv: (-kv[1], kv[0]))
        sparse_keys = [key for key, score in sparse_ranked if score > 0][:k]

        fused = reciprocal_rank_fusion([dense_keys, sparse_keys])
        hits: list[SearchHit] = []
        for key, score in fused[:k]:
            chunk = by_key[key]
            doc = self._documents.get(chunk.document_id)
            filename = doc.filename if doc is not None else chunk.document_id
            hits.append(
                SearchHit(
                    document_id=chunk.document_id,
                    filename=filename,
                    ordinal=chunk.ordinal,
                    content=chunk.content,
                    locator=chunk.locator,
                    score=round(score, 6),
                )
            )
        return hits


@lru_cache(maxsize=1)
def _memory_store() -> InMemoryCorpusStore:
    """Process-wide in-memory store singleton (survives across requests)."""
    return InMemoryCorpusStore()


@lru_cache(maxsize=1)
def _pg_store() -> CorpusStore:
    """Process-wide pgvector store singleton (shares one connection pool)."""
    # Imported lazily so the optional ``postgres`` extra is only needed on this path.
    from cerebro.corpus.pg_store import PgCorpusStore

    if not settings.database_url:  # pragma: no cover - guarded by corpus_backend
        raise RuntimeError("corpus_backend=pgvector requires DATABASE_URL")
    return PgCorpusStore(settings.database_url)


def get_corpus_store() -> CorpusStore:
    """Return the active corpus store: pgvector when configured, else the in-memory one."""
    if settings.corpus_backend == "pgvector":
        logger.info("corpus_store.selected", backend="pgvector")
        return _pg_store()
    logger.info("corpus_store.selected", backend="memory")
    return _memory_store()

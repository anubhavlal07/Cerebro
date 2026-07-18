"""pgvector-backed :class:`~cerebro.corpus.store.CorpusStore`."""

from __future__ import annotations

import asyncio
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from cerebro.config import settings
from cerebro.corpus.fusion import reciprocal_rank_fusion
from cerebro.corpus.store import ChunkRecord, DocumentRecord, SearchHit
from cerebro.logging import get_logger

logger = get_logger("cerebro.corpus.pg_store")

_SCHEMA_PATH = Path(__file__).with_name("schema.sql")

_SCHEMA_LOCK_ID = 0x0CE12B0C05

_EMBEDDER_SIG_KEY = "embedder_signature"


def _normalize_dsn(dsn: str) -> str:
    """Strip any SQLAlchemy-style ``+driver`` from the scheme for raw psycopg."""
    scheme, sep, rest = dsn.partition("://")
    if not sep:
        return dsn
    scheme = scheme.split("+", 1)[0]
    return f"{scheme}{sep}{rest}"


def _vector_literal(vec: Sequence[float]) -> str:
    """Render a vector as a pgvector text literal (``[1.0,2.0,...]``)."""
    return "[" + ",".join(repr(float(x)) for x in vec) + "]"


def _key(document_id: str, ordinal: int) -> str:
    return f"{document_id}#{ordinal}"


class PgCorpusStore:
    """CorpusStore over PostgreSQL + pgvector."""

    def __init__(self, dsn: str) -> None:
        self._dsn = _normalize_dsn(dsn)
        self._pool: Any = None
        self._ready = False
        self._lock = asyncio.Lock()

    def _schema_sql(self) -> str:
        sql = _SCHEMA_PATH.read_text(encoding="utf-8")
        return (
            sql.replace("__EMBEDDING_DIM__", str(int(settings.embedding_dim)))
            .replace("__HNSW_M__", str(int(settings.hnsw_m)))
            .replace("__HNSW_EF_CONSTRUCTION__", str(int(settings.hnsw_ef_construction)))
        )

    async def _configure(self, conn: Any) -> None:
        """Prepare each pooled connection: pgvector adapters + per-session ef_search."""
        from pgvector.psycopg import register_vector_async  # type: ignore[import-not-found]

        await register_vector_async(conn)
        # Safe to interpolate: the value is an int from settings, never user input.
        await conn.execute(f"SET hnsw.ef_search = {int(settings.hnsw_ef_search)}")

    async def setup(self) -> None:
        """Idempotently create the extension/schema, then open the pool."""
        if self._ready:
            return
        async with self._lock:
            if self._ready:
                return
            import psycopg
            from psycopg_pool import AsyncConnectionPool

            # Serialize first-boot schema creation across concurrent workers. Two workers
            # hitting a fresh DB at once can collide on CREATE EXTENSION / CREATE INDEX
            # even with IF NOT EXISTS (duplicate-object races). A transaction-scoped
            # advisory lock makes the whole apply mutually exclusive and auto-releases at
            # COMMIT (or on rollback/error); the IF NOT EXISTS guards still make the
            # second worker's apply a no-op.
            connect = psycopg.AsyncConnection.connect(self._dsn, autocommit=True)
            async with await connect as conn, conn.transaction():
                await conn.execute("SELECT pg_advisory_xact_lock(%s)", (_SCHEMA_LOCK_ID,))
                await conn.execute(self._schema_sql())

            pool = AsyncConnectionPool(
                self._dsn,
                min_size=1,
                max_size=8,
                open=False,
                configure=self._configure,
            )
            await pool.open()
            self._pool = pool
            self._ready = True
            logger.info("corpus.pg.ready", dim=settings.embedding_dim)

    async def _check_embedder_provenance(self, conn: Any, *, record: bool) -> None:
        """Record the embedder signature on first write; warn on later drift."""
        from cerebro.embeddings import active_embedder_signature

        current = active_embedder_signature()
        async with conn.cursor() as cur:
            await cur.execute(
                "SELECT value FROM corpus_meta WHERE key = %s",
                (_EMBEDDER_SIG_KEY,),
            )
            row = await cur.fetchone()
            recorded = row[0] if row else None
            if recorded is None:
                if record:
                    await cur.execute(
                        "INSERT INTO corpus_meta (key, value) VALUES (%s, %s) ON CONFLICT (key) DO NOTHING",
                        (_EMBEDDER_SIG_KEY, current),
                    )
                return
            if current != recorded:
                logger.warning(
                    "corpus.embedder_mismatch",
                    recorded=recorded,
                    current=current,
                    hint="corpus was embedded with a different provider/model at the same dim; "
                    "re-embed/reindex to avoid degraded retrieval",
                )

    async def add_document(self, document: DocumentRecord) -> None:
        await self.setup()
        sql = """
            INSERT INTO documents
                (id, filename, mime_type, size_bytes, status, error, page_count, chunk_count)
            VALUES
                (%(id)s, %(filename)s, %(mime_type)s, %(size_bytes)s, %(status)s,
                 %(error)s, %(page_count)s, %(chunk_count)s)
            ON CONFLICT (id) DO UPDATE SET
                filename = EXCLUDED.filename,
                mime_type = EXCLUDED.mime_type,
                size_bytes = EXCLUDED.size_bytes,
                status = EXCLUDED.status,
                error = EXCLUDED.error,
                page_count = EXCLUDED.page_count,
                chunk_count = EXCLUDED.chunk_count,
                updated_at = now()
        """
        params = {
            "id": document.id,
            "filename": document.filename,
            "mime_type": document.mime_type,
            "size_bytes": document.size_bytes,
            "status": document.status,
            "error": document.error,
            "page_count": document.page_count,
            "chunk_count": document.chunk_count,
        }
        async with self._pool.connection() as conn, conn.transaction():
            await conn.execute(sql, params)

    async def update_status(
        self,
        document_id: str,
        status: str,
        *,
        error: str | None = None,
        page_count: int | None = None,
        chunk_count: int | None = None,
    ) -> None:
        await self.setup()
        sql = """
            UPDATE documents SET
                status = %(status)s,
                error = COALESCE(%(error)s, error),
                page_count = COALESCE(%(page_count)s, page_count),
                chunk_count = COALESCE(%(chunk_count)s, chunk_count),
                updated_at = now()
            WHERE id = %(id)s
        """
        params = {
            "id": document_id,
            "status": status,
            "error": error,
            "page_count": page_count,
            "chunk_count": chunk_count,
        }
        async with self._pool.connection() as conn, conn.transaction():
            await conn.execute(sql, params)

    async def add_chunks(self, chunks: Sequence[ChunkRecord]) -> None:
        await self.setup()
        if not chunks:
            return
        # Reject any wrong-width embedding before touching the DB, so a dim/provider swap
        # fails cleanly (ingestion turns this into status=failed) rather than letting
        # pgvector error mid-batch or storing vectors that don't match the column width.
        for c in chunks:
            if len(c.embedding) != settings.embedding_dim:
                raise ValueError(
                    f"embedding dim {len(c.embedding)} != expected {settings.embedding_dim}; "
                    "corpus needs re-embed/reindex"
                )
        sql = """
            INSERT INTO document_chunks
                (id, document_id, ordinal, content, locator, token_count, content_sha, embedding)
            VALUES
                (%(id)s, %(document_id)s, %(ordinal)s, %(content)s, %(locator)s,
                 %(token_count)s, %(content_sha)s, %(embedding)s::vector)
            ON CONFLICT (document_id, ordinal) DO UPDATE SET
                content = EXCLUDED.content,
                locator = EXCLUDED.locator,
                token_count = EXCLUDED.token_count,
                content_sha = EXCLUDED.content_sha,
                embedding = EXCLUDED.embedding
        """
        rows = [
            {
                "id": _key(c.document_id, c.ordinal),
                "document_id": c.document_id,
                "ordinal": c.ordinal,
                "content": c.content,
                "locator": c.locator,
                "token_count": c.token_count,
                "content_sha": c.content_sha,
                "embedding": _vector_literal(c.embedding),
            }
            for c in chunks
        ]
        async with self._pool.connection() as conn, conn.transaction():
            await self._check_embedder_provenance(conn, record=True)
            async with conn.cursor() as cur:
                await cur.executemany(sql, rows)

    async def list_documents(self) -> list[DocumentRecord]:
        await self.setup()
        sql = """
            SELECT id, filename, mime_type, size_bytes, status, error,
                   page_count, chunk_count, created_at, updated_at
            FROM documents
            ORDER BY created_at DESC, id DESC
        """
        from psycopg.rows import dict_row

        async with self._pool.connection() as conn, conn.cursor(row_factory=dict_row) as cur:
            await cur.execute(sql)
            rows = await cur.fetchall()
        return [self._to_document(row) for row in rows]

    async def get_document(self, document_id: str) -> DocumentRecord | None:
        await self.setup()
        sql = """
            SELECT id, filename, mime_type, size_bytes, status, error,
                   page_count, chunk_count, created_at, updated_at
            FROM documents WHERE id = %s
        """
        from psycopg.rows import dict_row

        async with self._pool.connection() as conn, conn.cursor(row_factory=dict_row) as cur:
            await cur.execute(sql, (document_id,))
            row = await cur.fetchone()
        return self._to_document(row) if row else None

    async def get_chunk(self, document_id: str, ordinal: int) -> ChunkRecord | None:
        await self.setup()
        sql = """
            SELECT document_id, ordinal, content, locator, token_count, content_sha, embedding
            FROM document_chunks
            WHERE document_id = %s AND ordinal = %s
        """
        from psycopg.rows import dict_row

        async with self._pool.connection() as conn, conn.cursor(row_factory=dict_row) as cur:
            await cur.execute(sql, (document_id, ordinal))
            row = await cur.fetchone()
        return self._to_chunk(row) if row else None

    async def delete_document(self, document_id: str) -> bool:
        await self.setup()
        async with self._pool.connection() as conn, conn.transaction(), conn.cursor() as cur:
            await cur.execute("DELETE FROM documents WHERE id = %s", (document_id,))
            deleted = int(cur.rowcount)
        return deleted > 0

    async def hybrid_search(
        self,
        query_text: str,
        query_embedding: list[float],
        k: int,
        document_ids: list[str] | None = None,
    ) -> list[SearchHit]:
        await self.setup()
        scope = " AND c.document_id = ANY(%(doc_ids)s)" if document_ids else ""
        base_params: dict[str, Any] = {"k": k}
        if document_ids:
            base_params["doc_ids"] = document_ids

        dense_sql = f"""
            SELECT c.document_id, c.ordinal, c.content, c.locator, d.filename
            FROM document_chunks c
            JOIN documents d ON d.id = c.document_id
            WHERE c.embedding IS NOT NULL{scope}
            ORDER BY c.embedding <=> %(emb)s::vector
            LIMIT %(k)s
        """
        sparse_sql = f"""
            SELECT c.document_id, c.ordinal, c.content, c.locator, d.filename,
                   ts_rank_cd(c.tsv, plainto_tsquery('english', %(q)s)) AS rank
            FROM document_chunks c
            JOIN documents d ON d.id = c.document_id
            WHERE c.tsv @@ plainto_tsquery('english', %(q)s){scope}
            ORDER BY rank DESC
            LIMIT %(k)s
        """
        from psycopg.rows import dict_row

        by_key: dict[str, dict[str, Any]] = {}
        async with self._pool.connection() as conn:
            await self._check_embedder_provenance(conn, record=False)
            async with conn.cursor(row_factory=dict_row) as cur:
                await cur.execute(dense_sql, {**base_params, "emb": _vector_literal(query_embedding)})
                dense_rows = await cur.fetchall()
                await cur.execute(sparse_sql, {**base_params, "q": query_text})
                sparse_rows = await cur.fetchall()

        dense_keys: list[str] = []
        for row in dense_rows:
            key = _key(row["document_id"], row["ordinal"])
            by_key.setdefault(key, row)
            dense_keys.append(key)
        sparse_keys: list[str] = []
        for row in sparse_rows:
            key = _key(row["document_id"], row["ordinal"])
            by_key.setdefault(key, row)
            sparse_keys.append(key)

        fused = reciprocal_rank_fusion([dense_keys, sparse_keys])
        hits: list[SearchHit] = []
        for key, score in fused[:k]:
            row = by_key[key]
            hits.append(
                SearchHit(
                    document_id=row["document_id"],
                    filename=row["filename"],
                    ordinal=row["ordinal"],
                    content=row["content"],
                    locator=row["locator"],
                    score=round(score, 6),
                )
            )
        return hits

    @staticmethod
    def _to_document(row: dict[str, Any]) -> DocumentRecord:
        return DocumentRecord(
            id=row["id"],
            filename=row["filename"],
            mime_type=row["mime_type"],
            size_bytes=row["size_bytes"],
            status=row["status"],
            error=row["error"],
            page_count=row["page_count"],
            chunk_count=row["chunk_count"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    @staticmethod
    def _to_chunk(row: dict[str, Any]) -> ChunkRecord:
        embedding = row["embedding"]
        return ChunkRecord(
            document_id=row["document_id"],
            ordinal=row["ordinal"],
            content=row["content"],
            locator=row["locator"],
            token_count=row["token_count"],
            content_sha=row["content_sha"],
            embedding=[float(x) for x in embedding] if embedding is not None else [],
        )

"""The async ingestion pipeline: extract -> chunk -> embed -> store."""

from __future__ import annotations

from pathlib import Path

from cerebro.config import settings
from cerebro.corpus import ChunkRecord, chunk_pages, get_corpus_store
from cerebro.embeddings import get_embedder
from cerebro.ingestion.extract import extract
from cerebro.logging import get_logger
from cerebro.schemas.documents import IngestionStatus

logger = get_logger("cerebro.ingestion.pipeline")


def stored_file_path(document_id: str) -> Path:
    """Return the on-disk path for a document's bytes."""
    return Path(settings.upload_dir) / document_id


async def ingest_document(document_id: str) -> None:
    """Run the full ingestion pipeline for one document."""
    store = get_corpus_store()
    log = logger.bind(document_id=document_id)

    doc = await store.get_document(document_id)
    if doc is None:
        log.warning("ingest.unknown_document")
        return
    if doc.status == IngestionStatus.READY:
        log.info("ingest.skip_already_ready")
        return

    path = stored_file_path(document_id)
    log.info("ingest.start", filename=doc.filename, mime_type=doc.mime_type)
    try:
        await store.update_status(document_id, IngestionStatus.EXTRACTING)
        pages = await extract(path, doc.mime_type)
        page_count = len(pages)
        log.info("ingest.extracted", page_count=page_count)

        await store.update_status(document_id, IngestionStatus.CHUNKING, page_count=page_count)
        chunks = chunk_pages(pages)
        if not chunks:
            raise ValueError("no chunks were produced (the document has no usable text).")
        log.info("ingest.chunked", chunk_count=len(chunks))

        await store.update_status(document_id, IngestionStatus.EMBEDDING)
        embedder = get_embedder()
        embeddings = await embedder.embed_documents([c.content for c in chunks])
        if len(embeddings) != len(chunks):
            raise RuntimeError(f"embedder returned {len(embeddings)} vectors for {len(chunks)} chunks.")

        records = [
            ChunkRecord(
                document_id=document_id,
                ordinal=chunk.ordinal,
                content=chunk.content,
                locator=chunk.locator,
                token_count=chunk.token_count,
                content_sha=chunk.content_sha,
                embedding=embedding,
            )
            for chunk, embedding in zip(chunks, embeddings, strict=True)
        ]
        await store.add_chunks(records)
        await store.update_status(
            document_id,
            IngestionStatus.READY,
            page_count=page_count,
            chunk_count=len(records),
        )
        log.info("ingest.ready", page_count=page_count, chunk_count=len(records))
    except Exception as exc:
        reason = f"{type(exc).__name__}: {exc}"
        log.warning("ingest.failed", error=reason)
        try:
            await store.update_status(document_id, IngestionStatus.FAILED, error=reason)
        except Exception:  # pragma: no cover - store write itself failing is exceptional
            log.exception("ingest.status_update_failed")

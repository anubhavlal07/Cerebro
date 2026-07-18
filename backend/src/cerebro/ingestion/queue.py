"""In-process ingestion queue: an ``asyncio.Queue`` drained by one worker task."""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import Awaitable, Callable
from typing import Protocol, runtime_checkable

from cerebro.corpus import CorpusStore
from cerebro.ingestion.pipeline import ingest_document
from cerebro.logging import get_logger
from cerebro.schemas.documents import IngestionStatus

logger = get_logger("cerebro.ingestion.queue")

_STOP_DRAIN_TIMEOUT_S = 10.0

_IN_PROGRESS = frozenset({IngestionStatus.EXTRACTING, IngestionStatus.CHUNKING, IngestionStatus.EMBEDDING})


@runtime_checkable
class IngestionQueue(Protocol):
    """Contract for the ingestion work queue (enqueue + worker lifecycle)."""

    async def enqueue(self, document_id: str) -> None:
        """Submit a document id for background ingestion."""
        ...

    async def start(self) -> None:
        """Start the worker (idempotent)."""
        ...

    async def stop(self) -> None:
        """Stop the worker, draining briefly then cancelling if needed."""
        ...


class InProcessIngestionQueue:
    """An ``asyncio.Queue`` drained by a single long-lived worker task."""

    def __init__(self, process: Callable[[str], Awaitable[None]] = ingest_document) -> None:
        self._queue: asyncio.Queue[str | None] = asyncio.Queue()
        self._process = process
        self._worker: asyncio.Task[None] | None = None

    async def enqueue(self, document_id: str) -> None:
        await self._queue.put(document_id)
        logger.info("ingest.enqueued", document_id=document_id, depth=self._queue.qsize())

    async def start(self) -> None:
        if self._worker is not None and not self._worker.done():
            return
        self._worker = asyncio.create_task(self._run(), name="ingestion-worker")
        logger.info("ingest.worker_started")

    async def stop(self) -> None:
        worker = self._worker
        if worker is None:
            return
        self._worker = None
        await self._queue.put(None)
        try:
            await asyncio.wait_for(worker, timeout=_STOP_DRAIN_TIMEOUT_S)
        except TimeoutError:
            logger.warning("ingest.worker_stop_timeout")
            worker.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await worker
        logger.info("ingest.worker_stopped")

    async def _run(self) -> None:
        """Pull ids until the shutdown sentinel; a bad document never kills the worker."""
        while True:
            document_id = await self._queue.get()
            try:
                if document_id is None:
                    return
                await self._process(document_id)
            except asyncio.CancelledError:
                raise
            except Exception:  # pragma: no cover - pipeline already guards; belt & braces
                logger.exception("ingest.worker_error", document_id=document_id)
            finally:
                self._queue.task_done()

    async def reconcile_orphans(self, store: CorpusStore) -> None:
        """Recover documents stranded by a restart (call once at startup, after start())."""
        docs = await store.list_documents()
        failed = 0
        requeued = 0
        for doc in docs:
            if doc.status in _IN_PROGRESS:
                await store.update_status(
                    doc.id,
                    IngestionStatus.FAILED,
                    error="Ingestion was interrupted by a server restart; please re-ingest.",
                )
                failed += 1
            elif doc.status == IngestionStatus.PENDING:
                await self.enqueue(doc.id)
                requeued += 1
        if failed or requeued:
            logger.info("ingest.reconciled", failed=failed, requeued=requeued)

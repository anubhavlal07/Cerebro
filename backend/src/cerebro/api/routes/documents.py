"""Document management API: upload + async ingestion, list/get/delete, re-ingest."""

from __future__ import annotations

import asyncio
import uuid
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, File, Response, UploadFile

from cerebro.api.deps import CorpusStoreDep, IngestionQueueDep
from cerebro.api.limits import limit_uploads
from cerebro.config import settings
from cerebro.corpus import DocumentRecord
from cerebro.ingestion.pipeline import stored_file_path
from cerebro.logging import get_logger
from cerebro.schemas.documents import (
    DocumentListResponse,
    DocumentModel,
    IngestionStatus,
    UploadResponse,
)

router = APIRouter(prefix="/documents", tags=["documents"])
logger = get_logger("cerebro.api.documents")

_CHUNK_BYTES = 1024 * 1024

_EXT_TO_MIME = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".txt": "text/plain",
    ".md": "text/markdown",
}
_GENERIC_TYPES = frozenset({"", "application/octet-stream", "binary/octet-stream"})

_PDF_MAGIC = b"%PDF"
_ZIP_MAGIC = b"PK\x03\x04"

_TERMINAL_STATUSES = frozenset({IngestionStatus.READY, IngestionStatus.FAILED})


class DocumentError(Exception):
    """A 4xx document API error, rendered as the standard ``ErrorResponse`` envelope."""

    def __init__(self, status_code: int, error: str, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.error = error
        self.detail = detail


def _allowed_ext_to_mime() -> dict[str, str]:
    """Extensions we accept right now, gated by ``settings.upload_allowed_mime``."""
    allowed = set(settings.upload_allowed_mime)
    return {ext: mime for ext, mime in _EXT_TO_MIME.items() if mime in allowed}


def _sniff_ok(ext: str, head: bytes) -> bool:
    """Cross-check a file's leading bytes against its claimed extension."""
    if ext == ".pdf":
        return head.startswith(_PDF_MAGIC)
    if ext == ".docx":
        return head.startswith(_ZIP_MAGIC)
    return b"\x00" not in head


def _to_model(record: DocumentRecord) -> DocumentModel:
    """Convert a store ``DocumentRecord`` into the API ``DocumentModel``."""
    return DocumentModel(
        id=record.id,
        filename=record.filename,
        mime_type=record.mime_type,
        size_bytes=record.size_bytes,
        status=IngestionStatus(record.status),
        error=record.error,
        page_count=record.page_count,
        chunk_count=record.chunk_count,
        created_at=record.created_at,
        updated_at=record.updated_at,
    )


async def _best_effort_delete(path: Path) -> None:
    """Delete a file if present, logging (not raising) on failure."""
    try:
        await asyncio.to_thread(path.unlink, missing_ok=True)
    except OSError as exc:
        logger.warning("document.file_delete_failed", path=str(path), error=str(exc))


async def _stream_to_disk(file: UploadFile, dest: Path, ext: str, filename: str) -> int:
    """Stream ``file`` to ``dest``, sniffing the header and enforcing the size cap."""
    total = 0
    first = True
    handle = dest.open("wb")
    try:
        while True:
            chunk = await file.read(_CHUNK_BYTES)
            if not chunk:
                break
            if first:
                if not _sniff_ok(ext, chunk[:8]):
                    raise DocumentError(
                        400, "content_mismatch", f"'{filename}': file content does not match its {ext} type."
                    )
                first = False
            total += len(chunk)
            if total > settings.upload_max_bytes:
                raise DocumentError(
                    413,
                    "file_too_large",
                    f"'{filename}': exceeds the {settings.upload_max_bytes}-byte upload limit.",
                )
            await asyncio.to_thread(handle.write, chunk)
    finally:
        handle.close()
    if total == 0:
        raise DocumentError(400, "empty_file", f"'{filename}': file is empty.")
    return total


@router.post("", response_model=UploadResponse, status_code=201, dependencies=[Depends(limit_uploads)])
async def upload_documents(
    store: CorpusStoreDep,
    queue: IngestionQueueDep,
    files: Annotated[list[UploadFile], File(...)],
) -> UploadResponse:
    """Accept one or more files, store + register them, and enqueue async ingestion."""
    if not files:
        raise DocumentError(400, "no_files", "At least one file is required.")
    if len(files) > settings.upload_max_files:
        raise DocumentError(
            400,
            "too_many_files",
            f"At most {settings.upload_max_files} files may be uploaded at once; got {len(files)}.",
        )

    ext_to_mime = _allowed_ext_to_mime()
    allowed_mimes = set(ext_to_mime.values())
    upload_dir = Path(settings.upload_dir)
    await asyncio.to_thread(upload_dir.mkdir, parents=True, exist_ok=True)

    staged: list[tuple[str, Path, str, str, int]] = []
    try:
        for file in files:
            filename = Path(file.filename or "").name  # basename only (path-traversal safe)
            if not filename:
                raise DocumentError(400, "invalid_filename", "Every uploaded file must have a filename.")
            ext = Path(filename).suffix.lower()
            if ext not in ext_to_mime:
                raise DocumentError(
                    415,
                    "unsupported_type",
                    f"'{filename}': '{ext}' files are not supported. Allowed: {sorted(ext_to_mime)}.",
                )
            declared = (file.content_type or "").split(";")[0].strip().lower()
            if declared and declared not in _GENERIC_TYPES and declared not in allowed_mimes:
                raise DocumentError(
                    415, "unsupported_type", f"'{filename}': declared content type '{declared}' is not allowed."
                )

            document_id = uuid.uuid4().hex
            dest = stored_file_path(document_id)
            try:
                size = await _stream_to_disk(file, dest, ext, filename)
            except BaseException:
                await _best_effort_delete(dest)
                raise
            staged.append((document_id, dest, filename, ext_to_mime[ext], size))
    except BaseException:
        # BaseException (not just Exception) so a client disconnect mid-batch --
        # asyncio.CancelledError -- still rolls back files staged earlier in this batch
        # before re-raising, instead of leaking them on disk.
        for _id, path, *_ in staged:
            await _best_effort_delete(path)
        raise

    models: list[DocumentModel] = []
    for document_id, _dest, filename, mime, size in staged:
        record = DocumentRecord(
            id=document_id,
            filename=filename,
            mime_type=mime,
            size_bytes=size,
            status=IngestionStatus.PENDING,
        )
        await store.add_document(record)
        await queue.enqueue(document_id)
        models.append(_to_model(record))
        logger.info("document.uploaded", document_id=document_id, filename=filename, size_bytes=size, mime_type=mime)

    return UploadResponse(documents=models)


@router.get("", response_model=DocumentListResponse)
async def list_documents(store: CorpusStoreDep) -> DocumentListResponse:
    """List all documents (newest first) with their current ingestion status."""
    records = await store.list_documents()
    return DocumentListResponse(documents=[_to_model(r) for r in records])


@router.get("/{document_id}", response_model=DocumentModel)
async def get_document(document_id: str, store: CorpusStoreDep) -> DocumentModel:
    """Return one document, or 404 if it is unknown."""
    record = await store.get_document(document_id)
    if record is None:
        raise DocumentError(404, "not_found", f"No document with id '{document_id}'.")
    return _to_model(record)


@router.delete("/{document_id}", status_code=204)
async def delete_document(document_id: str, store: CorpusStoreDep) -> Response:
    """Delete a document (its chunks cascade) and best-effort remove its stored bytes."""
    existed = await store.delete_document(document_id)
    if not existed:
        raise DocumentError(404, "not_found", f"No document with id '{document_id}'.")
    await _best_effort_delete(stored_file_path(document_id))
    logger.info("document.deleted", document_id=document_id)
    return Response(status_code=204)


@router.post("/{document_id}/reingest", response_model=DocumentModel, dependencies=[Depends(limit_uploads)])
async def reingest_document(
    document_id: str,
    store: CorpusStoreDep,
    queue: IngestionQueueDep,
) -> DocumentModel:
    """Reset a document to ``pending`` (dropping prior chunks/error) and re-enqueue it."""
    record = await store.get_document(document_id)
    if record is None:
        raise DocumentError(404, "not_found", f"No document with id '{document_id}'.")

    # Only re-ingest from a terminal state. Re-ingesting while an original run is still
    # pending/extracting/chunking/embedding would delete + re-enqueue the same id, letting
    # two runs interleave on it. Reject until the in-flight run reaches ready/failed.
    if IngestionStatus(record.status) not in _TERMINAL_STATUSES:
        raise DocumentError(
            409,
            "ingestion_in_progress",
            f"Document '{document_id}' is still being ingested (status: {record.status}); "
            "wait for it to finish or fail before re-ingesting.",
        )

    if not stored_file_path(document_id).exists():
        raise DocumentError(
            409, "source_missing", "The original uploaded file is no longer available; re-upload the document."
        )

    await store.delete_document(document_id)
    fresh = DocumentRecord(
        id=record.id,
        filename=record.filename,
        mime_type=record.mime_type,
        size_bytes=record.size_bytes,
        status=IngestionStatus.PENDING,
        created_at=record.created_at,
    )
    await store.add_document(fresh)
    await queue.enqueue(document_id)
    logger.info("document.reingest", document_id=document_id)
    return _to_model(fresh)

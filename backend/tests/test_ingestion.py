"""Hermetic tests for the async ingestion pipeline, extractor, and orphan reconcile."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import pytest
from docx import Document as DocxDocument
from fpdf import FPDF
from pypdf import PdfWriter

from cerebro.corpus import DocumentRecord, InMemoryCorpusStore
from cerebro.ingestion import pipeline as pipeline_module
from cerebro.ingestion.extract import extract
from cerebro.ingestion.pipeline import ingest_document, stored_file_path
from cerebro.ingestion.queue import InProcessIngestionQueue
from cerebro.schemas.documents import IngestionStatus

_PDF_MIME = "application/pdf"
_DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


class _RecordingStore(InMemoryCorpusStore):
    """In-memory store that records the sequence of statuses it is advanced through."""

    def __init__(self) -> None:
        super().__init__()
        self.status_log: list[str] = []

    async def update_status(self, document_id: str, status: str, **kwargs: object) -> None:  # type: ignore[override]
        self.status_log.append(status)
        await super().update_status(document_id, status, **kwargs)  # type: ignore[arg-type]


def _make_pdf(path: Path, pages: Sequence[str]) -> None:
    pdf = FPDF()
    for text in pages:
        pdf.add_page()
        pdf.set_font("helvetica", size=12)
        pdf.cell(0, 10, text)
    pdf.output(str(path))


def _make_blank_pdf(path: Path) -> None:
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    with path.open("wb") as fh:
        writer.write(fh)


def _make_docx(path: Path, sections: Sequence[tuple[str, str]]) -> None:
    doc = DocxDocument()
    for heading, body in sections:
        doc.add_heading(heading, level=1)
        doc.add_paragraph(body)
    doc.save(str(path))


@pytest.fixture
def upload_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    d = tmp_path / "uploads"
    d.mkdir()
    monkeypatch.setattr(pipeline_module.settings, "upload_dir", str(d))
    return d


async def _register(store: InMemoryCorpusStore, doc_id: str, filename: str, mime: str) -> None:
    await store.add_document(
        DocumentRecord(id=doc_id, filename=filename, mime_type=mime, size_bytes=1, status=IngestionStatus.PENDING)
    )


async def test_pipeline_advances_pending_to_ready_with_counts(
    upload_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = _RecordingStore()
    monkeypatch.setattr(pipeline_module, "get_corpus_store", lambda: store)

    doc_id = "doc-happy"
    await _register(store, doc_id, "notes.txt", "text/plain")
    stored_file_path(doc_id).write_text("dense retrieval and sparse retrieval fused by rrf", encoding="utf-8")

    await ingest_document(doc_id)

    assert store.status_log == [
        IngestionStatus.EXTRACTING,
        IngestionStatus.CHUNKING,
        IngestionStatus.EMBEDDING,
        IngestionStatus.READY,
    ]
    final = await store.get_document(doc_id)
    assert final is not None
    assert final.status == IngestionStatus.READY
    assert final.page_count == 1
    assert final.chunk_count is not None and final.chunk_count >= 1
    assert final.error is None
    chunk = await store.get_chunk(doc_id, 0)
    assert chunk is not None and len(chunk.embedding) > 0, "chunks are persisted with embeddings"


async def test_pipeline_failure_sets_failed_with_reason_and_never_raises(
    upload_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = _RecordingStore()
    monkeypatch.setattr(pipeline_module, "get_corpus_store", lambda: store)

    doc_id = "doc-empty"
    await _register(store, doc_id, "blank.txt", "text/plain")
    stored_file_path(doc_id).write_text("   \n\t  ", encoding="utf-8")

    assert await ingest_document(doc_id) is None

    final = await store.get_document(doc_id)
    assert final is not None
    assert final.status == IngestionStatus.FAILED
    assert final.error and "empty" in final.error.lower()
    assert IngestionStatus.READY not in store.status_log


async def test_pipeline_missing_source_file_fails_cleanly(upload_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    store = _RecordingStore()
    monkeypatch.setattr(pipeline_module, "get_corpus_store", lambda: store)

    doc_id = "doc-nofile"
    await _register(store, doc_id, "gone.pdf", _PDF_MIME)

    assert await ingest_document(doc_id) is None
    final = await store.get_document(doc_id)
    assert final is not None and final.status == IngestionStatus.FAILED
    assert final.error


async def test_pipeline_unknown_document_is_noop(monkeypatch: pytest.MonkeyPatch) -> None:
    store = _RecordingStore()
    monkeypatch.setattr(pipeline_module, "get_corpus_store", lambda: store)
    assert await ingest_document("does-not-exist") is None
    assert store.status_log == []


async def test_pipeline_ready_document_is_noop(upload_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    store = _RecordingStore()
    monkeypatch.setattr(pipeline_module, "get_corpus_store", lambda: store)

    doc_id = "doc-idem"
    await _register(store, doc_id, "notes.md", "text/markdown")
    stored_file_path(doc_id).write_text("# Heading\n\nsome markdown body about retrieval", encoding="utf-8")

    await ingest_document(doc_id)
    assert (await store.get_document(doc_id)).status == IngestionStatus.READY  # type: ignore[union-attr]

    store.status_log.clear()
    await ingest_document(doc_id)
    assert store.status_log == [], "re-ingesting a ready document does no work"


class _RecordingQueue(InProcessIngestionQueue):
    """Queue that records enqueued ids (worker never started, so nothing is processed)."""

    def __init__(self) -> None:
        super().__init__()
        self.enqueued: list[str] = []

    async def enqueue(self, document_id: str) -> None:
        self.enqueued.append(document_id)
        await super().enqueue(document_id)


async def test_reconcile_orphans_fails_inflight_and_requeues_pending() -> None:
    store = InMemoryCorpusStore()
    statuses = {
        "d-extract": IngestionStatus.EXTRACTING,
        "d-chunk": IngestionStatus.CHUNKING,
        "d-embed": IngestionStatus.EMBEDDING,
        "d-pending": IngestionStatus.PENDING,
        "d-ready": IngestionStatus.READY,
        "d-failed": IngestionStatus.FAILED,
    }
    for doc_id, status in statuses.items():
        await store.add_document(
            DocumentRecord(id=doc_id, filename=f"{doc_id}.txt", mime_type="text/plain", size_bytes=1, status=status)
        )

    queue = _RecordingQueue()
    await queue.reconcile_orphans(store)

    for doc_id in ("d-extract", "d-chunk", "d-embed"):
        doc = await store.get_document(doc_id)
        assert doc is not None and doc.status == IngestionStatus.FAILED
        assert doc.error and "interrupted" in doc.error.lower()

    assert queue.enqueued == ["d-pending"]
    assert (await store.get_document("d-pending")).status == IngestionStatus.PENDING  # type: ignore[union-attr]
    assert (await store.get_document("d-ready")).status == IngestionStatus.READY  # type: ignore[union-attr]
    assert (await store.get_document("d-failed")).status == IngestionStatus.FAILED  # type: ignore[union-attr]


async def test_reconcile_orphans_empty_corpus_is_noop() -> None:
    queue = _RecordingQueue()
    await queue.reconcile_orphans(InMemoryCorpusStore())
    assert queue.enqueued == []


async def test_extract_txt(tmp_path: Path) -> None:
    p = tmp_path / "a.txt"
    p.write_text("plain text body\nwith two lines", encoding="utf-8")
    spans = await extract(p, "text/plain")
    assert spans == ["plain text body\nwith two lines"]


async def test_extract_markdown(tmp_path: Path) -> None:
    p = tmp_path / "a.md"
    p.write_text("# Title\n\nmarkdown paragraph", encoding="utf-8")
    spans = await extract(p, "text/markdown")
    assert len(spans) == 1
    assert "markdown paragraph" in spans[0]


async def test_extract_pdf_one_span_per_page(tmp_path: Path) -> None:
    p = tmp_path / "a.pdf"
    _make_pdf(p, ["First page about vectors", "Second page about ranking"])
    spans = await extract(p, _PDF_MIME)
    assert len(spans) == 2
    assert "First page" in spans[0]
    assert "Second page" in spans[1]


async def test_extract_docx_heading_delimited_sections(tmp_path: Path) -> None:
    p = tmp_path / "a.docx"
    _make_docx(p, [("Intro", "the introduction body"), ("Methods", "the methods body")])
    spans = await extract(p, _DOCX_MIME)
    assert len(spans) == 2
    assert "introduction body" in spans[0]
    assert "methods body" in spans[1]


async def test_extract_pdf_without_text_layer_fails_cleanly(tmp_path: Path) -> None:
    p = tmp_path / "scan.pdf"
    _make_blank_pdf(p)
    with pytest.raises(ValueError, match="no extractable text layer"):
        await extract(p, _PDF_MIME)


async def test_extract_missing_file_raises_filenotfound(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        await extract(tmp_path / "nope.txt", "text/plain")


async def test_extract_unsupported_mime_raises(tmp_path: Path) -> None:
    p = tmp_path / "x.bin"
    p.write_bytes(b"\x00\x01\x02")
    with pytest.raises(ValueError, match="unsupported mime type"):
        await extract(p, "application/zip")


async def test_pipeline_ingests_a_real_pdf(upload_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    store = _RecordingStore()
    monkeypatch.setattr(pipeline_module, "get_corpus_store", lambda: store)

    doc_id = "doc-pdf"
    await _register(store, doc_id, "paper.pdf", _PDF_MIME)
    _make_pdf(stored_file_path(doc_id), ["retrieval augmented generation overview", "hybrid search evaluation"])

    await ingest_document(doc_id)

    final = await store.get_document(doc_id)
    assert final is not None and final.status == IngestionStatus.READY
    assert final.page_count == 2
    assert final.chunk_count == 2
    assert (await store.get_chunk(doc_id, 0)).locator == "p.1"  # type: ignore[union-attr]
    assert (await store.get_chunk(doc_id, 1)).locator == "p.2"  # type: ignore[union-attr]

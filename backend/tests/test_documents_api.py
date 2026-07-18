"""Documents API tests driven in-process over httpx ASGITransport (like test_api.py)."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import httpx
import pytest

from cerebro.api.main import create_app
from cerebro.config import settings
from cerebro.corpus import InMemoryCorpusStore
from cerebro.ingestion.pipeline import stored_file_path


class _RecordingQueue:
    """Satisfies the IngestionQueue protocol; records ids without processing them."""

    def __init__(self) -> None:
        self.enqueued: list[str] = []

    async def enqueue(self, document_id: str) -> None:
        self.enqueued.append(document_id)

    async def start(self) -> None:  # pragma: no cover - not used in tests
        return None

    async def stop(self) -> None:  # pragma: no cover - not used in tests
        return None


@pytest.fixture
def store() -> InMemoryCorpusStore:
    return InMemoryCorpusStore()


@pytest.fixture
def queue() -> _RecordingQueue:
    return _RecordingQueue()


@pytest.fixture(autouse=True)
def _upload_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    d = tmp_path / "uploads"
    monkeypatch.setattr(settings, "upload_dir", str(d))
    return d


def _client(store: InMemoryCorpusStore, queue: _RecordingQueue) -> httpx.AsyncClient:
    app = create_app()
    app.state.corpus_store = store
    app.state.ingestion_queue = queue
    transport = httpx.ASGITransport(app=app)
    return httpx.AsyncClient(transport=transport, base_url="http://test", timeout=30)


@pytest.fixture
async def client(store: InMemoryCorpusStore, queue: _RecordingQueue) -> Iterator[httpx.AsyncClient]:
    async with _client(store, queue) as c:
        yield c


def _txt(name: str = "notes.txt", body: bytes = b"grounded corpus retrieval body text") -> list:
    return [("files", (name, body, "text/plain"))]


async def test_upload_returns_pending_and_enqueues(
    client: httpx.AsyncClient, queue: _RecordingQueue, _upload_dir: Path
) -> None:
    resp = await client.post("/documents", files=_txt())
    assert resp.status_code == 201

    docs = resp.json()["documents"]
    assert len(docs) == 1
    doc = docs[0]
    assert doc["status"] == "pending"
    assert doc["filename"] == "notes.txt"
    assert doc["mime_type"] == "text/plain"
    assert doc["size_bytes"] > 0

    assert queue.enqueued == [doc["id"]]
    assert stored_file_path(doc["id"]).exists()
    assert not (_upload_dir / "notes.txt").exists()


async def test_list_then_get_by_id(client: httpx.AsyncClient) -> None:
    created = (await client.post("/documents", files=_txt())).json()["documents"][0]

    listed = (await client.get("/documents")).json()["documents"]
    assert [d["id"] for d in listed] == [created["id"]]

    fetched = await client.get(f"/documents/{created['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["id"] == created["id"]


async def test_get_unknown_returns_404_envelope(client: httpx.AsyncClient) -> None:
    resp = await client.get("/documents/nope")
    assert resp.status_code == 404
    body = resp.json()
    assert body["error"] == "not_found"
    assert "detail" in body


async def test_delete_then_404(client: httpx.AsyncClient, _upload_dir: Path) -> None:
    created = (await client.post("/documents", files=_txt())).json()["documents"][0]
    path = stored_file_path(created["id"])
    assert path.exists()

    deleted = await client.delete(f"/documents/{created['id']}")
    assert deleted.status_code == 204

    assert (await client.get(f"/documents/{created['id']}")).status_code == 404
    assert not path.exists(), "stored bytes are best-effort removed on delete"

    assert (await client.delete(f"/documents/{created['id']}")).status_code == 404


async def test_reingest_resets_to_pending_and_reenqueues(
    client: httpx.AsyncClient, store: InMemoryCorpusStore, queue: _RecordingQueue
) -> None:
    created = (await client.post("/documents", files=_txt())).json()["documents"][0]
    doc_id = created["id"]
    await store.update_status(doc_id, "ready", page_count=1, chunk_count=1)

    resp = await client.post(f"/documents/{doc_id}/reingest")
    assert resp.status_code == 200
    assert resp.json()["status"] == "pending"
    assert queue.enqueued == [doc_id, doc_id], "reingest re-enqueues the same document"


async def test_reingest_unknown_is_404(client: httpx.AsyncClient) -> None:
    assert (await client.post("/documents/nope/reingest")).status_code == 404


async def test_reject_bad_extension(client: httpx.AsyncClient, queue: _RecordingQueue) -> None:
    resp = await client.post("/documents", files=[("files", ("malware.exe", b"MZ...", "text/plain"))])
    assert resp.status_code == 415
    assert resp.json()["error"] == "unsupported_type"
    assert queue.enqueued == [], "a rejected batch enqueues nothing"


async def test_reject_declared_content_type_not_allowed(client: httpx.AsyncClient) -> None:
    resp = await client.post("/documents", files=[("files", ("notes.txt", b"hi", "application/x-evil"))])
    assert resp.status_code == 415
    assert resp.json()["error"] == "unsupported_type"


async def test_reject_magic_byte_mismatch(client: httpx.AsyncClient, _upload_dir: Path) -> None:
    resp = await client.post("/documents", files=[("files", ("fake.pdf", b"this is not a pdf", "application/pdf"))])
    assert resp.status_code == 400
    assert resp.json()["error"] == "content_mismatch"
    assert list(_upload_dir.glob("*")) == []


async def test_reject_oversize(client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch, _upload_dir: Path) -> None:
    monkeypatch.setattr(settings, "upload_max_bytes", 8)
    resp = await client.post("/documents", files=_txt(body=b"way more than eight bytes"))
    assert resp.status_code == 413
    assert resp.json()["error"] == "file_too_large"
    assert list(_upload_dir.glob("*")) == [], "the partial oversize file is cleaned up"


async def test_reject_too_many_files(client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "upload_max_files", 1)
    files = [("files", ("a.txt", b"aaa", "text/plain")), ("files", ("b.txt", b"bbb", "text/plain"))]
    resp = await client.post("/documents", files=files)
    assert resp.status_code == 400
    assert resp.json()["error"] == "too_many_files"


async def test_reject_empty_file(client: httpx.AsyncClient) -> None:
    resp = await client.post("/documents", files=[("files", ("empty.txt", b"", "text/plain"))])
    assert resp.status_code == 400
    assert resp.json()["error"] == "empty_file"


async def test_path_traversal_filename_is_neutralized(client: httpx.AsyncClient, _upload_dir: Path) -> None:
    resp = await client.post(
        "/documents",
        files=[("files", ("../../etc/evil.txt", b"harmless body", "text/plain"))],
    )
    assert resp.status_code == 201
    doc = resp.json()["documents"][0]

    assert doc["filename"] == "evil.txt"
    stored = stored_file_path(doc["id"])
    assert stored.exists()
    assert stored.parent == _upload_dir, "the stored path never escaped the upload dir"
    assert not (_upload_dir / "evil.txt").exists()


async def test_rejected_batch_is_atomic(
    client: httpx.AsyncClient, store: InMemoryCorpusStore, queue: _RecordingQueue, _upload_dir: Path
) -> None:
    files = [
        ("files", ("good.txt", b"a valid text body", "text/plain")),
        ("files", ("bad.exe", b"nope", "text/plain")),
    ]
    resp = await client.post("/documents", files=files)
    assert resp.status_code == 415
    assert (await client.get("/documents")).json()["documents"] == []
    assert queue.enqueued == []
    assert list(_upload_dir.glob("*")) == [], "staged bytes from the good file are rolled back"


async def test_upload_multiple_files(client: httpx.AsyncClient, queue: _RecordingQueue) -> None:
    files = [
        ("files", ("a.txt", b"first document body", "text/plain")),
        ("files", ("b.md", b"# second\n\ndocument body", "text/markdown")),
    ]
    resp = await client.post("/documents", files=files)
    assert resp.status_code == 201
    docs = resp.json()["documents"]
    assert {d["filename"] for d in docs} == {"a.txt", "b.md"}
    assert len(queue.enqueued) == 2

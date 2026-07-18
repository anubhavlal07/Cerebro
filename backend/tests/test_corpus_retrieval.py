"""Hermetic tests for the corpus RAG core: embedder, chunker, RRF fusion, retrieval."""

from __future__ import annotations

import math
from collections.abc import Awaitable, Callable

import pytest

from cerebro.config import settings
from cerebro.corpus import (
    DocumentRecord,
    InMemoryCorpusStore,
    RetrievalTool,
    chunk_pages,
    chunk_text,
    content_sha,
    reciprocal_rank_fusion,
)
from cerebro.corpus.fusion import RRF_K
from cerebro.embeddings import MockEmbedder, get_embedder


async def test_mock_embedder_is_deterministic_and_unit_norm() -> None:
    embedder = MockEmbedder(settings.embedding_dim)
    v1 = await embedder.embed_query("hybrid corpus retrieval")
    v2 = await embedder.embed_query("hybrid corpus retrieval")

    assert v1 == v2, "identical text must map to an identical vector"
    assert len(v1) == settings.embedding_dim
    assert math.isclose(math.sqrt(sum(x * x for x in v1)), 1.0, rel_tol=1e-9), "vectors are L2-normalised"


async def test_mock_embedder_distinguishes_text() -> None:
    embedder = MockEmbedder(settings.embedding_dim)
    assert await embedder.embed_query("alpha") != await embedder.embed_query("beta")


async def test_mock_embedder_batch_preserves_order_and_matches_query() -> None:
    embedder = MockEmbedder(settings.embedding_dim)
    texts = ["one", "two", "three"]
    docs = await embedder.embed_documents(texts)

    assert len(docs) == len(texts)
    for text, vec in zip(texts, docs, strict=True):
        assert vec == await embedder.embed_query(text), "embed_documents must agree with embed_query per item"


async def test_get_embedder_offline_returns_mock_at_configured_dim() -> None:
    embedder = get_embedder()
    assert isinstance(embedder, MockEmbedder)
    assert embedder.dim == settings.embedding_dim
    assert embedder.model == "mock-embedding"


async def test_chunk_text_is_deterministic() -> None:
    text = " ".join(f"w{i}" for i in range(50))
    a = chunk_text(text, locator="S1", chunk_size_tokens=10, chunk_overlap_tokens=3)
    b = chunk_text(text, locator="S1", chunk_size_tokens=10, chunk_overlap_tokens=3)

    assert [(c.ordinal, c.content, c.content_sha, c.locator) for c in a] == [
        (c.ordinal, c.content, c.content_sha, c.locator) for c in b
    ]
    assert [c.ordinal for c in a] == list(range(len(a))), "ordinals are contiguous from 0"


async def test_chunk_text_overlap_is_exact() -> None:
    words = [f"w{i}" for i in range(10)]
    chunks = chunk_text(" ".join(words), chunk_size_tokens=4, chunk_overlap_tokens=2)

    assert [c.content for c in chunks] == [
        "w0 w1 w2 w3",
        "w2 w3 w4 w5",
        "w4 w5 w6 w7",
        "w6 w7 w8 w9",
    ]
    overlap = 2
    for prev, nxt in zip(chunks, chunks[1:], strict=False):
        tail = prev.content.split()[-overlap:]
        head = nxt.content.split()[:overlap]
        assert tail == head, "adjacent chunks share exactly the overlap window"


async def test_chunk_pages_tags_locators_per_page() -> None:
    chunks = chunk_pages(["first page text", "second page text"], chunk_size_tokens=50)
    locators = [c.locator for c in chunks]
    assert locators == ["p.1", "p.2"], "each page's chunks carry its p.N locator"


async def test_chunk_dedup_by_content_hash_across_pages() -> None:
    chunks = chunk_pages(["repeated body", "repeated body"], chunk_size_tokens=50)
    assert len(chunks) == 1
    assert chunks[0].locator == "p.1"
    assert chunks[0].content_sha == content_sha("repeated body")


async def test_chunk_segments_never_span_page_boundaries() -> None:
    chunks = chunk_pages(["aaa bbb", "ccc ddd"], chunk_size_tokens=100)
    assert {c.locator for c in chunks} == {"p.1", "p.2"}
    assert all(len(c.content.split()) == 2 for c in chunks)


def test_rrf_is_deterministic() -> None:
    lists = [["x", "y", "z"], ["y", "w"]]
    assert reciprocal_rank_fusion(lists) == reciprocal_rank_fusion(lists)


def test_rrf_orders_by_summed_reciprocal_rank() -> None:
    fused = reciprocal_rank_fusion([["x", "y", "z"], ["y"]])
    keys = [key for key, _ in fused]
    assert keys == ["y", "x", "z"]

    y_score = next(s for k, s in fused if k == "y")
    assert math.isclose(y_score, 1 / (RRF_K + 2) + 1 / (RRF_K + 1))


def test_rrf_tie_breaks_by_key_ascending() -> None:
    fused = reciprocal_rank_fusion([["b"], ["a"]])
    assert [key for key, _ in fused] == ["a", "b"]
    assert math.isclose(fused[0][1], fused[1][1]), "the tie is a genuine score tie"


def test_rrf_weights_shift_ordering() -> None:
    unweighted = [key for key, _ in reciprocal_rank_fusion([["a"], ["b"]])]
    assert unweighted == ["a", "b"]
    weighted = [key for key, _ in reciprocal_rank_fusion([["a"], ["b"]], weights=[1.0, 5.0])]
    assert weighted == ["b", "a"], "weighting the second arm promotes its key"


async def _fresh_tool(
    seed_document: Callable[..., Awaitable[DocumentRecord]],
) -> tuple[RetrievalTool, InMemoryCorpusStore, DocumentRecord]:
    store = InMemoryCorpusStore()
    doc = await seed_document(
        store,
        doc_id="doc-1",
        filename="vector-search.txt",
        pages=["hybrid retrieval fuses dense and sparse arms", "reciprocal rank fusion combines ranked lists"],
    )
    tool = RetrievalTool(store, get_embedder())
    return tool, store, doc


async def test_retrieval_tool_returns_namespaced_wellformed_results(
    seed_document: Callable[..., Awaitable[DocumentRecord]],
) -> None:
    tool, store, doc = await _fresh_tool(seed_document)
    results = await tool.search("dense and sparse fusion", max_results=5)

    assert results, "a seeded corpus must return hits"
    for r in results:
        assert r.url.startswith(f"doc://{doc.id}#chunk=")
        ordinal = int(r.url.rsplit("=", 1)[1])
        chunk = await store.get_chunk(doc.id, ordinal)
        assert chunk is not None
        assert r.title == doc.filename
        assert r.snippet == chunk.content, "the snippet is the retrieved chunk content"
        assert isinstance(r.score, float)


async def test_retrieval_tool_empty_corpus_returns_empty_never_raises() -> None:
    tool = RetrievalTool(InMemoryCorpusStore(), get_embedder())
    assert await tool.search("anything at all", max_results=5) == []


async def test_retrieval_tool_swallows_store_failure() -> None:
    class _BoomStore(InMemoryCorpusStore):
        async def hybrid_search(self, *args: object, **kwargs: object) -> list:  # type: ignore[override]
            raise RuntimeError("store outage")

    tool = RetrievalTool(_BoomStore(), get_embedder())
    assert await tool.search("q", max_results=3) == [], "a store outage degrades to no findings"


async def test_get_chunk_round_trips(
    seed_document: Callable[..., Awaitable[DocumentRecord]],
) -> None:
    store = InMemoryCorpusStore()
    await seed_document(store, doc_id="rt", pages=["alpha beta gamma delta"], filename="rt.txt")

    chunk = await store.get_chunk("rt", 0)
    assert chunk is not None
    assert chunk.document_id == "rt"
    assert chunk.ordinal == 0
    assert chunk.content == "alpha beta gamma delta"
    assert chunk.locator == "p.1"
    assert chunk.content_sha == content_sha("alpha beta gamma delta")
    assert len(chunk.embedding) == settings.embedding_dim

    assert await store.get_chunk("rt", 999) is None, "unknown ordinal yields None"
    assert await store.get_chunk("nope", 0) is None, "unknown document yields None"


async def test_retrieval_tool_scopes_to_document_ids(
    seed_document: Callable[..., Awaitable[DocumentRecord]],
) -> None:
    store = InMemoryCorpusStore()
    await seed_document(store, doc_id="d1", pages=["quantum entanglement basics"], filename="d1.txt")
    await seed_document(store, doc_id="d2", pages=["classical mechanics basics"], filename="d2.txt")

    scoped = RetrievalTool(store, get_embedder(), document_ids=["d1"])
    results = await scoped.search("basics", max_results=10)

    assert results, "scoped search still returns hits from the allowed document"
    assert {r.url.split("//")[1].split("#")[0] for r in results} == {"d1"}


def test_document_record_defaults_are_sane() -> None:
    rec = DocumentRecord(id="x", filename="f.txt", mime_type="text/plain", size_bytes=1, status="pending")
    assert rec.created_at <= rec.updated_at
    assert rec.error is None and rec.page_count is None and rec.chunk_count is None


@pytest.mark.parametrize("bad", ["not-a-doc-url", "doc://missing", "https://example.com"])
async def test_retrieval_tool_handles_various_queries(
    bad: str, seed_document: Callable[..., Awaitable[DocumentRecord]]
) -> None:
    tool, _store, _doc = await _fresh_tool(seed_document)
    out = await tool.search(bad, max_results=3)
    assert isinstance(out, list)

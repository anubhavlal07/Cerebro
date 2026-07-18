"""Corpus RAG core: chunking, embeddings-backed stores, and hybrid retrieval."""

from __future__ import annotations

from cerebro.corpus.chunk import Chunk, Segment, chunk_pages, chunk_segments, chunk_text, content_sha
from cerebro.corpus.fusion import reciprocal_rank_fusion
from cerebro.corpus.retrieval import RetrievalTool, get_corpus_tool
from cerebro.corpus.store import (
    ChunkRecord,
    CorpusStore,
    DocumentRecord,
    InMemoryCorpusStore,
    SearchHit,
    get_corpus_store,
)

__all__ = [
    "Chunk",
    "ChunkRecord",
    "CorpusStore",
    "DocumentRecord",
    "InMemoryCorpusStore",
    "RetrievalTool",
    "SearchHit",
    "Segment",
    "chunk_pages",
    "chunk_segments",
    "chunk_text",
    "content_sha",
    "get_corpus_store",
    "get_corpus_tool",
    "reciprocal_rank_fusion",
]

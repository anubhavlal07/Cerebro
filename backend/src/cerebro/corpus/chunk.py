"""Deterministic, token-aware chunking for the corpus."""

from __future__ import annotations

import hashlib
from collections.abc import Sequence
from dataclasses import dataclass

from cerebro.config import settings


@dataclass(slots=True, frozen=True)
class Segment:
    """A span of source text with the locator to attribute its chunks to."""

    locator: str | None
    text: str


@dataclass(slots=True, frozen=True)
class Chunk:
    """One retrievable unit produced by the chunker (pre-embedding)."""

    ordinal: int
    content: str
    locator: str | None
    token_count: int
    content_sha: str


def content_sha(text: str) -> str:
    """Stable content hash used for chunk de-duplication (and as a store key part)."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _count_tokens(text: str) -> int:
    """Approximate token count by whitespace-delimited words."""
    return len(text.split())


def chunk_segments(
    segments: Sequence[Segment],
    *,
    chunk_size_tokens: int | None = None,
    chunk_overlap_tokens: int | None = None,
) -> list[Chunk]:
    """Split labelled ``segments`` into overlapping, de-duplicated chunks."""
    size = chunk_size_tokens if chunk_size_tokens is not None else settings.chunk_size_tokens
    overlap = chunk_overlap_tokens if chunk_overlap_tokens is not None else settings.chunk_overlap_tokens
    size = max(1, size)
    overlap = max(0, min(overlap, size - 1))
    step = size - overlap

    seen: set[str] = set()
    chunks: list[Chunk] = []
    ordinal = 0
    for segment in segments:
        words = segment.text.split()
        n = len(words)
        if n == 0:
            continue
        for start in range(0, n, step):
            window = words[start : start + size]
            content = " ".join(window)
            sha = content_sha(content)
            if sha not in seen:
                seen.add(sha)
                chunks.append(
                    Chunk(
                        ordinal=ordinal,
                        content=content,
                        locator=segment.locator,
                        token_count=len(window),
                        content_sha=sha,
                    )
                )
                ordinal += 1
            if start + size >= n:
                break
    return chunks


def chunk_pages(
    pages: Sequence[str],
    *,
    chunk_size_tokens: int | None = None,
    chunk_overlap_tokens: int | None = None,
) -> list[Chunk]:
    """Chunk a page-delimited document, tagging chunks with ``p.{n}`` locators."""
    segments = [Segment(locator=f"p.{i + 1}", text=page) for i, page in enumerate(pages)]
    return chunk_segments(
        segments,
        chunk_size_tokens=chunk_size_tokens,
        chunk_overlap_tokens=chunk_overlap_tokens,
    )


def chunk_text(
    text: str,
    *,
    locator: str | None = None,
    chunk_size_tokens: int | None = None,
    chunk_overlap_tokens: int | None = None,
) -> list[Chunk]:
    """Chunk a single unpaginated blob of text under one (optional) locator."""
    return chunk_segments(
        [Segment(locator=locator, text=text)],
        chunk_size_tokens=chunk_size_tokens,
        chunk_overlap_tokens=chunk_overlap_tokens,
    )

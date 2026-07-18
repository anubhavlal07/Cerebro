"""Provider-agnostic text embeddings for the corpus RAG tool."""

from __future__ import annotations

import hashlib
import math
from typing import Protocol, runtime_checkable

from cerebro.config import settings
from cerebro.logging import get_logger

logger = get_logger("cerebro.embeddings")

_BYTES_PER_FLOAT = 4
_UINT32_MAX = 0xFFFFFFFF

_MOCK_MODEL = "mock-embedding"


@runtime_checkable
class Embedder(Protocol):
    """Turns text into fixed-width vectors, with provenance metadata attached."""

    model: str
    dim: int

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Embed a batch of documents, preserving input order."""
        ...

    async def embed_query(self, text: str) -> list[float]:
        """Embed a single query string."""
        ...


class MockEmbedder:
    """Deterministic, offline embedder."""

    def __init__(self, dim: int) -> None:
        self.model = _MOCK_MODEL
        self.dim = dim

    def _vector(self, text: str) -> list[float]:
        seed = hashlib.sha256(text.encode("utf-8")).digest()
        out: list[float] = []
        counter = 0
        while len(out) < self.dim:
            block = hashlib.sha256(seed + counter.to_bytes(4, "big")).digest()
            for j in range(0, len(block), _BYTES_PER_FLOAT):
                if len(out) >= self.dim:
                    break
                val = int.from_bytes(block[j : j + _BYTES_PER_FLOAT], "big")
                out.append((val / _UINT32_MAX) * 2.0 - 1.0)
            counter += 1
        norm = math.sqrt(sum(x * x for x in out)) or 1.0
        return [x / norm for x in out]

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vector(t) for t in texts]

    async def embed_query(self, text: str) -> list[float]:
        return self._vector(text)


class GoogleEmbedder:
    """Google Generative AI embeddings, pinned to ``settings.embedding_dim``."""

    def __init__(self, model: str, dim: int, api_key: str) -> None:
        from langchain_google_genai import GoogleGenerativeAIEmbeddings

        self.model = model
        self.dim = dim
        self._client = GoogleGenerativeAIEmbeddings(
            model=model,
            google_api_key=api_key,
            output_dimensionality=dim,
        )

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return await self._client.aembed_documents(texts)

    async def embed_query(self, text: str) -> list[float]:
        return await self._client.aembed_query(text)


def get_embedder() -> Embedder:
    """Return the configured embedder (Google if keyed, else the offline mock)."""
    provider = settings.active_embedding_provider
    if provider == "google" and settings.google_api_key:
        logger.info("embedder.selected", provider="google", model=settings.embedding_model, dim=settings.embedding_dim)
        return GoogleEmbedder(settings.embedding_model, settings.embedding_dim, settings.google_api_key)
    logger.info("embedder.selected", provider="mock", dim=settings.embedding_dim)
    return MockEmbedder(settings.embedding_dim)


def active_embedder_signature() -> str:
    """Return a cheap provenance signature for the active embedder: ``"<model>@<dim>"``."""
    if settings.active_embedding_provider == "google" and settings.google_api_key:
        model = settings.embedding_model
    else:
        model = _MOCK_MODEL
    return f"{model}@{settings.embedding_dim}"

"""The corpus retrieval tool, shaped like every other Cerebro specialist tool."""

from __future__ import annotations

from cerebro.config import settings
from cerebro.corpus.store import CorpusStore, SearchHit, get_corpus_store
from cerebro.embeddings import Embedder, get_embedder
from cerebro.logging import get_logger
from cerebro.tools.search import SearchResult

logger = get_logger("cerebro.corpus.retrieval")


def _overlap(query: str, content: str) -> int:
    q = {t for t in query.lower().split() if t}
    c = {t for t in content.lower().split() if t}
    return len(q & c)


class RetrievalTool:
    """Hybrid corpus retrieval behind the shared ``SearchTool`` protocol."""

    name = "corpus"

    def __init__(
        self,
        store: CorpusStore,
        embedder: Embedder,
        document_ids: list[str] | None = None,
    ) -> None:
        self._store = store
        self._embedder = embedder
        self._document_ids = document_ids

    async def search(self, query: str, max_results: int) -> list[SearchResult]:
        """Retrieve grounded chunks for ``query``; return ``[]`` on any failure."""
        k = max_results or settings.retrieval_top_k
        try:
            embedding = await self._embedder.embed_query(query)
            hits = await self._store.hybrid_search(
                query,
                embedding,
                k=k,
                document_ids=self._document_ids,
            )
        except Exception as exc:
            logger.warning("corpus.search_failed", error=str(exc))
            return []

        if not hits:
            return []

        if settings.rerank_enabled:
            hits = self._rerank(query, hits)

        return [
            SearchResult(
                title=hit.filename,
                url=f"doc://{hit.document_id}#chunk={hit.ordinal}",
                snippet=hit.content,
                score=hit.score,
                locator=hit.locator,
            )
            for hit in hits[:k]
        ]

    def _rerank(self, query: str, hits: list[SearchHit]) -> list[SearchHit]:
        """Reorder ``hits`` when reranking is enabled."""
        if settings.active_embedding_provider == "mock":
            return sorted(
                hits,
                key=lambda h: (-_overlap(query, h.content), -h.score, h.document_id, h.ordinal),
            )
        logger.info("corpus.rerank_skipped", reason="no cross-encoder wired; using fused order")
        return hits


def get_corpus_tool(document_ids: list[str] | None = None) -> RetrievalTool:
    """Build a :class:`RetrievalTool` wired to the active store + embedder."""
    return RetrievalTool(get_corpus_store(), get_embedder(), document_ids=document_ids)

"""Academic search (arXiv) behind the same :class:`SearchTool` shape.

Uses the ``arxiv`` package when available/online; otherwise a deterministic mock so
the academic specialist still contributes evidence offline.
"""

from __future__ import annotations

import asyncio
import hashlib

from cerebro.config import settings
from cerebro.logging import get_logger
from cerebro.tools.search import SearchResult

logger = get_logger("cerebro.tools.academic")


class ArxivTool:
    """Query arXiv for recent papers matching a topic."""

    name = "arxiv"

    async def search(self, query: str, max_results: int) -> list[SearchResult]:
        # ``arxiv`` is synchronous; run it off the event loop.
        return await asyncio.to_thread(self._search_sync, query, max_results)

    def _search_sync(self, query: str, max_results: int) -> list[SearchResult]:
        import arxiv

        client = arxiv.Client()
        search = arxiv.Search(
            query=query,
            max_results=max_results,
            sort_by=arxiv.SortCriterion.Relevance,
        )
        out: list[SearchResult] = []
        for result in client.results(search):
            out.append(
                SearchResult(
                    title=result.title.strip(),
                    url=result.entry_id,
                    snippet=result.summary.strip().replace("\n", " ")[:600],
                    score=0.8,
                )
            )
        return out


class MockAcademicTool:
    """Deterministic offline arXiv stand-in."""

    name = "mock-arxiv"

    async def search(self, query: str, max_results: int) -> list[SearchResult]:
        seed = int(hashlib.sha256(f"arxiv::{query}".encode()).hexdigest(), 16)
        topic = query.strip().rstrip("?").strip()
        out: list[SearchResult] = []
        for i in range(min(max_results, 3)):
            arxiv_id = f"{2400 + ((seed >> (i * 3)) % 99):04d}.{((seed >> i) % 90000) + 10000:05d}"
            out.append(
                SearchResult(
                    title=f"On {topic}: a formal treatment ({i + 1})",
                    url=f"https://arxiv.org/abs/{arxiv_id}",
                    snippet=(
                        f"We study {topic} and prove bounds under standard assumptions. Empirical "
                        f"results corroborate the theory; we discuss threats to validity."
                    ),
                    score=round(0.82 - i * 0.1, 2),
                )
            )
        return out


def get_academic_tool() -> ArxivTool | MockAcademicTool:
    """Return the academic tool: real arXiv if online, else the mock.

    In degraded (no-key) mode we prefer the mock to keep the demo fully offline and
    deterministic; set a provider key to use the live arXiv API.
    """
    if settings.degraded_mode:
        logger.info("academic_tool.selected", tool="mock-arxiv", reason="degraded mode")
        return MockAcademicTool()
    logger.info("academic_tool.selected", tool="arxiv")
    return ArxivTool()

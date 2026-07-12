"""Web search behind a small :class:`SearchTool` interface.

The default implementation calls Tavily. When no ``TAVILY_API_KEY`` is configured
the factory returns :class:`MockSearchTool`, which fabricates *deterministic*,
offline results derived from the query — so the research loop runs end-to-end with
zero network access or keys.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Protocol, runtime_checkable

from cerebro.config import settings
from cerebro.logging import get_logger

logger = get_logger("cerebro.tools.search")


@dataclass(slots=True, frozen=True)
class SearchResult:
    """A single search hit, normalised across providers."""

    title: str
    url: str
    snippet: str
    score: float  # relevance 0.0 - 1.0


@runtime_checkable
class SearchTool(Protocol):
    """A source of web evidence for a query."""

    name: str

    async def search(self, query: str, max_results: int) -> list[SearchResult]:
        """Return up to ``max_results`` results for ``query``."""
        ...


class TavilySearchTool:
    """Web search via Tavily (``langchain-tavily``)."""

    name = "tavily"

    def __init__(self, api_key: str) -> None:
        from langchain_tavily import TavilySearch

        self._client = TavilySearch(max_results=settings.search_max_results, tavily_api_key=api_key)

    async def search(self, query: str, max_results: int) -> list[SearchResult]:
        raw = await self._client.ainvoke({"query": query})
        results = raw.get("results", []) if isinstance(raw, dict) else []
        out: list[SearchResult] = []
        for item in results[:max_results]:
            out.append(
                SearchResult(
                    title=str(item.get("title", "Untitled")),
                    url=str(item.get("url", "")),
                    snippet=str(item.get("content", "")),
                    score=float(item.get("score", 0.5)),
                )
            )
        return out


class MockSearchTool:
    """Deterministic, offline web-search stand-in.

    Results are seeded from a hash of the query so runs are reproducible (important
    for a live demo and for tests), while still looking plausible.
    """

    name = "mock-web"

    _DOMAINS = ("arxiv-summaries.example", "review.example", "handbook.example", "notes.example")

    async def search(self, query: str, max_results: int) -> list[SearchResult]:
        seed = int(hashlib.sha256(query.encode()).hexdigest(), 16)
        topic = query.strip().rstrip("?").strip()
        angles = (
            f"An overview of {topic}",
            f"Recent advances in {topic}",
            f"Practical trade-offs when working on {topic}",
            f"Common misconceptions about {topic}",
            f"Open problems in {topic}",
        )
        out: list[SearchResult] = []
        for i in range(min(max_results, len(angles))):
            domain = self._DOMAINS[(seed + i) % len(self._DOMAINS)]
            slug = topic.lower().replace(" ", "-")[:40] or "topic"
            out.append(
                SearchResult(
                    title=angles[i],
                    url=f"https://{domain}/{slug}/{(seed >> (i * 4)) % 9000 + 1000}",
                    snippet=(
                        f"{angles[i]}. This source discusses {topic} and reports that the "
                        f"approach improves outcomes under the stated assumptions, while noting "
                        f"limitations in edge cases."
                    ),
                    score=round(0.9 - i * 0.12, 2),
                )
            )
        return out


def get_search_tool() -> SearchTool:
    """Return the configured web-search tool (Tavily if keyed, else the mock)."""
    if settings.has_tavily and settings.tavily_api_key:
        logger.info("search_tool.selected", tool="tavily")
        return TavilySearchTool(settings.tavily_api_key)
    logger.info("search_tool.selected", tool="mock-web", reason="no TAVILY_API_KEY")
    return MockSearchTool()

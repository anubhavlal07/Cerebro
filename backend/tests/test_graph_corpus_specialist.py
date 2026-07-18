"""The corpus specialist inside the LangGraph research_team, end-to-end and offline."""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from langchain_core.messages import HumanMessage
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Command

from cerebro.corpus import DocumentRecord, get_corpus_store
from cerebro.graph import reasoning
from cerebro.graph.state import Finding, merge_findings
from cerebro.tools.academic import get_academic_tool
from cerebro.tools.search import get_search_tool

_CORPUS_PAGES = [
    "Hybrid retrieval fuses a dense vector arm with a sparse keyword arm.",
    "Reciprocal rank fusion combines the two ranked lists into one ordering.",
    "Chunk locators let a finding cite the exact page it was grounded on.",
]


async def _seed_ready_corpus(seed_document: Callable[..., Awaitable[DocumentRecord]]) -> DocumentRecord:
    """Seed one ready document into the process-wide store the graph will read."""
    return await seed_document(
        get_corpus_store(),
        doc_id="corpus-doc",
        filename="hybrid-retrieval.txt",
        pages=_CORPUS_PAGES,
    )


async def _run_to_draft_gate(graph: CompiledStateGraph, config: dict, question: str) -> dict:
    """Advance the graph past plan approval to the draft gate; return the state values."""
    await graph.ainvoke({"research_question": question, "messages": [HumanMessage("q")]}, config)
    await graph.ainvoke(Command(resume={"action": "approve"}), config)
    state = await graph.aget_state(config)
    return state.values


def _corpus_findings(findings: list[Finding]) -> list[Finding]:
    return [f for f in findings if f.get("source_type") == "corpus"]


async def test_corpus_subquestion_yields_corpus_findings_with_locator(
    graph: CompiledStateGraph, seed_document: Callable[..., Awaitable[DocumentRecord]]
) -> None:
    doc = await _seed_ready_corpus(seed_document)
    config = {"configurable": {"thread_id": "t-corpus"}}

    values = await _run_to_draft_gate(graph, config, "hybrid retrieval")

    assert any(sq["specialist"] == "corpus" for sq in values["plan"])

    corpus = _corpus_findings(values["findings"])
    assert corpus, "the corpus specialist should have contributed findings"
    for f in corpus:
        assert f["source"].startswith(f"doc://{doc.id}#chunk="), "corpus sources are doc-namespaced"
        assert f.get("locator") in {"p.1", "p.2", "p.3"}, "corpus findings carry a page locator"


async def test_corpus_findings_coexist_and_do_not_collide_with_web_or_academic(
    graph: CompiledStateGraph, seed_document: Callable[..., Awaitable[DocumentRecord]]
) -> None:
    await _seed_ready_corpus(seed_document)
    config = {"configurable": {"thread_id": "t-mixed"}}

    values = await _run_to_draft_gate(graph, config, "vector databases")
    findings = values["findings"]

    by_type: dict[str, set[str]] = {}
    for f in findings:
        by_type.setdefault(f.get("source_type", "web"), set()).add(f["source"])

    assert "corpus" in by_type, "corpus findings present"
    assert by_type.keys() & {"web", "academic"}, "web/academic findings present too"

    for source in by_type.get("corpus", set()):
        assert source.startswith("doc://")
    non_corpus = set().union(*(v for k, v in by_type.items() if k != "corpus"))
    assert not any(s.startswith("doc://") for s in non_corpus), "web/academic never use the doc:// namespace"
    assert by_type["corpus"].isdisjoint(non_corpus)


async def test_failing_corpus_tool_is_isolated(
    graph: CompiledStateGraph,
    seed_document: Callable[..., Awaitable[DocumentRecord]],
    monkeypatch,
) -> None:
    await _seed_ready_corpus(seed_document)

    class _BoomCorpus:
        name = "corpus"

        async def search(self, query: str, max_results: int) -> list:
            raise RuntimeError("simulated corpus store outage")

    def _flaky_tool(specialist: str, document_ids=None):
        if specialist == "corpus":
            return _BoomCorpus()
        if specialist == "academic":
            return get_academic_tool()
        return get_search_tool()

    monkeypatch.setattr(reasoning, "_get_tool", _flaky_tool)

    config = {"configurable": {"thread_id": "t-boom"}}
    values = await _run_to_draft_gate(graph, config, "graph neural networks")

    assert values["findings"], "other specialists still contribute when corpus fails"
    assert _corpus_findings(values["findings"]) == [], "the failing corpus tool yields no findings, no crash"


def _finding(source: str, claim: str, confidence: float, source_type: str, sub: str = "sq") -> Finding:
    return Finding(
        id=f"{source}:{claim}",
        sub_question_id=sub,
        source=source,
        title="t",
        claim=claim,
        evidence="e",
        confidence=confidence,
        source_type=source_type,  # type: ignore[typeddict-item]
    )


def test_merge_findings_dedups_mixed_corpus_and_web() -> None:
    existing = [
        _finding("doc://d#chunk=0", "hybrid retrieval works", 0.4, "corpus"),
        _finding("https://web.example/x", "web claim", 0.5, "web"),
    ]
    new = [
        _finding("doc://d#chunk=0", "hybrid retrieval works", 0.9, "corpus"),
        _finding("https://web.example/y", "hybrid retrieval works", 0.7, "web"),
    ]

    merged = merge_findings(existing, new)
    keys = {(f["source"], f["claim"]) for f in merged}
    assert len(keys) == len(merged), "no duplicate (source, claim) survives"
    assert keys == {
        ("doc://d#chunk=0", "hybrid retrieval works"),
        ("https://web.example/x", "web claim"),
        ("https://web.example/y", "hybrid retrieval works"),
    }
    corpus = next(f for f in merged if f["source"] == "doc://d#chunk=0")
    assert corpus["confidence"] == 0.9, "the higher-confidence duplicate wins"


def test_merge_findings_preserves_existing_order() -> None:
    existing = [_finding("a", "c1", 0.5, "web"), _finding("b", "c2", 0.5, "corpus")]
    new = [_finding("c", "c3", 0.5, "academic")]
    merged = merge_findings(existing, new)
    assert [f["source"] for f in merged] == ["a", "b", "c"]

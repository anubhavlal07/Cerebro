"""Tests for the evaluation harness: pure metric math + an offline runner smoke test."""

from __future__ import annotations

from cerebro.evals.dataset import EvalCase, load_cases
from cerebro.evals.metrics import (
    DEFAULT_THRESHOLDS,
    apply_gate,
    citation_markers,
    citation_validity,
    claim_units,
    grounding_coverage,
    keyword_coverage,
    plan_quality,
    retrieval_metrics,
    revision_convergence,
    unsupported_claim_rate,
)
from cerebro.evals.runner import _chunk_id_from_url, _evaluate_case
from cerebro.graph.state import Critique, SubQuestion, UnsupportedClaim


def test_retrieval_metrics_perfect() -> None:
    gold = frozenset({"d#0", "d#1"})
    m = retrieval_metrics(["d#0", "d#1", "d#2"], gold, k=3)
    assert m.recall_at_k == 1.0
    assert m.precision_at_k == 2 / 3
    assert m.mrr == 1.0


def test_retrieval_metrics_partial_and_ranked() -> None:
    gold = frozenset({"d#5"})
    m = retrieval_metrics(["d#0", "d#5", "d#2"], gold, k=3)
    assert m.recall_at_k == 1.0
    assert m.mrr == 0.5
    m_miss = retrieval_metrics(["d#0", "d#1"], gold, k=2)
    assert m_miss.recall_at_k == 0.0
    assert m_miss.mrr == 0.0


def test_chunk_id_from_url() -> None:
    assert _chunk_id_from_url("doc://atlas-spec#chunk=4") == "atlas-spec#4"


def test_citation_validity_flags_dangling_markers() -> None:
    report = "Claim one [1]. Claim two [2]. Dangling [9]."
    score, valid, total = citation_validity(report, num_findings=2)
    assert (valid, total) == (2, 3)
    assert score == 2 / 3


def test_citation_validity_vacuous_when_no_markers() -> None:
    score, valid, total = citation_validity("No citations here at all.", num_findings=5)
    assert (score, valid, total) == (1.0, 0, 0)


def test_grounding_coverage_counts_bullets_and_sentences() -> None:
    report = (
        "# Title\n\n"
        "This opening sentence has no citation whatsoever here.\n\n"
        "## Key findings\n\n"
        "- A grounded bullet claim about the topic [1].\n"
        "- Another grounded bullet claim about it [2].\n\n"
        "## Citations\n\n"
        "[1] Title one - https://example.com/a\n"
        "[2] Title two - https://example.com/b\n"
    )
    units = claim_units(report)
    assert len(units) == 3
    score, grounded, total = grounding_coverage(report, num_findings=2)
    assert (grounded, total) == (2, 3)
    assert abs(score - 2 / 3) < 1e-9


def test_unsupported_claim_rate() -> None:
    crit = Critique(
        verdict="revise",
        unsupported_claims=[UnsupportedClaim(claim="x", reason="y")],
        notes="",
    )
    assert unsupported_claim_rate(crit, num_claim_units=10) == 0.1
    passed = Critique(verdict="pass", unsupported_claims=[], notes="")
    assert unsupported_claim_rate(passed, num_claim_units=10) == 0.0
    assert unsupported_claim_rate(None, num_claim_units=10) == 0.0


def _sub(qid: str, question: str, specialist: str) -> SubQuestion:
    return SubQuestion(id=qid, question=question, rationale="r", specialist=specialist)  # type: ignore[typeddict-item]


def _case(**overrides: object) -> EvalCase:
    base: dict[str, object] = {
        "id": "t",
        "category": "web",
        "question": "q",
        "expected_subq_min": 2,
        "expected_subq_max": 4,
        "required_specialists": frozenset({"web"}),
        "forbidden_specialists": frozenset({"corpus"}),
        "expected_keywords": (),
        "seed_corpus": (),
        "gold_chunk_ids": frozenset(),
        "retrieval_query": None,
    }
    base.update(overrides)
    return EvalCase(**base)  # type: ignore[arg-type]


def test_plan_quality_perfect() -> None:
    plan = [_sub("a", "What is X?", "web"), _sub("b", "What do papers say?", "academic")]
    score, checks = plan_quality(plan, _case())
    assert score == 1.0
    assert all(checks.values())


def test_plan_quality_penalises_forbidden_and_dups_and_range() -> None:
    plan = [_sub("a", "dup", "web"), _sub("b", "dup", "corpus")]
    case = _case(expected_subq_min=3, expected_subq_max=5)
    score, checks = plan_quality(plan, case)
    assert checks["count_in_range"] is False
    assert checks["no_duplicate_questions"] is False
    assert checks["forbidden_absent"] is False
    assert score < 1.0


def test_revision_convergence() -> None:
    assert revision_convergence(reached_end=True, revision_count=2) == 1.0
    assert revision_convergence(reached_end=False, revision_count=2) == 0.0
    assert revision_convergence(reached_end=True, revision_count=99) == 0.0


def test_keyword_coverage_case_folded_substring() -> None:
    report = "The report mentions HNSW and chunking clearly."
    score, hits, misses = keyword_coverage(report, ("hnsw", "chunking", "ivf"))
    assert set(hits) == {"hnsw", "chunking"}
    assert misses == ["ivf"]
    assert abs(score - 2 / 3) < 1e-9


def test_dataset_loads_and_validates() -> None:
    cases = load_cases()
    assert 8 <= len(cases) <= 15
    categories = {c.category for c in cases}
    assert {"web", "corpus", "mixed"} <= categories
    for case in cases:
        available = {f"{d.doc_id}#{i}" for d in case.seed_corpus for i in range(len(d.pages))}
        assert case.gold_chunk_ids <= available


async def test_evaluate_case_offline_corpus() -> None:
    case = next(c for c in load_cases() if c.id == "corpus-atlas")
    result = await _evaluate_case(case)
    assert result.ok, result.error
    assert result.citation_validity == 1.0
    assert result.revision_convergence == 1.0
    assert result.retrieval is not None
    assert result.retrieval.recall_at_k == 1.0
    assert result.retrieval.mrr == 1.0
    assert result.semantic is None


async def test_evaluate_case_offline_web_has_no_corpus() -> None:
    case = next(c for c in load_cases() if c.category == "web")
    result = await _evaluate_case(case)
    assert result.ok, result.error
    assert result.retrieval is None
    assert "corpus" not in result.plan_specialists


def test_gate_passes_on_clean_aggregates() -> None:
    aggregates: dict[str, float | None] = {
        "citation_validity": 1.0,
        "grounding_coverage": 0.86,
        "unsupported_claim_rate": 0.0,
        "plan_quality": 1.0,
        "keyword_coverage": 1.0,
        "revision_convergence": 1.0,
        "retrieval_recall_at_k": 1.0,
        "retrieval_precision_at_k": 0.56,
        "retrieval_mrr": 1.0,
        "faithfulness": None,
        "answer_relevance": None,
        "citation_precision": None,
    }
    outcome = apply_gate(aggregates, DEFAULT_THRESHOLDS)
    assert outcome.passed
    assert "faithfulness" not in outcome.checked


def test_gate_fails_on_regression() -> None:
    aggregates: dict[str, float | None] = {"grounding_coverage": 0.3}
    outcome = apply_gate(aggregates, DEFAULT_THRESHOLDS)
    assert not outcome.passed
    assert any("grounding_coverage" in f for f in outcome.failures)


def test_grouped_and_ranged_citations_are_counted() -> None:
    assert citation_markers("A [1, 3] and B [4–6] then [2].") == [1, 3, 4, 5, 6, 2]
    assert citation_validity("Claim [1, 9].", 3) == (0.5, 1, 2)


def test_full_suite_adds_harder_cases() -> None:
    cases = load_cases("full")
    assert 30 <= len(cases) <= 50
    assert len({c.id for c in cases}) == len(cases)
    assert any(not c.answerable for c in cases)
    for case in cases:
        available = {f"{d.doc_id}#{i}" for d in case.seed_corpus for i in range(len(d.pages))}
        assert case.gold_chunk_ids <= available

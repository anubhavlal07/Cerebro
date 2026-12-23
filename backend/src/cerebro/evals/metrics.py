"""Metric definitions for the eval harness."""

from __future__ import annotations

import re
import statistics
from dataclasses import dataclass, field

from cerebro.config import settings
from cerebro.evals.dataset import EvalCase
from cerebro.graph.state import Critique, SubQuestion

_VALID_SPECIALISTS = {"web", "academic", "corpus"}

_CITE_RE = re.compile(r"\[(\d+(?:\s*[,–-]\s*\d+)*)\]")
_HEADING_RE = re.compile(r"^\s*#")
_BULLET_RE = re.compile(r"^\s*[-*]\s+")
_CITE_LINE_RE = re.compile(r"^\s*\[\d+\]\s")
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")

_MIN_UNIT_WORDS = 5


def citation_markers(report: str) -> list[int]:
    """Every inline ``[n]`` citation marker in ``report`` (in order, with repeats)."""
    markers: list[int] = []
    for group in _CITE_RE.findall(report):
        for part in group.split(","):
            bounds = [int(n) for n in re.split(r"[–-]", part)]
            markers.extend(range(bounds[0], bounds[-1] + 1) or bounds)
    return markers


def _is_valid_marker(n: int, num_findings: int) -> bool:
    return 1 <= n <= num_findings


def citation_validity(report: str, num_findings: int) -> tuple[float, int, int]:
    """Fraction of citation markers that resolve to a real finding."""
    markers = citation_markers(report)
    if not markers:
        return 1.0, 0, 0
    valid = sum(1 for n in markers if _is_valid_marker(n, num_findings))
    return valid / len(markers), valid, len(markers)


def claim_units(report: str) -> list[str]:
    """Split ``report`` into substantive claim-bearing units."""
    units: list[str] = []
    for line in report.splitlines():
        stripped = line.strip()
        if not stripped or _HEADING_RE.match(line) or _CITE_LINE_RE.match(line):
            continue
        if _BULLET_RE.match(line):
            if len(stripped.split()) >= _MIN_UNIT_WORDS:
                units.append(stripped)
            continue
        for sentence in _SENTENCE_SPLIT_RE.split(stripped):
            sentence = sentence.strip()
            if len(sentence.split()) >= _MIN_UNIT_WORDS:
                units.append(sentence)
    return units


def grounding_coverage(report: str, num_findings: int) -> tuple[float, int, int]:
    """Fraction of claim units carrying at least one valid citation."""
    units = claim_units(report)
    if not units:
        return 1.0, 0, 0
    grounded = sum(1 for u in units if any(_is_valid_marker(n, num_findings) for n in citation_markers(u)))
    return grounded / len(units), grounded, len(units)


def unsupported_claim_rate(critique: Critique | None, num_claim_units: int) -> float:
    """Unsupported claims flagged by the (final) critic, normalised by claim count."""
    if critique is None:
        return 0.0
    flagged = len(critique.get("unsupported_claims", []))
    return flagged / max(1, num_claim_units)


def plan_quality(plan: list[SubQuestion], case: EvalCase) -> tuple[float, dict[str, bool]]:
    """Score the plan on count-in-range, valid specialists, no dups, and expected mix."""
    specialists = [sq["specialist"] for sq in plan]
    specialist_set = set(specialists)
    questions = [sq["question"].strip().lower() for sq in plan]
    checks = {
        "count_in_range": case.expected_subq_min <= len(plan) <= case.expected_subq_max,
        "specialists_valid": all(s in _VALID_SPECIALISTS for s in specialists),
        "no_duplicate_questions": len(set(questions)) == len(questions),
        "required_present": case.required_specialists <= specialist_set,
        "forbidden_absent": case.forbidden_specialists.isdisjoint(specialist_set),
    }
    score = statistics.fmean(1.0 if ok else 0.0 for ok in checks.values())
    return score, checks


def keyword_coverage(report: str, keywords: tuple[str, ...]) -> tuple[float, list[str], list[str]]:
    """Fraction of expected keywords present (case-folded substring) in the report."""
    if not keywords:
        return 1.0, [], []
    haystack = report.casefold()
    hits = [k for k in keywords if k.casefold() in haystack]
    misses = [k for k in keywords if k.casefold() not in haystack]
    return len(hits) / len(keywords), hits, misses


def revision_convergence(reached_end: bool, revision_count: int) -> float:
    """1.0 iff the run terminated and stayed within the revision bound, else 0.0."""
    within_bound = revision_count <= settings.max_revisions + 1
    return 1.0 if (reached_end and within_bound) else 0.0


@dataclass(frozen=True, slots=True)
class RetrievalMetrics:
    """Standard IR metrics for a single corpus case's retrieval against gold chunks."""

    recall_at_k: float
    precision_at_k: float
    mrr: float
    k: int
    num_gold: int
    num_retrieved: int


def retrieval_metrics(ranked_chunk_ids: list[str], gold: frozenset[str], k: int) -> RetrievalMetrics:
    """Compute recall@k, precision@k and MRR for one ranked retrieval."""
    top_k = ranked_chunk_ids[:k]
    hits = [cid for cid in top_k if cid in gold]
    recall = len(set(hits)) / len(gold) if gold else 1.0
    precision = len(hits) / len(top_k) if top_k else 0.0
    mrr = 0.0
    for rank, cid in enumerate(top_k, start=1):
        if cid in gold:
            mrr = 1.0 / rank
            break
    return RetrievalMetrics(
        recall_at_k=recall,
        precision_at_k=precision,
        mrr=mrr,
        k=k,
        num_gold=len(gold),
        num_retrieved=len(top_k),
    )


@dataclass(slots=True)
class SemanticMetrics:
    """LLM-as-judge scores (present only on ``--online`` runs with a real key)."""

    faithfulness: float
    answer_relevance: float
    citation_precision: float
    num_claims_judged: int
    correctness: float | None = None
    abstention: float | None = None


@dataclass(slots=True)
class CaseResult:
    """All metrics + diagnostics for a single eval case."""

    case_id: str
    category: str
    ok: bool
    error: str | None = None

    citation_validity: float = 1.0
    grounding_coverage: float = 1.0
    unsupported_claim_rate: float = 0.0
    plan_quality: float = 1.0
    keyword_coverage: float = 1.0
    revision_convergence: float = 1.0

    retrieval: RetrievalMetrics | None = None

    semantic: SemanticMetrics | None = None

    num_findings: int = 0
    plan_size: int = 0
    plan_specialists: list[str] = field(default_factory=list)
    plan_checks: dict[str, bool] = field(default_factory=dict)
    num_citation_markers: int = 0
    num_valid_citations: int = 0
    num_claim_units: int = 0
    revision_count: int = 0
    reached_end: bool = False
    keyword_hits: list[str] = field(default_factory=list)
    keyword_misses: list[str] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class Threshold:
    """A CI floor/ceiling for one aggregate metric."""

    direction: str
    bound: float
    gated: bool

    def passes(self, value: float) -> bool:
        return value >= self.bound if self.direction == "min" else value <= self.bound


DEFAULT_THRESHOLDS: dict[str, Threshold] = {
    "citation_validity": Threshold("min", 0.99, gated=True),
    "grounding_coverage": Threshold("min", 0.70, gated=True),
    "unsupported_claim_rate": Threshold("max", 0.15, gated=True),
    "plan_quality": Threshold("min", 0.95, gated=True),
    "keyword_coverage": Threshold("min", 0.85, gated=True),
    "revision_convergence": Threshold("min", 1.0, gated=True),
    "retrieval_recall_at_k": Threshold("min", 0.90, gated=True),
    "retrieval_precision_at_k": Threshold("min", 0.40, gated=True),
    "retrieval_mrr": Threshold("min", 0.85, gated=True),
    "faithfulness": Threshold("min", 0.80, gated=True),
    "answer_relevance": Threshold("min", 0.70, gated=True),
    "citation_precision": Threshold("min", 0.80, gated=True),
}

METRIC_ORDER: list[tuple[str, str]] = [
    ("citation_validity", "Citation validity"),
    ("grounding_coverage", "Grounding coverage"),
    ("unsupported_claim_rate", "Unsupported-claim rate"),
    ("plan_quality", "Plan quality"),
    ("keyword_coverage", "Keyword coverage"),
    ("revision_convergence", "Revision convergence"),
    ("retrieval_recall_at_k", "Retrieval recall@k"),
    ("retrieval_precision_at_k", "Retrieval precision@k"),
    ("retrieval_mrr", "Retrieval MRR"),
    ("faithfulness", "Faithfulness (LLM judge)"),
    ("answer_relevance", "Answer relevance (LLM judge)"),
    ("citation_precision", "Citation precision (LLM judge)"),
    ("correctness", "Answer correctness (LLM judge)"),
    ("abstention", "Correct abstention (LLM judge)"),
]


def _mean(values: list[float]) -> float | None:
    return statistics.fmean(values) if values else None


def aggregate(results: list[CaseResult]) -> dict[str, float | None]:
    """Mean each metric across the cases where it applies (``None`` if never applies)."""
    ok = [r for r in results if r.ok]
    retrieval = [r for r in ok if r.retrieval is not None]
    semantic = [r for r in ok if r.semantic is not None]
    return {
        "citation_validity": _mean([r.citation_validity for r in ok]),
        "grounding_coverage": _mean([r.grounding_coverage for r in ok]),
        "unsupported_claim_rate": _mean([r.unsupported_claim_rate for r in ok]),
        "plan_quality": _mean([r.plan_quality for r in ok]),
        "keyword_coverage": _mean([r.keyword_coverage for r in ok if r.keyword_hits or r.keyword_misses]),
        "revision_convergence": _mean([r.revision_convergence for r in ok]),
        "retrieval_recall_at_k": _mean([r.retrieval.recall_at_k for r in retrieval if r.retrieval]),
        "retrieval_precision_at_k": _mean([r.retrieval.precision_at_k for r in retrieval if r.retrieval]),
        "retrieval_mrr": _mean([r.retrieval.mrr for r in retrieval if r.retrieval]),
        "faithfulness": _mean([r.semantic.faithfulness for r in semantic if r.semantic]),
        "answer_relevance": _mean(
            [r.semantic.answer_relevance for r in semantic if r.semantic and r.category != "unanswerable"]
        ),
        "citation_precision": _mean([r.semantic.citation_precision for r in semantic if r.semantic]),
        "correctness": _mean(
            [r.semantic.correctness for r in semantic if r.semantic and r.semantic.correctness is not None]
        ),
        "abstention": _mean(
            [r.semantic.abstention for r in semantic if r.semantic and r.semantic.abstention is not None]
        ),
    }


@dataclass(frozen=True, slots=True)
class GateOutcome:
    """The result of applying thresholds to the aggregates."""

    passed: bool
    failures: list[str]
    checked: list[str]


def apply_gate(aggregates: dict[str, float | None], thresholds: dict[str, Threshold]) -> GateOutcome:
    """Fail on any gated metric that is present and breaches its floor/ceiling."""
    failures: list[str] = []
    checked: list[str] = []
    for name, threshold in thresholds.items():
        if not threshold.gated:
            continue
        value = aggregates.get(name)
        if value is None:
            continue
        checked.append(name)
        if not threshold.passes(value):
            op = ">=" if threshold.direction == "min" else "<="
            failures.append(f"{name}={value:.3f} violates {op} {threshold.bound:.3f}")
    return GateOutcome(passed=not failures, failures=failures, checked=checked)

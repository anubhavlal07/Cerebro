"""The curated evaluation set."""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

_DATA = Path(__file__).parent / "data" / "cases.json"
_HARD = Path(__file__).parent / "data" / "cases_hard.json"

SUITES = ("core", "full")

Category = str


@dataclass(frozen=True, slots=True)
class SeedDoc:
    """One document to ingest into the in-memory corpus before a case runs."""

    doc_id: str
    filename: str
    pages: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class EvalCase:
    """A single evaluation case with its gold/reference signals."""

    id: str
    category: Category
    question: str
    expected_subq_min: int
    expected_subq_max: int
    required_specialists: frozenset[str]
    forbidden_specialists: frozenset[str]
    expected_keywords: tuple[str, ...]
    seed_corpus: tuple[SeedDoc, ...]
    gold_chunk_ids: frozenset[str]
    retrieval_query: str | None
    reference_answer: str = ""
    answerable: bool = True

    @property
    def document_ids(self) -> list[str]:
        """The run-scoped document ids (drives corpus availability + retrieval scope)."""
        return [d.doc_id for d in self.seed_corpus]

    @property
    def is_corpus(self) -> bool:
        """Whether this case seeds a corpus (and therefore has retrieval gold signals)."""
        return bool(self.seed_corpus)

    @property
    def effective_retrieval_query(self) -> str:
        return self.retrieval_query or self.question


def _parse_case(raw: dict[str, Any], corpora: dict[str, Any] | None = None) -> EvalCase:
    seed_docs = tuple(
        SeedDoc(
            doc_id=str(doc["doc_id"]),
            filename=str(doc["filename"]),
            pages=tuple(str(p) for p in doc["pages"]),
        )
        for doc in (corpora or {}).get(str(raw.get("corpus")), raw.get("seed_corpus", []) or [])
    )
    retrieval_query = raw.get("retrieval_query")
    return EvalCase(
        id=str(raw["id"]),
        category=str(raw["category"]),
        question=str(raw["question"]),
        expected_subq_min=int(raw["expected_subq_min"]),
        expected_subq_max=int(raw["expected_subq_max"]),
        required_specialists=frozenset(str(s) for s in raw.get("required_specialists", []) or []),
        forbidden_specialists=frozenset(str(s) for s in raw.get("forbidden_specialists", []) or []),
        expected_keywords=tuple(str(k) for k in raw.get("expected_keywords", []) or []),
        seed_corpus=seed_docs,
        gold_chunk_ids=frozenset(str(g) for g in raw.get("gold_chunk_ids", []) or []),
        retrieval_query=str(retrieval_query) if retrieval_query is not None else None,
        reference_answer=str(raw.get("reference_answer", "")),
        answerable=bool(raw.get("answerable", True)),
    )


@lru_cache(maxsize=len(SUITES))
def load_cases(suite: str = "core") -> tuple[EvalCase, ...]:
    """Load ``core`` (the CI gate) or ``full`` (core plus the harder cases)."""
    cases: list[EvalCase] = []
    for path in (_DATA, _HARD) if suite == "full" else (_DATA,):
        payload = json.loads(path.read_text(encoding="utf-8"))
        cases += [_parse_case(c, payload.get("corpora")) for c in payload["cases"]]
    _validate(cases)
    return tuple(cases)


def _validate(cases: list[EvalCase]) -> None:
    """Fail fast on a malformed set (duplicate ids, gold ids outside the seed corpus)."""
    ids = [c.id for c in cases]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate case id in eval dataset")
    for case in cases:
        available = {f"{d.doc_id}#{i}" for d in case.seed_corpus for i in range(len(d.pages))}
        stray = case.gold_chunk_ids - available
        if stray:
            raise ValueError(f"case {case.id!r} references gold chunk ids not in its seed corpus: {sorted(stray)}")

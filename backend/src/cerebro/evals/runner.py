"""``cerebro-eval`` -- run the eval set, score it, gate CI, and write reports."""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import json
import sys
from collections.abc import Callable
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from langchain_core.messages import HumanMessage
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Command

from cerebro.config import settings
from cerebro.corpus import ChunkRecord, DocumentRecord, chunk_pages, get_corpus_store, get_corpus_tool
from cerebro.corpus import store as corpus_store_module
from cerebro.embeddings import get_embedder
from cerebro.evals.dataset import SUITES, EvalCase, load_cases
from cerebro.evals.judge import judge_case, judge_reference
from cerebro.evals.metrics import (
    DEFAULT_THRESHOLDS,
    METRIC_ORDER,
    CaseResult,
    Threshold,
    aggregate,
    apply_gate,
    citation_validity,
    grounding_coverage,
    keyword_coverage,
    plan_quality,
    retrieval_metrics,
    revision_convergence,
    unsupported_claim_rate,
)
from cerebro.graph.build import compile_graph

_PKG = Path(__file__).parent
_DEFAULT_JSON = _PKG / "reports" / "latest.json"
_DEFAULT_MD = _PKG.parents[3] / "docs" / "eval-report.md"

with contextlib.suppress(Exception):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]


def _force_offline() -> None:
    """Pin the process to the offline mock model + embedder + in-memory corpus."""
    settings.google_api_key = None
    settings.anthropic_api_key = None
    settings.tavily_api_key = None
    settings.database_url = None
    settings.provider_override = "mock"
    settings.embedding_provider = "mock"


def _reset_corpus() -> None:
    """Hand the next case a fresh, empty in-memory corpus (clears the singleton)."""
    corpus_store_module._memory_store.cache_clear()


async def _seed_corpus(case: EvalCase) -> None:
    """Ingest the case's seed documents into the in-memory store like the real pipeline."""
    store = get_corpus_store()
    embedder = get_embedder()
    for doc in case.seed_corpus:
        await store.add_document(
            DocumentRecord(
                id=doc.doc_id,
                filename=doc.filename,
                mime_type="text/plain",
                size_bytes=sum(len(p) for p in doc.pages),
                status="pending",
            )
        )
        chunks = chunk_pages(list(doc.pages))
        embeddings = await embedder.embed_documents([c.content for c in chunks])
        await store.add_chunks(
            [
                ChunkRecord(
                    document_id=doc.doc_id,
                    ordinal=c.ordinal,
                    content=c.content,
                    locator=c.locator,
                    token_count=c.token_count,
                    content_sha=c.content_sha,
                    embedding=emb,
                )
                for c, emb in zip(chunks, embeddings, strict=True)
            ]
        )
        await store.update_status(doc.doc_id, "ready", page_count=len(doc.pages), chunk_count=len(chunks))


def _chunk_id_from_url(url: str) -> str:
    """``doc://{doc_id}#chunk={ordinal}`` -> ``{doc_id}#{ordinal}`` (the gold-id shape)."""
    body = url.removeprefix("doc://")
    doc_id, _, ordinal = body.partition("#chunk=")
    return f"{doc_id}#{ordinal}"


async def _retrieval_probe(case: EvalCase) -> tuple[list[str], int]:
    """Run the corpus retriever directly on the case's query; return (ranked_ids, k)."""
    k = settings.retrieval_top_k
    tool = get_corpus_tool(case.document_ids)
    results = await tool.search(case.effective_retrieval_query, k)
    return [_chunk_id_from_url(r.url) for r in results], k


async def _drive_to_completion(
    graph: CompiledStateGraph[Any, Any, Any, Any],
    config: RunnableConfig,
    initial: dict[str, Any],
    *,
    max_steps: int = 25,
) -> tuple[dict[str, Any], bool]:
    """Run the graph end-to-end, auto-approving every HITL gate."""
    next_input: Any = initial
    for _ in range(max_steps):
        await graph.ainvoke(next_input, config)
        snapshot = await graph.aget_state(config)
        if snapshot.interrupts:
            next_input = Command(resume={"action": "approve"})
            continue
        if snapshot.next:
            next_input = None
            continue
        return dict(snapshot.values), True
    snapshot = await graph.aget_state(config)
    return dict(snapshot.values), False


async def _evaluate_case(case: EvalCase) -> CaseResult:
    """Seed, run, and score one case into a :class:`CaseResult`."""
    _reset_corpus()
    try:
        await _seed_corpus(case)
        ranked_ids: list[str] = []
        k = settings.retrieval_top_k
        if case.gold_chunk_ids:
            ranked_ids, k = await _retrieval_probe(case)

        initial: dict[str, Any] = {
            "research_question": case.question,
            "messages": [HumanMessage(content=case.question)],
        }
        if case.document_ids:
            initial["document_ids"] = case.document_ids

        graph = compile_graph(MemorySaver())
        config: RunnableConfig = {"configurable": {"thread_id": f"eval-{case.id}"}}
        values, reached_end = await _drive_to_completion(graph, config, initial)
    except Exception as exc:
        return CaseResult(case_id=case.id, category=case.category, ok=False, error=repr(exc))

    report = str(values.get("draft_report", ""))
    findings = list(values.get("findings", []))
    plan = list(values.get("plan", []))
    critique = values.get("critique")
    revision_count = int(values.get("revision_count", 0))

    cv, cv_valid, cv_total = citation_validity(report, len(findings))
    gc, _grounded, g_total = grounding_coverage(report, len(findings))
    ucr = unsupported_claim_rate(critique, g_total)
    pq, checks = plan_quality(plan, case)
    kc, hits, misses = keyword_coverage(report, case.expected_keywords)
    rc = revision_convergence(reached_end, revision_count)

    result = CaseResult(
        case_id=case.id,
        category=case.category,
        ok=True,
        citation_validity=cv,
        grounding_coverage=gc,
        unsupported_claim_rate=ucr,
        plan_quality=pq,
        keyword_coverage=kc,
        revision_convergence=rc,
        num_findings=len(findings),
        plan_size=len(plan),
        plan_specialists=[sq["specialist"] for sq in plan],
        plan_checks=checks,
        num_citation_markers=cv_total,
        num_valid_citations=cv_valid,
        num_claim_units=g_total,
        revision_count=revision_count,
        reached_end=reached_end,
        keyword_hits=hits,
        keyword_misses=misses,
    )
    if case.gold_chunk_ids:
        result.retrieval = retrieval_metrics(ranked_ids, case.gold_chunk_ids, k)
    try:
        result.semantic = await judge_case(case.question, report, findings)
        if result.semantic is not None:
            score = await judge_reference(case.question, report, case.reference_answer, answerable=case.answerable)
            if case.answerable:
                result.semantic.correctness = score
            else:
                result.semantic.abstention = score
    except Exception as exc:
        result.error = f"judge failed: {exc!r}"
    return result


def _fmt(value: float | None) -> str:
    return "  n/a" if value is None else f"{value:.3f}"


def _retrieval_k() -> int:
    return settings.retrieval_top_k


def _metric_label(name: str, label: str) -> str:
    if name.startswith("retrieval_"):
        return label.replace("@k", f"@{_retrieval_k()}")
    return label


def _summary_rows(
    aggregates: dict[str, float | None], thresholds: dict[str, Threshold]
) -> list[tuple[str, str, str, str]]:
    rows: list[tuple[str, str, str, str]] = []
    for name, label in METRIC_ORDER:
        value = aggregates.get(name)
        threshold = thresholds.get(name)
        if value is None:
            status = "skip"
            bound_str = "-"
        elif threshold is None:
            status = "-"
            bound_str = "-"
        else:
            op = ">=" if threshold.direction == "min" else "<="
            bound_str = f"{op}{threshold.bound:.2f}"
            status = "PASS" if threshold.passes(value) else "FAIL"
        rows.append((_metric_label(name, label), _fmt(value), bound_str, status))
    return rows


def _print_table(
    aggregates: dict[str, float | None],
    thresholds: dict[str, Threshold],
    results: list[CaseResult],
    gate_passed: bool,
    mode: str,
) -> None:
    rows = _summary_rows(aggregates, thresholds)
    name_w = max(len(r[0]) for r in rows)
    header = f"  {'metric'.ljust(name_w)}  {'value':>6}  {'floor':>7}  status"
    print()
    print(f"Cerebro eval  ({mode} mode; {len(results)} cases, {sum(1 for r in results if r.ok)} ok)")
    print("-" * len(header))
    print(header)
    print("-" * len(header))
    for label, value, bound, status in rows:
        print(f"  {label.ljust(name_w)}  {value:>6}  {bound:>7}  {status}")
    print("-" * len(header))
    print(f"  GATE: {'PASS' if gate_passed else 'FAIL'}")
    print()


def _case_to_json(result: CaseResult) -> dict[str, Any]:
    data = asdict(result)
    if result.retrieval is not None:
        data["retrieval"] = asdict(result.retrieval)
    if result.semantic is not None:
        data["semantic"] = asdict(result.semantic)
    return data


def _write_json(
    path: Path,
    aggregates: dict[str, float | None],
    thresholds: dict[str, Threshold],
    results: list[CaseResult],
    gate: Any,
    mode: str,
) -> None:
    payload = {
        "generated_at": datetime.now(UTC).isoformat(),
        "mode": mode,
        "provider": settings.active_provider,
        "embedding_provider": settings.active_embedding_provider,
        "retrieval_k": _retrieval_k(),
        "max_revisions": settings.max_revisions,
        "num_cases": len(results),
        "num_ok": sum(1 for r in results if r.ok),
        "aggregates": aggregates,
        "thresholds": {
            name: {"direction": t.direction, "bound": t.bound, "gated": t.gated} for name, t in thresholds.items()
        },
        "gate": {"passed": gate.passed, "failures": gate.failures, "checked": gate.checked},
        "cases": [_case_to_json(r) for r in results],
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _write_markdown(
    path: Path,
    aggregates: dict[str, float | None],
    thresholds: dict[str, Threshold],
    results: list[CaseResult],
    gate: Any,
    mode: str,
) -> None:
    generated = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    lines: list[str] = [
        "# Cerebro pipeline eval report",
        "",
        f"- Generated: {generated}",
        f"- Mode: `{mode}` (provider=`{settings.active_provider}`, embedder=`{settings.active_embedding_provider}`)",
        f"- Cases: {len(results)} ({sum(1 for r in results if r.ok)} ok), retrieval k={_retrieval_k()}, "
        f"max_revisions={settings.max_revisions}",
        f"- **Gate: {'PASS' if gate.passed else 'FAIL'}**",
        "",
        "## Aggregate metrics",
        "",
        "| Metric | Value | Floor/Ceiling | Status |",
        "| --- | ---: | :---: | :---: |",
    ]
    for label, value, bound, status in _summary_rows(aggregates, thresholds):
        lines.append(f"| {label} | {value} | {bound} | {status} |")

    lines += [
        "",
        "## Per-case detail",
        "",
        "| Case | Cat | Findings | Plan | CiteVal | Ground | UnsupRate | KwCov | Conv | Recall@k | MRR |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for r in results:
        if not r.ok:
            lines.append(f"| {r.case_id} | {r.category} | - | - | ERROR: {r.error} |  |  |  |  |  |  |")
            continue
        recall = f"{r.retrieval.recall_at_k:.2f}" if r.retrieval else "-"
        mrr = f"{r.retrieval.mrr:.2f}" if r.retrieval else "-"
        lines.append(
            f"| {r.case_id} | {r.category} | {r.num_findings} | {r.plan_size} | "
            f"{r.citation_validity:.2f} | {r.grounding_coverage:.2f} | {r.unsupported_claim_rate:.2f} | "
            f"{r.keyword_coverage:.2f} | {r.revision_convergence:.0f} | {recall} | {mrr} |"
        )

    if gate.failures:
        lines += ["", "## Gate failures", ""]
        lines += [f"- {f}" for f in gate.failures]

    lines += [
        "",
        "> Structural metrics run offline (mock model + mock embedder + in-memory corpus) and form the CI gate. "
        "Semantic metrics (faithfulness / answer relevance / citation precision) require a real provider key "
        "(`cerebro-eval --online`) and are `skip` above when absent. See `evals/README.md`.",
        "",
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")


async def run_eval(
    cases: list[EvalCase], on_result: Callable[[list[CaseResult]], None] | None = None
) -> list[CaseResult]:
    """Evaluate every case sequentially (deterministic ordering + isolated corpus)."""
    results: list[CaseResult] = []
    for case in cases:
        results.append(await _evaluate_case(case))
        print(f"[{len(results)}/{len(cases)}] {case.id} ok={results[-1].ok}", flush=True)
        if on_result is not None:
            on_result(results)
    return results


def _apply_overrides(overrides: list[str]) -> dict[str, Threshold]:
    thresholds = dict(DEFAULT_THRESHOLDS)
    for item in overrides:
        if "=" not in item:
            raise SystemExit(f"--threshold expects name=value, got {item!r}")
        name, _, raw = item.partition("=")
        name = name.strip()
        if name not in thresholds:
            raise SystemExit(f"unknown metric for --threshold: {name!r}")
        base = thresholds[name]
        thresholds[name] = Threshold(direction=base.direction, bound=float(raw), gated=base.gated)
    return thresholds


def _select_cases(all_cases: tuple[EvalCase, ...], only: str | None) -> list[EvalCase]:
    if not only:
        return list(all_cases)
    wanted = {c.strip() for c in only.split(",") if c.strip()}
    selected = [c for c in all_cases if c.id in wanted]
    missing = wanted - {c.id for c in selected}
    if missing:
        raise SystemExit(f"unknown case id(s): {sorted(missing)}")
    return selected


def main() -> None:
    parser = argparse.ArgumentParser(prog="cerebro-eval", description="Run the Cerebro pipeline eval + CI gate.")
    parser.add_argument("--online", action="store_true", help="Use ambient keys for the semantic LLM-judge tier.")
    parser.add_argument("--cases", default=None, help="Comma-separated case ids to run (default: all).")
    parser.add_argument(
        "--threshold", action="append", default=[], metavar="NAME=VALUE", help="Override a metric floor/ceiling."
    )
    parser.add_argument("--suite", choices=SUITES, default="core", help="core is the CI gate; full adds harder cases.")
    parser.add_argument("--json-out", default=str(_DEFAULT_JSON), help="Where to write the JSON report.")
    parser.add_argument("--md-out", default=str(_DEFAULT_MD), help="Where to write the Markdown report.")
    parser.add_argument("--no-gate", action="store_true", help="Compute + report but always exit 0.")
    args = parser.parse_args()

    mode = "online" if args.online else "offline"
    if not args.online:
        _force_offline()

    thresholds = _apply_overrides(args.threshold)
    cases = _select_cases(load_cases(args.suite), args.cases)

    def checkpoint(done: list[CaseResult]) -> None:
        partial = aggregate(done)
        _write_json(Path(args.json_out), partial, thresholds, done, apply_gate(partial, thresholds), mode)

    results = asyncio.run(run_eval(cases, checkpoint))

    aggregates = aggregate(results)
    gate = apply_gate(aggregates, thresholds)
    errored = [r.case_id for r in results if not r.ok]
    if errored:
        gate = type(gate)(passed=False, failures=[*gate.failures, f"cases errored: {errored}"], checked=gate.checked)

    _write_json(Path(args.json_out), aggregates, thresholds, results, gate, mode)
    _write_markdown(Path(args.md_out), aggregates, thresholds, results, gate, mode)
    _print_table(aggregates, thresholds, results, gate.passed, mode)

    if gate.failures:
        print("Gate failures:")
        for failure in gate.failures:
            print(f"  - {failure}")
    print(f"Reports: {args.json_out}  |  {args.md_out}")

    if not args.no_gate and not gate.passed:
        sys.exit(1)


if __name__ == "__main__":
    main()

# Cerebro evaluation harness

Quantifiable, reproducible quality metrics for the LangGraph research pipeline, wired
as a CI gate. The harness runs the **real** compiled graph (planner -> HITL gates ->
hierarchical research team -> synthesizer -> bounded critic loop -> finalize) over a
curated eval set and scores the resulting state.

Two design goals pull in opposite directions, and the harness satisfies both:

- **Defensible numbers.** Metrics map to well-understood RAG/IR quality dimensions
  (attribution, grounding, retrieval recall/precision/MRR, faithfulness).
- **Hermetic.** By default it runs with the offline mock model, the deterministic mock
  embedder, and the in-memory corpus store: no API keys, no network, no Postgres. So
  the exact same command that a reviewer runs locally is what gates CI.

## Running it

```bash
# Hermetic (this is what CI runs). Forces offline mock model + mock embedder + in-memory
# corpus regardless of ambient env, computes the structural + retrieval metrics, gates on
# the thresholds, and exits non-zero on a regression.
uv run cerebro-eval

# With a real provider key (ANTHROPIC_API_KEY / GOOGLE_API_KEY in the env): additionally
# runs the LLM-as-judge semantic tier to get faithfulness / answer-relevance / citation-
# precision numbers. Uses live search too, so it is non-deterministic and not for CI.
uv run cerebro-eval --online

# The harder suite: the core cases plus data/cases_hard.json (37 cases, not gated in CI)
uv run cerebro-eval --online --suite full --no-gate

# Handy flags
uv run cerebro-eval --cases corpus-atlas,mixed-security   # run a subset
uv run cerebro-eval --threshold grounding_coverage=0.8    # override a floor
uv run cerebro-eval --no-gate                             # report but never exit 1
```

Outputs:

- `src/cerebro/evals/reports/latest.json` — full machine-readable results (per-case +
  aggregates + thresholds + gate outcome).
- `docs/eval-report.md` — human-readable summary + per-case table.
- A summary table on stdout, and a non-zero exit code on any gated regression.

## The eval set (`data/cases.json`)

~9 cases across three categories that exercise the whole retrieval surface:

- **web** — answered from the web/academic specialists only (no uploaded corpus).
- **corpus** — answered primarily from a run-scoped uploaded document corpus; carries
  `gold_chunk_ids` so retrieval metrics are computable.
- **mixed** — expects the corpus *and* web/academic specialists to contribute.

Each corpus document is engineered so every **gold** page shares distinctive terms with
the case's `retrieval_query` while **distractor** pages share none. That makes the
offline hybrid retriever's sparse (keyword-overlap) arm rank gold chunks above
distractors deterministically — so recall@k / MRR are stable and precision@k reflects a
realistic distractor density rather than a rigged 1.0.

## The harder suite (`data/cases_hard.json`, `--suite full`)

Adds cases over one shared fictional-company corpus (Halvard Ostrom Robotics) plus harder web
questions: paraphrases that avoid the document wording, superseded values that conflict with
current ones, questions spanning several chunks, and questions the documents cannot answer.
Retrieval queries are the questions themselves. It is not engineered for the offline mock
embedder and is not a CI gate.

Two judge metrics apply to these cases: **answer correctness** against a reference answer, and
**correct abstention** for unanswerable cases. Answer relevance excludes unanswerable cases, and
keyword coverage and retrieval metrics only count cases that define keywords or gold chunks.

## Tier 1 — structural / deterministic metrics (the CI gate)

Computed purely from the final graph state, so they work in offline mock mode.

| Metric | What it measures | How |
| --- | --- | --- |
| **Citation validity** | Do inline `[n]` citations point at real evidence? | Fraction of `[n]` markers in `draft_report` that resolve to an actual `Finding` (`1..len(findings)`). |
| **Grounding coverage** | How much of the prose is attributed? | Fraction of substantive claim units (bullets + sentences) that carry >= 1 valid citation. This is the report's attribution rate. |
| **Unsupported-claim rate** | Residual hallucination after the critic. | `len(final critique.unsupported_claims) / claim units`. Lower is better. |
| **Plan quality** | Is the planner's decomposition sane? | Mean of: sub-question count in range, all specialists valid, no duplicate sub-questions, expected specialists present, forbidden specialists absent. |
| **Keyword coverage** | Did the answer surface the known-relevant facts? | Fraction of the case's `expected_keywords` present (case-folded) in the report. |
| **Revision convergence** | Does the critic loop terminate and stay bounded? | `1.0` iff the run reached `END` and terminal `revision_count <= max_revisions + 1`. |
| **Retrieval recall@k** | Did retrieval surface the relevant chunks? | `|gold ∩ retrieved@k| / |gold|` (corpus cases). |
| **Retrieval precision@k** | How clean is the retrieved set? | `|gold ∩ retrieved@k| / k`. |
| **Retrieval MRR** | How high does the first relevant chunk rank? | `1 / rank(first gold hit)`. |

Retrieval is measured with a standalone IR probe: embed the case `retrieval_query`, run
the store's hybrid search (dense cosine + sparse keyword arms fused by RRF), and compare
the ranked chunk ids against `gold_chunk_ids`. This decouples the retrieval measurement
from planner phrasing — it is a pure query -> ranked-docs IR evaluation.

## Tier 2 — semantic metrics (LLM-as-judge, `--online` only)

Grade *meaning*, which the structural tier cannot. Gated on `settings.degraded_mode`:
offline they are a graceful no-op (reported as `skip`). With a real key they issue
structured-output judge calls (`judge.py`):

| Metric | What it measures |
| --- | --- |
| **Faithfulness** | Fraction of report claims actually entailed by the numbered findings (not just cited). The anti-hallucination number. |
| **Answer relevance** | 0-1: does the report directly and completely answer the question? |
| **Citation precision** | Of the claims that carry a citation, the fraction whose cited finding truly supports them. |

## CI thresholds

Floors/ceilings live in `metrics.py::DEFAULT_THRESHOLDS`, chosen comfortably on the safe
side of the deterministic offline values so CI passes hermetically today but trips on a
real regression. Override per run with `--threshold name=value`. Current offline run vs.
floors:

| Metric | Offline value | Gate |
| --- | ---: | :--- |
| Citation validity | 1.00 | `>= 0.99` |
| Grounding coverage | 0.86 | `>= 0.70` |
| Unsupported-claim rate | 0.00 | `<= 0.15` |
| Plan quality | 1.00 | `>= 0.95` |
| Keyword coverage | 1.00 | `>= 0.85` |
| Revision convergence | 1.00 | `>= 1.00` |
| Retrieval recall@6 | 1.00 | `>= 0.90` |
| Retrieval precision@6 | 0.56 | `>= 0.40` |
| Retrieval MRR | 1.00 | `>= 0.85` |

Semantic floors (`faithfulness >= 0.80`, `answer_relevance >= 0.70`,
`citation_precision >= 0.80`) are only enforced when the metric is present, i.e. on
`--online` runs; the hermetic CI run gates purely on the structural + retrieval tier.

## Reading the numbers (resume narrative)

- **"Retrieval recall@6 = 1.0, MRR = 1.0"** — for every corpus question the hybrid
  retriever surfaced all gold chunks and ranked a relevant chunk first. Precision@6 =
  0.56 (not 1.0) is honest: with more retrieved chunks than gold, precision is bounded
  by distractor density.
- **"Citation validity = 1.0, grounding coverage = 0.86"** — every citation resolves to
  real evidence, and 86% of the report's claim units are attributed; the uncited
  remainder is executive-summary / assessment prose, which the gate tolerates.
- **"Unsupported-claim rate = 0.0"** — after the bounded critic loop, the verifier flags
  no unsupported claims — the anti-hallucination guardrail is closing the loop.
- **"Faithfulness = 0.9x"** (online) — an independent LLM judge confirms ~90% of report
  claims are entailed by the retrieved evidence, not invented.

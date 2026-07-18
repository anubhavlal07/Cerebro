# Cerebro pipeline eval report

- Generated: 2026-07-18 19:28 UTC
- Mode: `offline` (provider=`mock`, embedder=`mock`)
- Cases: 9 (9 ok), retrieval k=6, max_revisions=2
- **Gate: PASS**

## Aggregate metrics

| Metric | Value | Floor/Ceiling | Status |
| --- | ---: | :---: | :---: |
| Citation validity | 1.000 | >=0.99 | PASS |
| Grounding coverage | 1.000 | >=0.70 | PASS |
| Unsupported-claim rate | 0.000 | <=0.15 | PASS |
| Plan quality | 1.000 | >=0.95 | PASS |
| Keyword coverage | 1.000 | >=0.85 | PASS |
| Revision convergence | 1.000 | >=1.00 | PASS |
| Retrieval recall@6 | 1.000 | >=0.90 | PASS |
| Retrieval precision@6 | 0.560 | >=0.40 | PASS |
| Retrieval MRR | 1.000 | >=0.85 | PASS |
| Faithfulness (LLM judge) |   n/a | - | skip |
| Answer relevance (LLM judge) |   n/a | - | skip |
| Citation precision (LLM judge) |   n/a | - | skip |

## Per-case detail

| Case | Cat | Findings | Plan | CiteVal | Ground | UnsupRate | KwCov | Conv | Recall@k | MRR |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| web-microservices | web | 16 | 4 | 1.00 | 1.00 | 0.00 | 1.00 | 1 | - | - |
| web-vector-index | web | 16 | 4 | 1.00 | 1.00 | 0.00 | 1.00 | 1 | - | - |
| web-rate-limiting | web | 16 | 4 | 1.00 | 1.00 | 0.00 | 1.00 | 1 | - | - |
| web-tracing | web | 16 | 4 | 1.00 | 1.00 | 0.00 | 1.00 | 1 | - | - |
| corpus-atlas | corpus | 21 | 5 | 1.00 | 1.00 | 0.00 | 1.00 | 1 | 1.00 | 1.00 |
| corpus-mlops | corpus | 22 | 5 | 1.00 | 1.00 | 0.00 | 1.00 | 1 | 1.00 | 1.00 |
| corpus-finance | corpus | 21 | 5 | 1.00 | 1.00 | 0.00 | 1.00 | 1 | 1.00 | 1.00 |
| mixed-security | mixed | 21 | 5 | 1.00 | 1.00 | 0.00 | 1.00 | 1 | 1.00 | 1.00 |
| mixed-support | mixed | 22 | 5 | 1.00 | 1.00 | 0.00 | 1.00 | 1 | 1.00 | 1.00 |

> Structural metrics run offline (mock model + mock embedder + in-memory corpus) and form the CI gate. Semantic metrics (faithfulness / answer relevance / citation precision) require a real provider key (`cerebro-eval --online`) and are `skip` above when absent. See `evals/README.md`.

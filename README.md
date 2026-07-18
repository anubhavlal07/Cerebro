# Cerebro

A personal **deep-research agent** built on **LangGraph** — and a teaching reference for
*Multi-Agent Architectures & Human-in-the-Loop with LangGraph*. Give Cerebro a research
question; it plans the work, dispatches a hierarchical team of specialist agents to gather
evidence, drafts a cited report, self-critiques, and **pauses at meaningful decision points
for your approval**. Every run is checkpointed, so you can inspect history, edit past state,
and fork a new branch from any point.

It is designed to make four LangGraph concepts **individually visible**:

1. **Supervisor orchestrating sub-agents** — a top-level `planner` decomposes the question and routes work.
2. **Hierarchical / nested teams** — `research_team` is a compiled **subgraph** whose lead fans sub-questions out to specialists in parallel via the `Send` API.
3. **HITL approval gates** — real `interrupt()` / `Command(resume=...)` pauses with *editable* state at three points (plan, draft, final).
4. **Time-travel / checkpointing** — inspect the checkpoint history, edit a past checkpoint, and **fork** a divergent branch.

> Runs **fully offline with no API keys** — a deterministic mock model + mock search drive the
> entire loop (including real token streaming), so you can demo it anywhere. Add a provider key
> to switch to live models and web search, with zero code changes.

## Architecture

```
Backend (Python 3.12, FastAPI, LangGraph, SSE)          Frontend (Next.js App Router, React Flow)
────────────────────────────────────────────           ──────────────────────────────────────────
graph/            the StateGraph (source of truth)       app/            the research workspace
  planner ─▶ plan_gate ─▶ research_team (subgraph)       components/
             (HITL #1)      lead ─Send▶ web_search          graph/       live React Flow topology
                                       academic             conversation/ question + streamed report
                            reduce                          hitl/        editable approval cards
  ─▶ synthesizer ─▶ draft_gate (HITL #2)                    inspector/   live state (monospace)
  ─▶ critic ⇄ (bounded revise loop)                         timeline/    checkpoints + "fork from here"
  ─▶ finalize (HITL #3) ─▶ END                           lib/            typed client + SSE + generated types
```

The compiled graph topology (also rendered to `backend/docs/graph.png`):

```mermaid
graph TD;
  __start__ --> planner;
  planner --> plan_gate;
  plan_gate -. reject .-> planner;
  plan_gate -. approve .-> research_team;
  research_team --> synthesizer;
  synthesizer -. first draft .-> draft_gate;
  synthesizer -. revision .-> critic;
  draft_gate -. reject .-> research_team;
  draft_gate -. approve .-> critic;
  critic -. revise (≤ bound) .-> synthesizer;
  critic -. pass .-> finalize;
  finalize -. request changes .-> synthesizer;
  finalize -. approve .-> __end__;
```

**The graph is the single source of truth** for orchestration — the FastAPI layer only streams
graph events and relays human decisions; the React layer only renders them.

## Tech stack

| | |
|---|---|
| **Backend** | Python 3.12, FastAPI (async), LangGraph 1.2, LangChain 1.x, SSE via `sse-starlette`, `AsyncSqliteSaver` checkpointer (Postgres-swappable), `structlog`, Pydantic |
| **Frontend** | Next.js 16 (App Router), React 19, TypeScript (strict), TanStack Query, React Flow (`@xyflow/react`), Tailwind CSS v4 (tokenized theme), `next-themes` |
| **Models** | Provider-agnostic `get_model(role)` — Google Gemini or Anthropic Claude by env, else a deterministic offline mock. Stronger tier for planner/critic, faster tier for workers. |
| **Search** | `SearchTool` interface — Tavily (web) + arXiv (academic), each with a no-network mock fallback. |
| **Contract** | One source of truth: Pydantic models → OpenAPI → generated TypeScript (`frontend/lib/api-types.ts`). |

## Quick start

> **First time here?** Follow the detailed, step‑by‑step **[Getting Started guide](GETTING_STARTED.md)** —
> it covers install, running, and exactly how to approve/edit/reject at each human‑in‑the‑loop gate.
> For a non‑technical overview, open the **[intro slide deck](docs/presentation.html)** (docs/presentation.html).

### Option A — Docker (one command)

```bash
docker compose up --build
# frontend → http://localhost:3000   backend → http://localhost:8000
```

Runs in offline mock mode by default. To use live models/search, create a root `.env` with any of
`GOOGLE_API_KEY`, `ANTHROPIC_API_KEY`, `TAVILY_API_KEY` before starting.

### Option B — Local dev

**One command (both services):** from the project root, run **`python dev.py`** — it starts the
backend and frontend together, prefixes each one's logs, and stops both on Ctrl+C. (Needs `uv` and
Node installed; see below.) Prefer separate terminals? Use the two blocks below instead.

**Backend** (needs [uv](https://docs.astral.sh/uv/)):

```bash
cd backend
cp .env.example .env            # optional; the app runs with zero keys
uv sync                          # install deps
uv run cerebro-api               # serve at http://127.0.0.1:8000
```

**Frontend** (needs Node 20+):

```bash
cd frontend
npm install
npm run dev                      # http://localhost:3000
```

The frontend reads the backend URL from `NEXT_PUBLIC_API_BASE_URL` (default `http://127.0.0.1:8000`;
see `.env.local.example`).

### Adding keys

Whichever key is present is used, in priority **Google (Gemini) → Anthropic (Claude) → mock**:

```bash
# backend/.env
GOOGLE_API_KEY=...        # gemini-2.5-pro (planner/critic) + gemini-2.5-flash (workers)
# or
ANTHROPIC_API_KEY=...     # claude-sonnet-4-5 / claude-haiku-4-5
TAVILY_API_KEY=...        # live web search (else mock)
```

## Using it

### The CLI (no web layer)

```bash
cd backend
uv run cerebro "Is intermittent fasting actually good for you?"             # answer gates from stdin
uv run cerebro --auto "Do electric cars really help the environment?"        # auto-approve every gate
```

### The HTTP API (SSE)

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/threads` | create a research session → `{thread_id}` |
| `POST` | `/threads/{id}/runs` | start a run — **streams** node transitions, findings, report tokens, and `interrupt` events |
| `POST` | `/threads/{id}/resume` | resume from an interrupt with a decision (+ edited plan/draft) |
| `GET`  | `/threads/{id}/state` | current graph state |
| `GET`  | `/threads/{id}/history` | checkpoint history (time-travel timeline) |
| `POST` | `/threads/{id}/fork` | edit a past checkpoint and branch a new run |
| `GET`  | `/meta/graph` | the real node/edge topology (for the graph view) |

Interactive docs at `http://127.0.0.1:8000/docs`.

### The live-demo script (what it's optimized for)

Run a question → pause at the **plan gate** and edit it → watch the hierarchical team fan out on the
graph → review/edit the **draft** → see the **critic loop** → approve the **final report** → open the
**checkpoint timeline** and **fork** a different branch from an earlier state.

## Development

```bash
# Backend
cd backend
uv run ruff check src && uv run ruff format --check src   # lint + format
uv run mypy src                                           # strict type check
uv run pytest                                             # tests (interrupt→resume, fork, transitions)
uv run python scripts/render_graph.py                     # regenerate docs/graph.png + .mmd

# Frontend
cd frontend
npm run gen:api      # regenerate lib/api-types.ts from the backend OpenAPI
npx tsc --noEmit     # type check
npm run build        # production build
```

## Project layout

```
backend/
  src/cerebro/
    config.py         typed settings singleton (pydantic-settings)
    models.py         get_model(role) + offline FakeStreamingChatModel
    graph/            state, nodes, gates, research_team subgraph, build, checkpointer
    tools/            SearchTool (Tavily + mock), arXiv (+ mock)
    schemas/          Pydantic API + SSE-event models (the wire contract)
    api/              FastAPI app, SSE stream mapping, routes
    cli.py            end-to-end CLI driver
  scripts/render_graph.py
  tests/              pytest suite
frontend/
  app/                workspace, layout, providers, globals
  components/         graph / conversation / hitl / inspector / timeline / ui
  lib/                typed client, SSE parser, query hooks, generated types
  design-system/      DESIGN.md + tokens.css + preview.html
docker-compose.yml        zero-key local demo
docker-compose.prod.yml   hardened production stack (pgvector + Postgres checkpointer)
```

## Deployment

Full walkthrough: **[docs/DEPLOYMENT.md](docs/DEPLOYMENT.md)**. Nothing deploys automatically -
every step needs your own cloud accounts and is confirmation-gated.

**Recommended topology**

```
Browser --HTTPS/SSE--> Cloudflare Pages (static Next.js export, client SPA)
                              |
                     cross-origin HTTPS (CORS)
                              v
                 FastAPI + LangGraph container (Fly.io)
                              |
                              v
                 pgvector Postgres  (checkpointer + corpus vectors)
```

- **Frontend -> Cloudflare Pages.** The web app is a pure client SPA (no SSR / route handlers /
  middleware), so it ships as a static export (`output: export` -> `./out`). No Cloudflare adapter
  needed. (If server-side Next features are added later, move to **OpenNext on Workers** - the
  current Cloudflare-recommended path; `@cloudflare/next-on-pages` is deprecated.)
- **Backend -> a container host, not a Worker.** FastAPI + LangGraph + long-lived SSE + a Postgres
  connection pool is a container workload. Recommended default: **Fly.io** ([`backend/fly.toml`](backend/fly.toml));
  Render / Railway work too. The same `backend/Dockerfile` runs everywhere.
- **Database:** one pgvector Postgres serves both the LangGraph checkpointer (`POSTGRES_DSN`) and
  the corpus vector store (`DATABASE_URL`).
- **Offline demo survives deployment:** with no provider keys the live site still runs the
  deterministic mock model + mock search end to end.

**Build/deploy artifacts:** hardened multi-stage [`backend/Dockerfile`](backend/Dockerfile) (non-root,
`/health` healthcheck, Postgres extra) and [`frontend/Dockerfile`](frontend/Dockerfile) (Next
standalone, non-root); [`docker-compose.prod.yml`](docker-compose.prod.yml) for a self-hosted box;
[`frontend/wrangler.toml`](frontend/wrangler.toml) for Pages; and a **manual** (`workflow_dispatch`)
[`.github/workflows/deploy.yml`](.github/workflows/deploy.yml). Required credentials and the exact
go-live checklist are in [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

## Notes

- **Persistence:** SQLite by default (`AsyncSqliteSaver`). Set `CHECKPOINTER=postgres` + `POSTGRES_DSN`
  (install the `postgres` extra: `uv sync --extra postgres`) to swap in Postgres without touching graph code.
  `CHECKPOINTER=memory` is used for tests.
- **Observability:** structured logs (human-readable locally, JSON in prod). Optional LangSmith tracing
  via the standard `LANGCHAIN_*` environment variables.
- **Streaming:** SSE is consumed with `fetch` + a `ReadableStream` reader (POST streams; `EventSource`
  is GET-only). Report tokens and findings stream over LangGraph's `custom` channel; node transitions
  and interrupts over `updates`.

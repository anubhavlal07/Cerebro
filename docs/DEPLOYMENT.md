# Deploying Cerebro to a live URL

This guide takes Cerebro from the local demo to a public URL. It is **configuration and
documentation only** - no command here runs automatically. Every deploy step is
confirmation-gated and needs **your** cloud accounts and credentials.

- [1. Recommended topology](#1-recommended-topology)
- [2. Why this split (Pages vs. a container host)](#2-why-this-split)
- [3. Frontend on Cloudflare Pages (Next 16)](#3-frontend-on-cloudflare-pages)
- [4. Backend on a container host (Fly.io default)](#4-backend-on-a-container-host)
- [5. Environment variables](#5-environment-variables)
- [6. CI: the manual deploy workflow](#6-ci-the-manual-deploy-workflow)
- [7. Self-hosted alternative (one box, docker-compose.prod.yml)](#7-self-hosted-alternative)
- [8. What YOU must provide to go live (checklist)](#8-checklist)
- [9. Verifying the live deployment](#9-verifying)

---

## 1. Recommended topology

```
Browser
  |
  |  HTTPS + SSE (fetch / ReadableStream)
  v
Cloudflare Pages  ......  static Next.js export (client SPA)   https://cerebro-web.pages.dev
  |
  |  cross-origin HTTPS to NEXT_PUBLIC_API_BASE_URL (CORS-allowed)
  v
FastAPI + LangGraph (container)  ......  Fly.io app             https://cerebro-backend.fly.dev
  |
  v
pgvector Postgres  ......  checkpointer (POSTGRES_DSN) + corpus vectors (DATABASE_URL)
```

- **Frontend** -> Cloudflare Pages, served as pure static assets from the edge.
- **Backend** -> a single container (FastAPI/uvicorn) on Fly.io.
- **Database** -> one pgvector Postgres, used for *both* the LangGraph checkpointer and the
  corpus vector store.
- **Offline demo still works.** With no provider keys the backend runs the deterministic mock
  model + mock search, so the deployed app is fully explorable without spending API quota.

The whole thing can also run as a single self-hosted box via `docker-compose.prod.yml`
(section 7) - the Pages split is the recommendation, not a requirement.

---

## 2. Why this split

**The backend is a container workload, not a Cloudflare Worker.** It uses long-lived async
SSE streams, LangGraph with a Postgres checkpointer, LangChain provider SDKs, PDF/docx
parsing, and a persistent DB connection pool. That does not fit the Workers execution model
(CPU/time caps, no long-lived sockets, no arbitrary Python). So the API is deployed as a
Docker container on a normal container host.

**The frontend is a pure client SPA**, so it is a first-class fit for static hosting:

- no server components that fetch backend data,
- no route handlers (`app/**/route.ts`) or middleware,
- no `next/image`, no edge runtime,
- the browser talks to the API directly via `NEXT_PUBLIC_API_BASE_URL`.

### Next 16 on Cloudflare - the honest tradeoff

| Approach | Fit for Cerebro | Notes |
| --- | --- | --- |
| **Static export -> Pages** (recommended) | Excellent | `output: 'export'` produces `./out`; Pages serves it as static assets. Zero server runtime, nothing to break on Next upgrades, no adapter. Works because the app has no SSR/route handlers/middleware. |
| **OpenNext (`@opennextjs/cloudflare`) -> Workers** | Overkill here | Cloudflare's *current* recommended adapter for full Next.js (SSR, route handlers) - it targets **Workers**, not Pages, and hit 1.0 GA in Feb 2026. Reach for this only if Cerebro later grows real server-side Next features. |
| **`@cloudflare/next-on-pages`** | Do not use | **Deprecated.** Cloudflare now points users to OpenNext instead. |
| **Node/standalone container** (Vercel, or the `frontend/Dockerfile` here) | Works | The fallback if you want SSR without Cloudflare, or prefer to co-host the UI next to the API. |

**Recommended default: static export to Pages.** If you later add SSR or API routes to the
Next app, switch the frontend to **OpenNext on Workers** (or host the standalone container),
and keep the backend exactly as-is.

Sources: Cloudflare's Next.js guidance now recommends OpenNext on Workers and marks
`next-on-pages` deprecated
(<https://developers.cloudflare.com/workers/framework-guides/web-apps/nextjs/>,
<https://github.com/cloudflare/next-on-pages>).

---

## 3. Frontend on Cloudflare Pages

Config file: [`frontend/wrangler.toml`](../frontend/wrangler.toml). Build target is chosen by
the `NEXT_OUTPUT` env var in [`frontend/next.config.mjs`](../frontend/next.config.mjs)
(`export` -> static `./out`; `standalone` -> Docker; unset -> local dev).

### Option A - connect the Git repo (simplest, auto-deploys on push)

Cloudflare dashboard -> **Workers & Pages -> Create -> Pages -> Connect to Git**:

| Setting | Value |
| --- | --- |
| Root directory | `frontend` |
| Framework preset | `Next.js (Static HTML Export)` (or `None`) |
| Build command | `npm run build` |
| Build output directory | `out` |
| Env vars (Production + Preview) | `NEXT_OUTPUT=export`, `NEXT_PUBLIC_API_BASE_URL=https://<your-backend-host>`, `NEXT_TELEMETRY_DISABLED=1` |

### Option B - deploy from your machine or CI (Wrangler)

```bash
cd frontend
npm ci
NEXT_OUTPUT=export NEXT_PUBLIC_API_BASE_URL=https://<your-backend-host> npm run build
# confirmation-gated - uses your Cloudflare token:
npx wrangler pages deploy ./out --project-name cerebro-web
```

Preview the built assets locally: `npx wrangler pages dev ./out`.

> `NEXT_PUBLIC_API_BASE_URL` is inlined at **build time**. If the backend URL changes, you must
> rebuild/redeploy the frontend.

---

## 4. Backend on a container host

**Recommended default: Fly.io** - config in [`backend/fly.toml`](../backend/fly.toml). Fly does
first-class Docker deploys, keeps a machine warm for long-lived SSE (`auto_stop_machines = "off"`,
`min_machines_running = 1`), and has a `/health` HTTP check wired in.

### First-time setup (manual, needs your Fly account)

```bash
cd backend
fly launch --no-deploy --copy-config --name cerebro-backend    # register the app (no deploy yet)

# Postgres with pgvector. Two supported options:
#  (a) Fly Managed Postgres - pgvector is supported natively:
fly mpg create --name cerebro-db --pgvector
#  (b) or use a managed pgvector provider (Neon / Supabase - both ship pgvector) and
#      skip Fly Postgres entirely; just set DATABASE_URL / POSTGRES_DSN to that DSN.

# Point the app at the DB + provider keys + CORS (all as secrets):
fly secrets set \
  DATABASE_URL="postgres://<user>:<pass>@<host>:5432/<db>" \
  POSTGRES_DSN="postgres://<user>:<pass>@<host>:5432/<db>" \
  CORS_ORIGINS='["https://cerebro-web.pages.dev"]' \
  GOOGLE_API_KEY="..." TAVILY_API_KEY="..."

# Enable the pgvector extension once (psql into the DB):
#   CREATE EXTENSION IF NOT EXISTS vector;

fly deploy      # confirmation-gated - builds backend/Dockerfile and ships it
```

> **pgvector note:** Fly **Managed Postgres** supports pgvector (create with `--pgvector`).
> The legacy **Postgres Flex** image does *not* include pgvector without a custom build - if
> you use Flex, prefer a managed pgvector provider (Neon/Supabase) for `DATABASE_URL` instead.

`DATABASE_URL` (corpus vectors) and `POSTGRES_DSN` (checkpointer) can be the **same** DSN - the
app keeps the two concerns logically separate but they share one Postgres.

### Other honest options

- **Render** - simplest single-provider story: a `render.yaml` Blueprint can provision the Docker
  web service **and** a Render Postgres (pgvector supported), health check `/health`, SSE works.
  Good pick if you want DB + app from one dashboard.
- **Railway** - Docker + managed Postgres, quick to stand up; add the `vector` extension.
- **Cloudflare Containers** - keeps everything on Cloudflare, but is newer and you still need an
  external pgvector Postgres; only choose it if staying single-vendor matters more than maturity.

All four run the same `backend/Dockerfile` unchanged.

---

## 5. Environment variables

The backend reads config through `pydantic-settings` (see `backend/src/cerebro/config.py`). For
a live deploy set:

| Var | Required? | Value / notes |
| --- | --- | --- |
| `CORS_ORIGINS` | **Yes** | JSON array; **must include the exact Pages origin**, e.g. `["https://cerebro-web.pages.dev"]`. Without this the browser blocks the API calls. |
| `CHECKPOINTER` | **Yes** | `postgres` for durable time-travel. |
| `POSTGRES_DSN` | **Yes (if postgres)** | Postgres DSN for the LangGraph checkpointer. |
| `DATABASE_URL` | Recommended | pgvector DSN for the corpus store; can equal `POSTGRES_DSN`. Omit to fall back to the in-memory corpus. |
| `PROVIDER` | No | `auto` (default) uses a live provider when its key is set, else the mock. Force with `google` / `anthropic` / `mock`. |
| `GOOGLE_API_KEY` | No* | Enables live Gemini. |
| `ANTHROPIC_API_KEY` | No* | Enables live Claude. |
| `TAVILY_API_KEY` | No | Live web search (else deterministic mock search). |
| `EMBEDDING_PROVIDER` | No | `auto` (Google if its key is set, else mock) / `google` / `mock`. |
| `LOG_JSON` | No | `true` in production for structured logs. |
| `ENVIRONMENT` | No | `production`. |
| `API_HOST` / `API_PORT` | No | `0.0.0.0` / `8000` in a container. |

\* Provide at least one of `GOOGLE_API_KEY` / `ANTHROPIC_API_KEY` for real research output;
with neither, the deployed app runs the fully-offline mock (still a complete end-to-end demo).

Frontend (build-time only): `NEXT_PUBLIC_API_BASE_URL` = public backend URL,
`NEXT_OUTPUT=export`.

---

## 6. CI: the manual deploy workflow

[`.github/workflows/deploy.yml`](../.github/workflows/deploy.yml) is **`workflow_dispatch` only**
(never on push/PR). It builds the static frontend and publishes to Pages, and deploys the backend
to Fly. It references credentials by name only:

- Secrets: `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`, `FLY_API_TOKEN`.
- Variable: `NEXT_PUBLIC_API_BASE_URL`.

Both jobs run in the `production` GitHub Environment, so you can add **required reviewers** in
repo settings to gate every deploy behind an approval. The Fly job assumes the app + Postgres
already exist (done once via `fly launch` / `fly mpg create`, section 4).

> The regular [`ci.yml`](../.github/workflows/ci.yml) (lint, types, tests, eval gate, frontend
> build) stays the gate for merging; `deploy.yml` is a separate, human-triggered action.

---

## 7. Self-hosted alternative

One box, no Cloudflare, via [`docker-compose.prod.yml`](../docker-compose.prod.yml):

```bash
# create a .env next to the compose file with at least:
#   POSTGRES_PASSWORD=<strong-password>
#   CORS_ORIGINS=["https://your-frontend-origin"]
#   GOOGLE_API_KEY=...            # optional; omit for the offline mock
#   NEXT_PUBLIC_API_BASE_URL=https://your-backend-origin   # only if co-hosting the frontend

docker compose -f docker-compose.prod.yml up -d --build                          # db + backend
docker compose -f docker-compose.prod.yml --profile with-frontend up -d --build  # + frontend
```

This runs the hardened images with pgvector Postgres, the Postgres checkpointer, and JSON logs.
Put a TLS-terminating reverse proxy (Caddy/nginx/Traefik) in front for HTTPS. The local zero-key
demo (`docker-compose.yml`) is untouched and still works with `docker compose up --build`.

---

## 8. Checklist

Exactly what **you** must provide to reach a live URL:

**Accounts**
- [ ] Cloudflare account (for Pages) + an API token with "Cloudflare Pages: Edit".
- [ ] Fly.io account (for the backend) + `FLY_API_TOKEN` (`fly tokens create deploy`).
- [ ] A pgvector Postgres: Fly Managed Postgres (`--pgvector`), or Neon/Supabase.
- [ ] (Optional) GitHub repo with Actions enabled, if using `deploy.yml`.

**Secrets / config to set**
- [ ] Backend (on the host, e.g. `fly secrets set`): `DATABASE_URL`, `POSTGRES_DSN`,
      `CORS_ORIGINS` (include the Pages URL), and at least one of `GOOGLE_API_KEY` /
      `ANTHROPIC_API_KEY` (+ optional `TAVILY_API_KEY`).
- [ ] Frontend (Pages build env): `NEXT_OUTPUT=export`,
      `NEXT_PUBLIC_API_BASE_URL=https://<backend-host>`.
- [ ] GitHub (only if using CI): secrets `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`,
      `FLY_API_TOKEN`; variable `NEXT_PUBLIC_API_BASE_URL`.

**Database**
- [ ] `CREATE EXTENSION IF NOT EXISTS vector;` on the target database.

**DNS (optional - only for custom domains)**
- [ ] Pages custom domain (e.g. `app.example.com`) -> add in Pages, create the CNAME.
- [ ] Backend custom domain (e.g. `api.example.com`) -> `fly certs add api.example.com` + DNS
      records Fly prints. Then update `NEXT_PUBLIC_API_BASE_URL` and `CORS_ORIGINS` to match and
      rebuild the frontend.

**Order of operations**
1. Provision Postgres + enable `vector`.
2. Deploy the backend (Fly) and note its public URL.
3. Set `NEXT_PUBLIC_API_BASE_URL` to that URL; build + deploy the frontend to Pages.
4. Set `CORS_ORIGINS` on the backend to the Pages URL; redeploy/restart the backend.
5. Verify (section 9).

---

## 9. Verifying

```bash
# Backend health (provider=mock means keyless demo mode; a provider name means live):
curl https://<backend-host>/health
#   {"status":"ok","provider":"google","degraded_mode":false,"checkpointer":"postgres"}

# Frontend loads and can reach the API:
open https://cerebro-web.pages.dev      # start a run; confirm it streams past the plan gate
```

If the UI loads but runs never start, it is almost always **CORS**: `CORS_ORIGINS` on the backend
must contain the exact Pages origin (scheme + host, no trailing slash), and the frontend must have
been built with the correct `NEXT_PUBLIC_API_BASE_URL`.

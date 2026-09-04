# Deploying Cerebro to a live URL

This guide takes Cerebro from the local demo to a public URL. It is **configuration and
documentation only** - no command here runs automatically. Every deploy step is
confirmation-gated and needs **your** cloud accounts and credentials.

- [1. Recommended topology](#1-recommended-topology)
- [2. Why this split (Pages vs. a container host)](#2-why-this-split)
- [3. Frontend on Cloudflare Pages (Next 16)](#3-frontend-on-cloudflare-pages)
- [4. Backend on Render (free tier)](#4-backend-on-render)
- [5. Keeping the free backend awake (UptimeRobot)](#5-keeping-the-free-backend-awake)
- [6. Environment variables](#6-environment-variables)
- [7. CI: the auto-deploy workflow](#7-ci-the-auto-deploy-workflow)
- [8. Other hosts](#8-other-hosts)
- [9. Self-hosted alternative (one box, docker-compose.prod.yml)](#9-self-hosted-alternative)
- [10. What YOU must provide to go live (checklist)](#10-checklist)
- [11. Verifying the live deployment](#11-verifying)

---

## 1. Recommended topology

```
Browser
  |
  |  HTTPS + SSE (fetch / ReadableStream)
  v
Cloudflare Pages  ......  static Next.js export (client SPA)   https://cerebro.anubhavlal.dev
  |
  |  cross-origin HTTPS to NEXT_PUBLIC_API_BASE_URL (CORS-allowed)
  v
FastAPI + LangGraph (container)  ...  Render web service   https://api.cerebro.anubhavlal.dev
  ^
  |  UptimeRobot pings /health every 5 min so the free instance never spins down
  |
  v
pgvector Postgres (Supabase, ap-southeast-1)  ...  checkpointer (POSTGRES_DSN) + corpus (DATABASE_URL)
```

- **Frontend** -> Cloudflare Pages, served as pure static assets from the edge (free).
- **Backend** -> a single Docker container (FastAPI/uvicorn) on **Render** ([`render.yaml`](../render.yaml)).
- **Database** -> one pgvector Postgres, used for *both* the LangGraph checkpointer and the
  corpus vector store. Neon or Supabase free tier keeps this permanently free.
- **Keep-warm** -> an UptimeRobot monitor on `/health`, because Render's free instances sleep
  after ~15 minutes with no traffic (section 5).
- **Offline demo still works.** With no provider keys the backend runs the deterministic mock
  model + mock search, so the deployed app is fully explorable without spending API quota.

The whole thing can also run as a single self-hosted box via `docker-compose.prod.yml`
(section 9) - the Pages + Render split is the recommendation, not a requirement.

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
| Env vars (Production + Preview) | `NEXT_OUTPUT=export`, `NEXT_PUBLIC_API_BASE_URL=https://api.cerebro.anubhavlal.dev`, `NEXT_TELEMETRY_DISABLED=1` |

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

## 4. Backend on Render

**Recommended default: Render** - config in [`render.yaml`](../render.yaml), a Blueprint that
describes the Docker web service (build context `backend/`, health check `/health`, free
instance). Render builds `backend/Dockerfile` unchanged and injects `$PORT`, which the image's
uvicorn command already honors.

> **Already provisioned - current live state.**
>
> | Piece | Value |
> | --- | --- |
> | Render service | `cerebro-backend` = `srv-dad86n0ae00c7398fu7g` (*Anubhav Lal's Workspace*) |
> | Origin host | <https://cerebro-backend-vsv2.onrender.com> (Render suffixed `-vsv2`; `cerebro-backend` was taken) |
> | Public API URL | <https://api.cerebro.anubhavlal.dev> - custom domain `cdm-dadghlu1egvs73dbnphg`, **verified**, TLS issued |
> | Config | Docker runtime, `plan: free`, `region: singapore`, health check `/health`, `autoDeploy: no` |
> | Database | Supabase project `cerebro` = `aecmqubwgozrikpvdcws`, `ap-southeast-1`, PG 17.6, pgvector 0.8.2 in `public` |
> | Frontend | Cloudflare Pages project `cerebro-web` -> <https://cerebro.anubhavlal.dev> (subdomain `cerebro-web-e26.pages.dev`), direct-upload from CI, no Git connection |
> | CI secrets | `RENDER_API_KEY` + `RENDER_SERVICE_ID` set; stale `RAILWAY_TOKEN` removed; variable `NEXT_PUBLIC_API_BASE_URL` = `https://api.cerebro.anubhavlal.dev` |
>
> The service was created through the Render **REST API**, not the Render MCP server - that
> server's `create_web_service` tool states it "only supports web services which don't use
> Docker, or a container registry".
>
> **Still on `CHECKPOINTER=sqlite`.** The service boots in keyless mock mode with no database
> attached. Do not flip it to `postgres` until `POSTGRES_DSN` holds a working DSN, or the
> container will fail its health check on boot. The Supabase project exists and has pgvector,
> but its database password is not exposed by any API and can only be (re)set from the
> dashboard - so the DSN is the one value that has to be pasted in by hand.
>
> **The deployed frontend is stale.** The live bundle still has the old Railway URL inlined:
> `NEXT_PUBLIC_API_BASE_URL` is baked in at build time and the variable was changed *after*
> the last Pages deploy. A push to `main` rebuilds it against the current API URL.
>
> The steps below are the from-scratch path if any of this is ever rebuilt.

### First-time setup (manual, needs your Render account)

1. **Create the service.** Render dashboard -> **New -> Blueprint** -> connect this repo ->
   Render reads `render.yaml` and creates `cerebro-backend`.
   *Without the Blueprint:* **New -> Web Service**, connect the repo, Language **Docker**,
   Dockerfile path `./backend/Dockerfile`, Docker build context `./backend`, health check path
   `/health`, instance type **Free**.

2. **Provision a pgvector Postgres.** Free and permanent: **Neon** or **Supabase** (both ship
   pgvector). Render's own Postgres works too, but its free database is time-limited (Render
   expires free instances roughly a month after creation - check their current pricing page), so
   an external DB is the better free-tier choice. Enable the extension once:

   ```sql
   CREATE EXTENSION IF NOT EXISTS vector;
   ```

3. **Set the secrets** in Render -> the service -> **Environment** (the `sync: false` keys in
   `render.yaml` are declared but intentionally empty):

   ```
   CORS_ORIGINS   = ["https://cerebro.anubhavlal.dev","https://cerebro-web-e26.pages.dev"]
   POSTGRES_DSN   = postgres://<user>:<pass>@<host>/<db>?sslmode=require
   DATABASE_URL   = <the same DSN is fine>
   GOOGLE_API_KEY = ...      # optional; omit for the keyless mock demo
   TAVILY_API_KEY = ...      # optional
   ```

   The non-secret defaults (`ENVIRONMENT`, `LOG_JSON`, `CHECKPOINTER=postgres`, `PROVIDER=auto`,
   ...) already come from `render.yaml`.

4. **Wire CI.** Put the service id and an API key (**Account Settings -> API Keys**) into the
   GitHub secrets `RENDER_SERVICE_ID` (= `srv-dad86n0ae00c7398fu7g`) and `RENDER_API_KEY`
   (section 7). First deploy: push to `main`, or click **Manual Deploy**.

5. **Note the public URL** (`https://cerebro-backend-vsv2.onrender.com`) - that is
   `NEXT_PUBLIC_API_BASE_URL` for the frontend build, and the URL UptimeRobot will ping.
   Render derives it from the service name and adds a suffix if that subdomain is taken, so
   read it off the dashboard rather than assuming `<name>.onrender.com`.

`DATABASE_URL` (corpus vectors) and `POSTGRES_DSN` (checkpointer) can be the **same** DSN - the
app keeps the two concerns logically separate but they share one Postgres.

### Connecting Render to Supabase (IPv4 vs IPv6)

Supabase's **direct** host `db.<ref>.supabase.co` resolves to **IPv6 only** on the free tier
(verified: `2406:da18:1f5e:4100:...`, no A record). Render's egress is IPv4, so a direct DSN
will simply fail to connect. Use the **Supavisor pooler**, which is IPv4-reachable:

```
# Session mode (port 5432) - what this app wants
postgresql://postgres.aecmqubwgozrikpvdcws:<PASSWORD>@aws-<n>-ap-southeast-1.pooler.supabase.com:5432/postgres?sslmode=require
```

Two details that matter:

- **Session mode (5432), not transaction mode (6543).** The LangGraph Postgres checkpointer
  runs on psycopg with prepared statements, which transaction-mode pooling breaks.
- **`aws-0-` vs `aws-1-`** differs per project and both hostnames resolve globally, so copy the
  exact string from the Supabase dashboard (**Connect -> Session pooler**) rather than guessing.

The password is shown only at project creation or after a reset (**Project Settings ->
Database -> Reset database password**); no API exposes it.

### Free-tier caveats (read these before you demo)

| Limit | What it means here | Mitigation |
| --- | --- | --- |
| Sleeps after ~15 min idle | The first request after a nap waits ~1 min for a cold start; in the UI that looks like a hang before the first token. | UptimeRobot keep-warm (section 5). |
| 512 MB RAM / 0.1 CPU | LangChain + LangGraph imports are memory-hungry - 512 MB is genuinely tight, and an OOM shows up as the instance restarting at boot or mid-run. | Watch the Render logs on the first live run; if it OOMs, raise `plan:` in `render.yaml` to a paid instance (2 GB is comfortable). |
| 750 instance-hours / month, per account | Keeping one service awake 24/7 is ~730 h, so it fits - but only one such service. This workspace **already runs another free web service** (`Automation-Developer-Hackathon`), so a 24/7-pinged Cerebro leaves it only ~20 h/month. | Either accept that the other service sleeps, pause it, or run the UptimeRobot monitor only during demo windows instead of 24/7. |
| No persistent disk | The container filesystem is wiped on every deploy/restart. Ingested chunks and vectors are safe (they live in Postgres), but the *original* uploaded files are not - re-ingesting an older document then fails with `source_missing` and you upload it again. | Keep `CHECKPOINTER=postgres` and `DATABASE_URL` set (already the default in `render.yaml`); attach a Render disk on a paid plan only if the raw files must survive. |

---

## 5. Keeping the free backend awake

Render's free instances spin down after roughly 15 minutes without inbound traffic. An
**UptimeRobot** monitor hitting `/health` every 5 minutes keeps the container resident, so a
visitor never lands on a cold start.

### Set up the monitor (free UptimeRobot account)

1. **+ New monitor** -> type **HTTP(s)** (or **Keyword**, which also asserts the body).
2. **URL:** `https://api.cerebro.anubhavlal.dev/health`
3. **Monitoring interval:** **5 minutes** - the free plan's minimum, and well inside Render's
   ~15-minute idle window.
4. *Keyword monitor only:* keyword `"status":"ok"`, alert when **not** found - that catches a
   process that is up but broken, not just a dead port.
5. Add an alert contact (email is enough) so you hear about real outages.
6. Optional second monitor on `https://cerebro.anubhavlal.dev` for the frontend. Pages is static
   and always warm, so that one is pure uptime alerting, not keep-warm.

### Notes

- `/health` is cheap and does no DB or model work - it returns provider / checkpointer status
  only, so a 5-minute ping costs nothing meaningful.
- Keep-warm only prevents *sleep*; it does not extend the 750 instance-hours/month allowance.
  An always-on free service consumes ~730 h of it, so run just one.
- The first request right after a deploy still pays the container start, so warm the backend
  before sharing the link.
- A GitHub Actions `schedule:` cron is a possible substitute, but scheduled workflows are
  throttled on busy runners and get disabled after 60 days of repo inactivity - UptimeRobot is
  the dependable option.

---

## 6. Environment variables

The backend reads config through `pydantic-settings` (see `backend/src/cerebro/config.py`). For
a live deploy set:

| Var | Required? | Value / notes |
| --- | --- | --- |
| `CORS_ORIGINS` | **Yes** | JSON array; **must include the exact frontend origin**, i.e. `["https://cerebro.anubhavlal.dev","https://cerebro-web-e26.pages.dev"]`. Note the project's `.pages.dev` subdomain is `cerebro-web-e26` (Cloudflare suffixed it) - plain `cerebro-web.pages.dev` belongs to someone else. Without this the browser blocks the API calls. |
| `CHECKPOINTER` | **Yes** | `postgres` for durable time-travel - and required on Render free, whose filesystem is ephemeral. |
| `POSTGRES_DSN` | **Yes (if postgres)** | Postgres DSN for the LangGraph checkpointer. |
| `DATABASE_URL` | Recommended | pgvector DSN for the corpus store; can equal `POSTGRES_DSN`. Omit to fall back to the in-memory corpus. |
| `PROVIDER` | No | `auto` (default) uses a live provider when its key is set, else the mock. Force with `google` / `anthropic` / `mock`. |
| `GOOGLE_API_KEY` | No* | Enables live Gemini. |
| `ANTHROPIC_API_KEY` | No* | Enables live Claude. |
| `TAVILY_API_KEY` | No | Live web search (else deterministic mock search). |
| `EMBEDDING_PROVIDER` | No | `auto` (Google if its key is set, else mock) / `google` / `mock`. |
| `LOG_JSON` | No | `true` in production for structured logs. |
| `ENVIRONMENT` | No | `production`. |
| `API_HOST` / `API_PORT` | No | `0.0.0.0` / `8000` in a container. On Render, `$PORT` is injected and the image binds it. |

\* Provide at least one of `GOOGLE_API_KEY` / `ANTHROPIC_API_KEY` for real research output;
with neither, the deployed app runs the fully-offline mock (still a complete end-to-end demo).

Frontend (build-time only): `NEXT_PUBLIC_API_BASE_URL` = public backend URL,
`NEXT_OUTPUT=export`.

---

## 7. CI: the auto-deploy workflow

[`.github/workflows/deploy.yml`](../.github/workflows/deploy.yml) runs on **every push to
`main`**. It builds the static frontend and publishes it to Pages, and triggers the Render
deploy for the backend. It references credentials by name only:

- Secrets: `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`, `RENDER_API_KEY`,
  `RENDER_SERVICE_ID` (or `RENDER_DEPLOY_HOOK_URL`).
- Variable: `NEXT_PUBLIC_API_BASE_URL`.

The Render job posts to the Render API pinning the exact commit that was pushed, then polls the
deploy until it reports `live` - so a failed Render build fails the workflow instead of going
green silently. If you would rather not mint an API key, set `RENDER_DEPLOY_HOOK_URL` (the
service's **Deploy Hook**) instead; the job then fires the hook and warns that it cannot report
the build result.

Because CI is the trigger, `render.yaml` sets `autoDeploy: false` so Render does not *also*
build the same commit. Prefer Render's own git integration? Set `autoDeploy: true` and delete
the workflow's `backend` job.

Both jobs run in the `production` GitHub Environment, so you can add **required reviewers** in
repo settings to gate every deploy behind an approval. The Render job assumes the service +
Postgres already exist (done once in section 4).

> The regular [`ci.yml`](../.github/workflows/ci.yml) (lint, types, tests, eval gate, frontend
> build) stays the gate for merging; `deploy.yml` is the delivery step.

---

## 8. Other hosts

The same `backend/Dockerfile` runs unchanged elsewhere:

- **Fly.io** - config kept at [`backend/fly.toml`](../backend/fly.toml). No sleep behaviour to
  work around (`auto_stop_machines = "off"`, `min_machines_running = 1`), so no keep-alive
  pinger is needed; its free allowance is thinner than it once was. Deploy with
  `fly launch --no-deploy --copy-config` then `fly deploy`.
- **Railway** - Docker + managed Postgres, quick to stand up; add the `vector` extension. Its
  free usage is capped per month, which is what moved this project to Render.
- **Cloudflare Containers** - keeps everything on Cloudflare, but is newer and you still need an
  external pgvector Postgres; only choose it if staying single-vendor matters more than maturity.

---

## 9. Self-hosted alternative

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

## 10. Checklist

Exactly what **you** must provide to reach a live URL:

**Accounts**
- [ ] Cloudflare account (for Pages) + an API token with "Cloudflare Pages: Edit".
- [ ] Render account (for the backend) + `RENDER_API_KEY` and the service's `srv-...` id.
- [ ] A pgvector Postgres: Supabase free tier (done - project `cerebro`) or Neon.
- [ ] UptimeRobot account (free) for the `/health` keep-warm monitor.
- [ ] (Optional) GitHub repo with Actions enabled, if using `deploy.yml`.

**Secrets / config to set**
- [ ] Backend (Render -> the service -> Environment): `POSTGRES_DSN`, `DATABASE_URL`,
      `CORS_ORIGINS` (include the Pages URL), and at least one of `GOOGLE_API_KEY` /
      `ANTHROPIC_API_KEY` (+ optional `TAVILY_API_KEY`).
- [ ] Frontend (Pages build env): `NEXT_OUTPUT=export`,
      `NEXT_PUBLIC_API_BASE_URL=https://<backend-host>`.
- [ ] GitHub (only if using CI): secrets `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`,
      `RENDER_API_KEY`, `RENDER_SERVICE_ID`; variable `NEXT_PUBLIC_API_BASE_URL`.

**Database**
- [ ] `CREATE EXTENSION IF NOT EXISTS vector;` on the target database.

**Uptime**
- [ ] UptimeRobot HTTP(s) monitor on `https://<backend-host>/health`, 5-minute interval.

**DNS (optional - only for custom domains)**
- [ ] Pages custom domain (e.g. `app.example.com`) -> add in Pages, create the CNAME.
- [ ] Backend custom domain (e.g. `api.example.com`) -> Render -> the service -> **Settings ->
      Custom Domains**, then add the CNAME Render prints. Update `NEXT_PUBLIC_API_BASE_URL`,
      `CORS_ORIGINS`, and the UptimeRobot monitor URL to match, and rebuild the frontend.

**Order of operations**
1. Provision Postgres + enable `vector`.
2. Deploy the backend (Render) and note its `onrender.com` URL.
3. Point the UptimeRobot monitor at `<backend-url>/health` (5 min).
4. Set `NEXT_PUBLIC_API_BASE_URL` to that URL; build + deploy the frontend to Pages.
5. Set `CORS_ORIGINS` on the backend to the Pages URL; redeploy/restart the backend.
6. Verify (section 11).

---

## 11. Verifying

```bash
# Backend health (provider=mock means keyless demo mode; a provider name means live).
# On a cold instance the first call can take ~1 min - that is the free-tier spin-up:
curl https://api.cerebro.anubhavlal.dev/health
#   {"status":"ok","provider":"google","degraded_mode":false,"checkpointer":"postgres"}

# Frontend loads and can reach the API:
open https://cerebro.anubhavlal.dev     # start a run; confirm it streams past the plan gate
```

Also confirm in UptimeRobot that the monitor is **Up** with a response time in the hundreds of
milliseconds - multi-second responses on every check mean the instance is still napping between
pings (interval too long, or the monitor points at the wrong URL).

If the UI loads but runs never start, it is almost always **CORS**: `CORS_ORIGINS` on the backend
must contain the exact Pages origin (scheme + host, no trailing slash), and the frontend must have
been built with the correct `NEXT_PUBLIC_API_BASE_URL`. If runs start and then die, check the
Render logs for an OOM on the 512 MB free instance.

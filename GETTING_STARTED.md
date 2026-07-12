# Getting Started with Cerebro

A step‑by‑step guide to running **Cerebro** — a human‑in‑the‑loop deep‑research agent — for the
first time, and using it end to end (including **how to approve at each gate**).

It works two ways:

- **Offline mock mode** — runs with **no API keys at all** (deterministic placeholder data). Great for a first run.
- **Live mode** — uses real models (Google Gemini) + web/academic search once you add keys.

> New here? Just follow **Part 1** and **Part 2**. Everything else is optional.

---

## Table of contents

1. [What you need first (prerequisites)](#1-what-you-need-first-prerequisites)
2. [Run the app](#2-run-the-app)
   - [Option A — Docker (one command, easiest)](#option-a--docker-one-command-easiest)
   - [Option B — Local dev (two terminals)](#option-b--local-dev-two-terminals)
3. [Use the app — a full walkthrough](#3-use-the-app--a-full-walkthrough)
   - [How to approve / edit / reject at each gate](#how-to-approve--edit--reject-at-each-gate) ⬅ **the important part**
4. [Switch between mock and live models](#4-switch-between-mock-and-live-models)
5. [Optional: use it from the command line](#5-optional-use-it-from-the-command-line)
6. [Troubleshooting](#6-troubleshooting)

---

## 1. What you need first (prerequisites)

Install these once. Skip Docker if you use Option B; skip uv/Node if you use Option A.

| Tool | Why | Install |
| --- | --- | --- |
| **Python 3.12+** | backend runtime | <https://www.python.org/downloads/> |
| **uv** | Python package/venv manager | macOS/Linux: `curl -LsSf https://astral.sh/uv/install.sh \| sh` · Windows (PowerShell): `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 \| iex"` |
| **Node.js 20+** | frontend runtime | <https://nodejs.org/> (choose the LTS build) |
| **Docker Desktop** *(optional)* | one‑command startup | <https://www.docker.com/products/docker-desktop/> |
| **API keys** *(optional)* | live models & search | See [Part 4](#4-switch-between-mock-and-live-models). Not needed for your first run. |

Check they're installed (any terminal):

```bash
python --version    # 3.12.x  (on Windows this may be `py --version`)
uv --version
node --version      # v20+ (or newer)
docker --version    # only if using Docker
```

---

## 2. Run the app

Pick **one** option.

### Option A — Docker (one command, easiest)

From the project root (the folder containing `docker-compose.yml`):

```bash
docker compose up --build
```

Wait until you see both services start, then open **<http://localhost:3000>** in your browser.

- Runs in **offline mock mode** by default (no keys needed).
- To stop it: press `Ctrl+C`, then `docker compose down`.
- To use live models, create a `.env` file in the project root with your keys before running — see [Part 4](#4-switch-between-mock-and-live-models).

> Skip to [Part 3](#3-use-the-app--a-full-walkthrough) once the page loads.

### Option B — Local dev

**Quickest — one command.** From the project root, run:

```bash
python dev.py
```

This starts **both** the backend and the frontend together, labels their logs, and stops both when
you press `Ctrl+C`. Then open **<http://localhost:3000>**. (It just needs `uv` and Node installed, per
the prerequisites.) If you'd rather run them separately, use the two terminals below.

#### Two terminals (manual)

You'll run the **backend** in one terminal and the **frontend** in another. Keep both open.

**Terminal 1 — backend (port 8000):**

```bash
cd backend
cp .env.example .env        # optional; the app runs fine with zero keys
                            # (Windows PowerShell: copy .env.example .env)
uv sync                     # installs Python dependencies (first run takes a minute)
uv run cerebro-api          # starts the API at http://127.0.0.1:8000
```

Leave this running. You should see a line like `app.ready ... provider=mock ... degraded=True`.
Quick check — open <http://127.0.0.1:8000/health>; it should return `{"status":"ok", ...}`.

**Terminal 2 — frontend (port 3000):**

```bash
cd frontend
npm install                 # installs UI dependencies (first run only)
npm run dev                 # starts the web app at http://localhost:3000
```

Now open **<http://localhost:3000>**.

> The frontend talks to the backend at `http://127.0.0.1:8000` by default. If your backend runs
> elsewhere, create `frontend/.env.local` with `NEXT_PUBLIC_API_BASE_URL=http://<host>:<port>`.

---

## 3. Use the app — a full walkthrough

When the page loads you'll see the **research workspace** with three regions:

- **Left — Graph:** the agent pipeline. Nodes light up **as they run** (grey = idle, amber = running, green = done, indigo pulse = *needs you*).
- **Center — Conversation:** your question, live "working notes", and the streamed report with `[n]` citations.
- **Right — Control:** the **approval card**, a live **state inspector**, and the **checkpoint timeline**.

![Empty workspace](docs/screenshots/01-empty.png)

### Step 1 — Ask a question

In the center panel, either:

- **type** a research question in the box and click **Start research** (or press `Ctrl+Enter` / `Cmd+Enter`), **or**
- click one of the **"Try one"** example questions to start instantly.

The run begins: the graph animates, and working notes appear.

### Step 2 — The run pauses and asks for you (this is the point of the app)

Cerebro stops at **three human‑in‑the‑loop gates**. Each time, the run **pauses**, a **"needs you"** card
appears in the right‑hand **Control** panel, and the matching graph node pulses. The card **auto‑scrolls
into view** so you can act on it.

> **Can't see the buttons?** They live in the right **Control** panel. On a small or non‑maximized
> window the three regions stack vertically and the card sits lower down — it will scroll itself into
> view when the run pauses. **Maximizing the window** gives you the side‑by‑side layout where it's
> always visible.

#### How to approve / edit / reject at each gate

| Gate | When it appears | Your buttons | What they do |
| --- | --- | --- | --- |
| **1. Approve the research plan** | after the planner splits your question into sub‑questions | **Approve** · **Edit & Approve** · **Reject** | Approve accepts the plan. Edit & Approve lets you change the sub‑questions first. Reject sends it back to re‑plan. |
| **2. Review the draft report** | after the team gathers findings and drafts a report | **Approve** · **Edit & Approve** · **Reject** | Approve sends it to verification. Edit & Approve lets you edit the draft text. Reject sends the team back to gather more. |
| **3. Approve the final report** | after the critic verifies the claims | **Approve** · **Request changes** | Approve finishes the run. Request changes sends it back for another draft. |

**To approve:** click **Approve**. The card disappears, the run continues, and the graph resumes animating.

**To edit before approving:**
1. Click **Edit & Approve**.
2. Change the plan (edit/remove sub‑questions) or the draft text right in the card.
3. Click **Approve edits** to continue with *your* changes (or **Approve as‑is** to ignore them, or **Reject**).

Gate 1 (plan) looks like this — the approval card is on the right:

![Plan gate](docs/screenshots/02-plan-gate.png)

Gate 2 (draft) — findings have streamed in and the report is drafted:

![Draft gate](docs/screenshots/03-draft-gate.png)

### Step 3 — Watch the critic loop (automatic)

Between the draft and final gates, the **critic** checks every claim against the findings. If it flags an
unsupported claim, it **loops back and re‑drafts** — you'll see this in the working notes
("*sending the team back for another pass*"). This is bounded, so it won't loop forever. No action needed.

### Step 4 — Approve the final report

At the last gate, click **Approve** to finish (or **Request changes** to send it back). The report is
finalized and the run is **done**.

![Final report](docs/screenshots/05-done.png)

**Save the report:** in the report header (center panel, next to "Cerebro · report") click **PDF** or
**Word** to download the report as a `.pdf` or `.docx` file. The buttons appear once the report has
finished streaming.

### Step 5 (optional) — Time‑travel and fork

In the right **Control** panel, the **Checkpoint timeline** lists every step of the run (newest first).

- Click a checkpoint to **inspect its past state** in the inspector.
- Click **Fork from here** to **branch a new run** from that point — the classic "what if I'd chosen
  differently?" demo.

Other niceties: the **state inspector** shows the live graph state as JSON; the **theme toggle** (top‑right)
switches light/dark; **Expand topology** opens a zoomable view of the full graph.

---

## 4. Switch between mock and live models

Cerebro runs **offline by default**. To use real models and web search, add keys and (optionally) set `PROVIDER`.

1. Open **`backend/.env`** (create it from `backend/.env.example` if it doesn't exist).
2. Add one provider key (and optionally Tavily for real web search):

   ```dotenv
   # Google Gemini (recommended default)
   GOOGLE_API_KEY=your-google-api-key
   # …or Anthropic Claude
   # ANTHROPIC_API_KEY=your-anthropic-api-key

   # Optional: real web search (otherwise a mock search is used)
   TAVILY_API_KEY=your-tavily-api-key
   ```

3. **Restart the backend** so it picks up the change:
   - Local dev: stop `uv run cerebro-api` (`Ctrl+C`) and start it again.
   - Docker: `Ctrl+C`, then `docker compose up --build`.

**Force a specific mode with the `PROVIDER` variable in `backend/.env`:**

| `PROVIDER=` | Effect |
| --- | --- |
| `auto` *(default)* | Use a live provider if its key is set, otherwise the offline mock |
| `mock` | **Force offline mock** even when keys are present (handy for a keyless demo) |
| `google` | Pin Google Gemini (falls back to mock if `GOOGLE_API_KEY` is missing) |
| `anthropic` | Pin Anthropic Claude (falls back to mock if `ANTHROPIC_API_KEY` is missing) |

Verify which mode is active any time: open <http://127.0.0.1:8000/health> —
`"degraded_mode": true` means mock; `"provider": "google"` means live Gemini.

> Live runs use your provider quota. The academic (arXiv) search occasionally shows an
> *"unavailable … continuing without it"* note — that's normal rate‑limiting, and the run continues
> using web results.

---

## 5. Optional: use it from the command line

You don't need the web UI to try Cerebro. From the `backend` folder:

```bash
# Interactive: you answer each gate by typing a / e / r in the terminal
uv run cerebro "Is intermittent fasting actually good for you?"

# Non-interactive: auto-approve every gate
uv run cerebro --auto "Do electric cars really help the environment?"

# Force offline mock for a keyless run
PROVIDER=mock uv run cerebro --auto "..."      # Windows PowerShell: $env:PROVIDER='mock'; uv run cerebro --auto "..."
```

At each pause it prints the plan/draft and asks for a decision: type `a` (approve), `e` (edit), or
`r` (reject), then Enter.

---

## 6. Troubleshooting

| Symptom | Fix |
| --- | --- |
| **I can't find / click the Approve buttons** | They're in the right **Control** panel. On a small window the layout stacks vertically; the approval card auto‑scrolls into view when the run pauses. **Maximize the browser window** for the side‑by‑side layout. |
| **The run stops or errors right after I approve** | Make sure the **backend is running** and reachable at <http://127.0.0.1:8000/health>. Check the backend terminal for errors. A single failing search tool no longer stops the run — it degrades and continues. |
| **"… was unavailable for this sub‑question"** note | The academic (arXiv) API rate‑limited the parallel request. Expected — the run continues with web results. |
| **Nothing happens / page can't reach the backend** | Backend not started, or on a different URL. Start it (`uv run cerebro-api`), or set `frontend/.env.local` → `NEXT_PUBLIC_API_BASE_URL`. |
| **`npm install` fails** | You need **Node.js 20+**. Check `node --version`. |
| **Port 3000 or 8000 already in use** | Stop whatever is using it, or change ports (`API_PORT` in `backend/.env`; run `npm run dev -- -p 3001` for the UI). |
| **I added keys but it's still in mock mode** | You must **restart the backend** after editing `.env`. Confirm at `/health`. |
| **The report looks like generic placeholder text** | You're in **mock mode** (no keys). Add a `GOOGLE_API_KEY` and restart for real results — see [Part 4](#4-switch-between-mock-and-live-models). |

---

Enjoy exploring — start a question, approve the plan, watch the team work, review the draft, and fork a
branch from the timeline. For architecture and developer details, see [`README.md`](README.md).

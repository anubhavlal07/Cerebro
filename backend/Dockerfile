# syntax=docker/dockerfile:1

# Cerebro backend - FastAPI + LangGraph, served by uvicorn.
# Multi-stage: a uv builder resolves runtime deps into a venv; a slim runtime
# stage runs it as a non-root user. This image is shared by:
#   - docker-compose.yml       (zero-key local demo, sqlite checkpointer)
#   - docker-compose.prod.yml  (production, Postgres checkpointer + pgvector corpus)

# ---- Builder: resolve runtime dependencies into /app/.venv ----
FROM python:3.12-slim AS builder

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

RUN pip install --no-cache-dir uv

WORKDIR /app
# Lockfile + metadata first for better layer caching, then the source.
COPY pyproject.toml uv.lock README.md ./
COPY src ./src

# Runtime deps only (--no-dev). Include the `postgres` extra so the production
# Postgres checkpointer (langgraph-checkpoint-postgres + psycopg) and the pgvector
# corpus store have their drivers. --no-editable installs the project as a wheel,
# so the runtime image does not need ./src on disk.
RUN uv sync --frozen --no-dev --no-editable --extra postgres

# ---- Runtime: minimal, non-root ----
FROM python:3.12-slim AS runtime

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/app/.venv/bin:$PATH"

# Non-root system user; pre-create writable dirs for the sqlite checkpointer
# (local demo) and the upload corpus so both work when mounted as a volume.
# Docker seeds a fresh named volume from the image dir, inheriting this ownership.
RUN groupadd --system app \
    && useradd --system --gid app --home-dir /app --shell /usr/sbin/nologin app \
    && mkdir -p /app/cerebro_uploads /data \
    && chown -R app:app /app /data

WORKDIR /app
COPY --from=builder --chown=app:app /app/.venv /app/.venv

USER app
EXPOSE 8000

# Liveness against the FastAPI /health route (compose may override this).
# Honors $PORT (platforms like Railway inject a dynamic port); defaults to 8000.
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import os,urllib.request,sys; p=os.environ.get('PORT','8000'); sys.exit(0 if urllib.request.urlopen(f'http://127.0.0.1:{p}/health').status==200 else 1)"

# Bind 0.0.0.0 so the container is reachable. Listen on $PORT when the platform
# injects one (Railway/Cloud Run assign a dynamic port), else 8000 (compose/Fly).
# `exec` makes uvicorn PID 1 so it receives SIGTERM for graceful SSE shutdown.
CMD ["sh", "-c", "exec uvicorn cerebro.api.main:app --host 0.0.0.0 --port ${PORT:-8000}"]

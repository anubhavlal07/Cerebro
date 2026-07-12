"""Checkpointer factory.

The checkpointer gives the graph persistence, which is what makes ``interrupt``/
resume, checkpoint history, and time-travel/fork work. SQLite is the local default;
Postgres is a drop-in for production; in-memory is handy for tests. All three are
yielded from one async context manager so callers don't care which is active.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from langgraph.checkpoint.base import BaseCheckpointSaver

from cerebro.config import settings
from cerebro.logging import get_logger

logger = get_logger("cerebro.checkpointer")


@asynccontextmanager
async def checkpointer_cm() -> AsyncIterator[BaseCheckpointSaver[Any]]:
    """Yield the configured checkpointer, holding its connection open for the scope."""
    kind = settings.checkpointer
    if kind == "memory":
        from langgraph.checkpoint.memory import MemorySaver

        logger.info("checkpointer.selected", kind="memory")
        yield MemorySaver()
        return

    if kind == "postgres":
        if not settings.postgres_dsn:
            raise RuntimeError("checkpointer=postgres requires POSTGRES_DSN")
        from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

        logger.info("checkpointer.selected", kind="postgres")
        async with AsyncPostgresSaver.from_conn_string(settings.postgres_dsn) as saver:
            await saver.setup()
            yield saver
        return

    from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

    logger.info("checkpointer.selected", kind="sqlite", path=settings.sqlite_path)
    async with AsyncSqliteSaver.from_conn_string(settings.sqlite_path) as saver:
        yield saver

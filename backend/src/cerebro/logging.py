"""Structured logging via ``structlog``.

Human-readable console output locally; JSON in production. A pair of helpers make
the HITL lifecycle (``interrupt`` raised / ``resume`` received) easy to spot in the
logs, because those are the moments narrated live on stage.
"""

from __future__ import annotations

import logging
from typing import Any, cast

import structlog

from cerebro.config import settings

_configured = False


def configure_logging() -> None:
    """Configure ``structlog`` once. Safe to call repeatedly."""
    global _configured
    if _configured:
        return

    renderer: structlog.types.Processor = (
        structlog.processors.JSONRenderer()
        if (settings.log_json or settings.is_production)
        else structlog.dev.ConsoleRenderer(colors=True)
    )

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            renderer,
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )
    _configured = True


def get_logger(name: str) -> structlog.stdlib.BoundLogger:
    """Return a bound logger for ``name``."""
    configure_logging()
    return cast("structlog.stdlib.BoundLogger", structlog.get_logger(name))


def log_interrupt(thread_id: str, kind: str, **fields: Any) -> None:
    """Log that the graph paused for human input (an ``interrupt``)."""
    get_logger("cerebro.hitl").info("interrupt.raised", thread_id=thread_id, kind=kind, **fields)


def log_resume(thread_id: str, kind: str, action: str, **fields: Any) -> None:
    """Log that a human decision resumed the graph."""
    get_logger("cerebro.hitl").info("interrupt.resumed", thread_id=thread_id, kind=kind, action=action, **fields)

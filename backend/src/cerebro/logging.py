"""Structured logging via ``structlog``."""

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


def log_run_metrics(thread_id: str, metrics: dict[str, Any]) -> None:
    """Log the run's token/cost/latency totals as a single structured ``run.metrics`` line."""
    get_logger("cerebro.metrics").info(
        "run.metrics",
        thread_id=thread_id,
        tokens_in=metrics.get("tokens_in", 0),
        tokens_out=metrics.get("tokens_out", 0),
        est_cost_usd=metrics.get("est_cost_usd", 0.0),
        latency_ms=metrics.get("latency_ms", 0.0),
        estimated=metrics.get("estimated", False),
        nodes=len(metrics.get("per_node", [])),
    )

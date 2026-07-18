"""Cerebro evaluation harness."""

from __future__ import annotations

import logging as _logging

import structlog as _structlog

import cerebro.logging as _clog

_structlog.configure(
    processors=[
        _structlog.contextvars.merge_contextvars,
        _structlog.processors.add_log_level,
        _structlog.dev.ConsoleRenderer(colors=False),
    ],
    wrapper_class=_structlog.make_filtering_bound_logger(_logging.WARNING),
    logger_factory=_structlog.PrintLoggerFactory(),
    cache_logger_on_first_use=True,
)
_clog._configured = True

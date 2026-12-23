from __future__ import annotations

from collections import Counter
from datetime import UTC, date, datetime

from fastapi import HTTPException

from cerebro.config import settings

_STEPS_PER_RUN = 8

_counts: Counter[str] = Counter()
_day: date | None = None


def reset_usage() -> None:
    global _day
    _day = None
    _counts.clear()


def _consume(kind: str, limit: int) -> None:
    global _day
    if settings.run_limit_per_day <= 0:
        return
    today = datetime.now(UTC).date()
    if today != _day:
        _day = today
        _counts.clear()
    if _counts[kind] >= limit:
        raise HTTPException(
            status_code=429,
            detail="This public demo has reached its daily limit. Please try again tomorrow.",
        )
    _counts[kind] += 1


async def limit_runs() -> None:
    _consume("run", settings.run_limit_per_day)


async def limit_steps() -> None:
    _consume("step", settings.run_limit_per_day * _STEPS_PER_RUN)


async def limit_uploads() -> None:
    _consume("upload", settings.run_limit_per_day)

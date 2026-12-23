from __future__ import annotations

import pytest
from fastapi import HTTPException

from cerebro.api import limits
from cerebro.config import settings


@pytest.fixture(autouse=True)
def fresh_usage() -> None:
    limits.reset_usage()


async def test_runs_stop_at_daily_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "run_limit_per_day", 2)
    await limits.limit_runs()
    await limits.limit_runs()
    with pytest.raises(HTTPException) as caught:
        await limits.limit_runs()
    assert caught.value.status_code == 429
    await limits.limit_steps()


async def test_zero_means_unlimited(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "run_limit_per_day", 0)
    for _ in range(100):
        await limits.limit_runs()

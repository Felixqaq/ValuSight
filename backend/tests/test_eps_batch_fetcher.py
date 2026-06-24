from __future__ import annotations

import pandas as pd

from src.eps_batch_fetcher import (
    MIN_EXPECTED_UNIVERSE_SIZE,
    UNIVERSE_RETRY_DELAYS_SECONDS,
    fetch_full_stock_universe,
)


def _universe(size: int) -> pd.DataFrame:
    return pd.DataFrame({"stock_id": [str(1000 + i) for i in range(size)]})


def test_fetch_full_stock_universe_returns_immediately_when_large_enough(monkeypatch) -> None:
    calls = {"count": 0}

    def fake_fetch() -> pd.DataFrame:
        calls["count"] += 1
        return _universe(MIN_EXPECTED_UNIVERSE_SIZE)

    monkeypatch.setattr("src.eps_batch_fetcher.fetch_stock_universe", fake_fetch)
    monkeypatch.setattr(
        "src.eps_batch_fetcher.time.sleep",
        lambda _: (_ for _ in ()).throw(AssertionError("should not sleep")),
    )

    universe = fetch_full_stock_universe()

    assert len(universe) == MIN_EXPECTED_UNIVERSE_SIZE
    assert calls["count"] == 1


def test_fetch_full_stock_universe_retries_after_partial_outage(monkeypatch) -> None:
    sizes = [890, 890, MIN_EXPECTED_UNIVERSE_SIZE]
    sleeps: list[float] = []

    def fake_fetch() -> pd.DataFrame:
        return _universe(sizes.pop(0))

    monkeypatch.setattr("src.eps_batch_fetcher.fetch_stock_universe", fake_fetch)
    monkeypatch.setattr("src.eps_batch_fetcher.time.sleep", sleeps.append)

    universe = fetch_full_stock_universe()

    assert len(universe) == MIN_EXPECTED_UNIVERSE_SIZE
    assert sleeps == list(UNIVERSE_RETRY_DELAYS_SECONDS[:2])


def test_fetch_full_stock_universe_gives_up_after_exhausting_retries(monkeypatch) -> None:
    sleeps: list[float] = []

    monkeypatch.setattr("src.eps_batch_fetcher.fetch_stock_universe", lambda: _universe(890))
    monkeypatch.setattr("src.eps_batch_fetcher.time.sleep", sleeps.append)

    universe = fetch_full_stock_universe()

    assert len(universe) == 890
    assert sleeps == list(UNIVERSE_RETRY_DELAYS_SECONDS)

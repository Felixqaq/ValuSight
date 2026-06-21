from __future__ import annotations

import pandas as pd

from src.eps_batch_fetcher import BATCH_SIZE, fetch_full_universe


def _universe(n: int) -> pd.DataFrame:
    return pd.DataFrame({"stock_id": [str(1000 + i) for i in range(n)]})


def test_fetch_full_universe_returns_immediately_when_large_enough(monkeypatch) -> None:
    calls = {"count": 0}

    def fake_fetch() -> pd.DataFrame:
        calls["count"] += 1
        return _universe(BATCH_SIZE * 4)

    monkeypatch.setattr("src.eps_batch_fetcher.fetch_stock_universe", fake_fetch)
    monkeypatch.setattr(
        "src.eps_batch_fetcher.time.sleep",
        lambda _: (_ for _ in ()).throw(AssertionError("should not sleep")),
    )

    result = fetch_full_universe()

    assert len(result) == BATCH_SIZE * 4
    assert calls["count"] == 1


def test_fetch_full_universe_retries_after_partial_exchange_failure(monkeypatch) -> None:
    responses = [_universe(BATCH_SIZE * 2), _universe(BATCH_SIZE * 2), _universe(BATCH_SIZE * 4)]
    sleeps: list[float] = []

    def fake_fetch() -> pd.DataFrame:
        return responses.pop(0)

    monkeypatch.setattr("src.eps_batch_fetcher.fetch_stock_universe", fake_fetch)
    monkeypatch.setattr("src.eps_batch_fetcher.time.sleep", lambda delay: sleeps.append(delay))

    result = fetch_full_universe()

    assert len(result) == BATCH_SIZE * 4
    assert sleeps == [30.0, 60.0]


def test_fetch_full_universe_gives_up_after_exhausting_retries(monkeypatch) -> None:
    def fake_fetch() -> pd.DataFrame:
        return _universe(BATCH_SIZE * 2)

    monkeypatch.setattr("src.eps_batch_fetcher.fetch_stock_universe", fake_fetch)
    monkeypatch.setattr("src.eps_batch_fetcher.time.sleep", lambda _: None)

    result = fetch_full_universe()

    assert len(result) == BATCH_SIZE * 2

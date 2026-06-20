from __future__ import annotations

import pandas as pd
import pytest

from src import eps_batch_fetcher


def _patch_universe(monkeypatch: pytest.MonkeyPatch, stock_ids: list[str]) -> None:
    universe = pd.DataFrame({"stock_id": stock_ids, "market_type": ["twse"] * len(stock_ids)})
    monkeypatch.setattr(eps_batch_fetcher, "fetch_stock_universe", lambda: universe)


def test_main_skips_gracefully_when_requested_batch_is_out_of_range(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    """A degraded universe fetch (e.g. TWSE OpenAPI flaking) can leave fewer
    batches than the CI workflow expects. This must not fail the run — the
    next scheduled run will retry with a fresh universe.
    """
    monkeypatch.setattr(eps_batch_fetcher, "CACHE_PATH", tmp_path / "eps_history_cache.json")
    _patch_universe(monkeypatch, [f"{1000 + i}" for i in range(10)])
    monkeypatch.setattr(eps_batch_fetcher.sys, "argv", ["eps_batch_fetcher", "--batch", "3"])
    run_batch_calls = []
    monkeypatch.setattr(eps_batch_fetcher, "run_batch", lambda *a, **k: run_batch_calls.append(a))

    eps_batch_fetcher.main()

    assert run_batch_calls == []


def test_main_exits_with_error_when_universe_is_completely_empty(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    monkeypatch.setattr(eps_batch_fetcher, "CACHE_PATH", tmp_path / "eps_history_cache.json")
    _patch_universe(monkeypatch, [])
    monkeypatch.setattr(eps_batch_fetcher.sys, "argv", ["eps_batch_fetcher", "--batch", "0"])

    with pytest.raises(SystemExit) as exc_info:
        eps_batch_fetcher.main()

    assert exc_info.value.code == 1


def test_main_runs_requested_batch_when_in_range(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    monkeypatch.setattr(eps_batch_fetcher, "CACHE_PATH", tmp_path / "eps_history_cache.json")
    _patch_universe(monkeypatch, [f"{1000 + i}" for i in range(10)])
    monkeypatch.setattr(eps_batch_fetcher.sys, "argv", ["eps_batch_fetcher", "--batch", "0"])
    run_batch_calls = []
    monkeypatch.setattr(
        eps_batch_fetcher, "run_batch", lambda *a, **k: run_batch_calls.append(a)
    )

    eps_batch_fetcher.main()

    assert len(run_batch_calls) == 1
    assert run_batch_calls[0][0] == 0

from __future__ import annotations

import sys

import pandas as pd
import pytest

from src import eps_batch_fetcher


def test_main_skips_out_of_range_batch_without_failing(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    """Regression test for the EPS History Batch Fetcher GitHub Action failures.

    When TWSE's OpenAPI transiently fails, fetch_stock_universe() falls back to
    a smaller universe (e.g. TPEX only), which yields fewer batches than the
    cron schedule expects (batch 0-3). Requesting an out-of-range batch must
    no longer raise SystemExit and fail the workflow run.
    """
    small_universe = pd.DataFrame(
        {"stock_id": [str(1000 + i) for i in range(5)], "market_type": ["tpex"] * 5}
    )
    monkeypatch.setattr(eps_batch_fetcher, "fetch_stock_universe", lambda: small_universe)
    monkeypatch.setattr(eps_batch_fetcher, "BATCH_SIZE", 2)
    monkeypatch.setattr(eps_batch_fetcher, "CACHE_PATH", tmp_path / "eps_history_cache.json")
    monkeypatch.setattr(sys, "argv", ["eps_batch_fetcher", "--batch", "3"])

    eps_batch_fetcher.main()

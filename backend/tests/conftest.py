from __future__ import annotations

import pandas as pd
import pytest


@pytest.fixture(autouse=True)
def _disable_finmind_eps_history(monkeypatch: pytest.MonkeyPatch) -> None:
    """Prevent real FinMind EPS history HTTP calls in unit tests."""
    monkeypatch.setattr(
        "src.data_fetcher._fetch_finmind_eps_history_frame",
        lambda stock_id, session=None, start_date=None: pd.DataFrame(),
    )


@pytest.fixture(autouse=True)
def _disable_eps_history_cache(monkeypatch: pytest.MonkeyPatch) -> None:
    """Prevent the on-disk EPS history cache from leaking into unit tests.

    The cache file is populated by the nightly batch fetcher and its contents
    would override expected NaN/None values in tests that only supply partial
    mock data.  Tests that want to exercise cache-merging behaviour should
    re-patch _load_eps_history_cache themselves.
    """
    monkeypatch.setattr(
        "src.data_fetcher._load_eps_history_cache",
        lambda: pd.DataFrame(columns=["stock_id", "eps_year_2", "eps_year_3", "eps_year_4", "eps_year_5"]),
    )

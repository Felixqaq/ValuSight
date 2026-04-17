from __future__ import annotations

import pandas as pd
import pytest


@pytest.fixture(autouse=True)
def _disable_finmind_eps_history(monkeypatch: pytest.MonkeyPatch) -> None:
    """Prevent real FinMind EPS history HTTP calls in unit tests.

    Tests that explicitly want to exercise the FinMind EPS history path
    should override this by re-patching _fetch_finmind_eps_history_frame
    within their own body.
    """
    monkeypatch.setattr(
        "src.data_fetcher._fetch_finmind_eps_history_frame",
        lambda stock_id, session=None, start_date=None: pd.DataFrame(),
    )

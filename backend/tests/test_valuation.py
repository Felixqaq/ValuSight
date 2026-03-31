from __future__ import annotations

import pytest
import pandas as pd

from src.valuation import apply_valuation_models


def test_apply_valuation_models_uses_spec_formulas() -> None:
    frame = pd.DataFrame(
        [
            {
                "close_price": 5.0,
                "current_assets": 1000.0,
                "total_liabilities": 200.0,
                "shares_outstanding": 100.0,
                "operating_cash_flow": 200.0,
                "capital_expenditure": 50.0,
                "market_cap": 1000.0,
                "eps_year_1": 1.0,
                "eps_year_2": 2.0,
                "eps_year_3": 3.0,
                "eps_year_4": 4.0,
                "eps_year_5": 5.0,
            }
        ]
    )

    valued = apply_valuation_models(frame)
    row = valued.iloc[0]

    assert row["ncav_per_share"] == pytest.approx(8.0)
    assert row["ncav_discount"] == pytest.approx(37.5)
    assert row["fcf"] == pytest.approx(150.0)
    assert row["fcf_yield"] == pytest.approx(15.0)
    assert row["normalized_eps"] == pytest.approx(3.0)
    assert row["normalized_value"] == pytest.approx(30.0)
    assert row["margin_of_safety"] == pytest.approx(83.3333333333)

from __future__ import annotations

import pandas as pd
import pytest

from src.valuation import (
    apply_valuation_models,
    calculate_altman_z_score,
    calculate_fcf_yield,
    calculate_ncav,
    calculate_normalized_earnings,
)


def test_apply_valuation_models_uses_spec_formulas() -> None:
    frame = pd.DataFrame(
        [
            {
                "close_price": 5.0,
                "current_assets": 1000.0,
                "current_liabilities": 400.0,
                "total_assets": 1500.0,
                "total_liabilities": 200.0,
                "retained_earnings": 200.0,
                "shares_outstanding": 100.0,
                "revenue": 1800.0,
                "ebit": 300.0,
                "operating_cash_flow": 200.0,
                "capital_expenditure": 50.0,
                "market_cap": 1000.0,
                "eps_year_1": 1.0,
                "eps_year_2": 2.0,
                "eps_year_3": 3.0,
                "eps_year_4": 4.0,
                "eps_year_5": 5.0,
                "sector": "24",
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
    assert row["altman_z_score"] == pytest.approx(5.5266666667)
    assert row["altman_zone"] == "安全區"
    assert row["margin_of_safety"] == pytest.approx(83.3333333333)


def test_calculate_normalized_earnings_uses_latest_eps_when_history_is_missing() -> None:
    frame = pd.DataFrame(
        [
            {
                "close_price": 20.0,
                "eps_year_1": 4.2,
                "eps_year_2": None,
                "eps_year_3": None,
                "eps_year_4": None,
                "eps_year_5": None,
            }
        ]
    )

    valued = calculate_normalized_earnings(frame)
    row = valued.iloc[0]

    assert row["normalized_eps"] == pytest.approx(4.2)
    assert row["normalized_value"] == pytest.approx(42.0)


def test_calculate_fcf_yield_handles_missing_cash_flow_without_raising() -> None:
    frame = pd.DataFrame(
        [
            {
                "operating_cash_flow": None,
                "capital_expenditure": 50.0,
                "market_cap": 1000.0,
            }
        ]
    )

    valued = calculate_fcf_yield(frame)
    row = valued.iloc[0]

    assert pd.isna(row["fcf"])
    assert pd.isna(row["fcf_yield"])
    assert bool(row["fcf_is_undervalued"]) is False


def test_calculate_ncav_handles_missing_current_assets_without_raising() -> None:
    frame = pd.DataFrame(
        [
            {
                "current_assets": None,
                "total_liabilities": 200.0,
                "shares_outstanding": 100.0,
                "close_price": 5.0,
            }
        ]
    )

    valued = calculate_ncav(frame)
    row = valued.iloc[0]

    assert pd.isna(row["ncav_per_share"])
    assert pd.isna(row["ncav_discount"])
    assert bool(row["ncav_is_undervalued"]) is False


def test_calculate_altman_z_score_skips_financial_sector() -> None:
    frame = pd.DataFrame(
        [
            {
                "sector": "17",
                "current_assets": 1000.0,
                "current_liabilities": 400.0,
                "total_assets": 1500.0,
                "retained_earnings": 200.0,
                "ebit": 300.0,
                "market_cap": 1000.0,
                "total_liabilities": 200.0,
                "revenue": 1800.0,
            }
        ]
    )

    valued = calculate_altman_z_score(frame)
    row = valued.iloc[0]

    assert pd.isna(row["altman_z_score"])
    assert row["altman_zone"] is None


def test_calculate_altman_z_score_returns_null_when_required_inputs_are_missing() -> None:
    frame = pd.DataFrame(
        [
            {
                "sector": "24",
                "current_assets": 1000.0,
                "current_liabilities": 400.0,
                "total_assets": 1500.0,
                "retained_earnings": 200.0,
                "ebit": 300.0,
                "market_cap": 1000.0,
                "total_liabilities": 200.0,
                "revenue": None,
            }
        ]
    )

    valued = calculate_altman_z_score(frame)
    row = valued.iloc[0]

    assert pd.isna(row["altman_z_score"])
    assert row["altman_zone"] is None

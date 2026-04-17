from __future__ import annotations

import pandas as pd
import pytest

from src.valuation import (
    apply_valuation_models,
    calculate_altman_z_score,
    calculate_eps_quality,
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


def test_calculate_eps_quality_counts_positive_and_negative_years() -> None:
    frame = pd.DataFrame(
        [
            {
                "eps_year_1": 5.0,
                "eps_year_2": 3.0,
                "eps_year_3": -1.0,
                "eps_year_4": 2.0,
                "eps_year_5": 4.0,
            }
        ]
    )

    valued = calculate_eps_quality(frame)
    row = valued.iloc[0]

    assert row["eps_history_count"] == 5
    assert row["eps_positive_years_5y"] == 4
    assert row["eps_negative_years_5y"] == 1
    assert bool(row["eps_stability_pass"]) is True


def test_calculate_eps_quality_fails_when_fewer_than_four_positive_years() -> None:
    frame = pd.DataFrame(
        [
            {
                "eps_year_1": 5.0,
                "eps_year_2": 3.0,
                "eps_year_3": -1.0,
                "eps_year_4": -2.0,
                "eps_year_5": 4.0,
            }
        ]
    )

    valued = calculate_eps_quality(frame)
    row = valued.iloc[0]

    assert row["eps_positive_years_5y"] == 3
    assert bool(row["eps_stability_pass"]) is False


def test_calculate_eps_quality_returns_none_when_insufficient_history() -> None:
    frame = pd.DataFrame(
        [
            {
                "eps_year_1": 5.0,
                "eps_year_2": 3.0,
                "eps_year_3": None,
                "eps_year_4": None,
                "eps_year_5": None,
            }
        ]
    )

    valued = calculate_eps_quality(frame)
    row = valued.iloc[0]

    assert row["eps_history_count"] == 2
    assert pd.isna(row["eps_stability_pass"])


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

from __future__ import annotations

import pandas as pd

from src.screener import screen_stocks


def test_screen_stocks_uses_current_ratio_and_debt_to_equity_for_risk_control() -> None:
    frame = pd.DataFrame(
        [
            {
                "ticker": "A.TW",
                "close_price": 50.0,
                "ncav_per_share": 100.0,
                "normalized_value": 80.0,
                "current_assets": 180.0,
                "current_liabilities": 100.0,
                "operating_cash_flow_year_1": None,
                "operating_cash_flow_year_2": None,
                "operating_cash_flow_year_3": None,
                "week52_high": 80.0,
                "shareholder_equity": 100.0,
                "total_liabilities": 150.0,
                "operating_income": 60.0,
                "finance_costs": None,
                "fcf_is_undervalued": True,
                "margin_of_safety_label": "+37.5% 安全邊際",
            },
            {
                "ticker": "B.TW",
                "close_price": 50.0,
                "ncav_per_share": 100.0,
                "normalized_value": 80.0,
                "current_assets": 140.0,
                "current_liabilities": 100.0,
                "operating_cash_flow_year_1": None,
                "operating_cash_flow_year_2": None,
                "operating_cash_flow_year_3": None,
                "week52_high": 70.0,
                "shareholder_equity": 100.0,
                "total_liabilities": 150.0,
                "operating_income": 60.0,
                "finance_costs": None,
                "fcf_is_undervalued": False,
                "margin_of_safety_label": "+37.5% 安全邊際",
            },
        ]
    )

    screened = screen_stocks(frame)

    assert bool(screened.loc[0, "current_ratio_pass"]) is True
    assert bool(screened.loc[0, "debt_to_equity_pass"]) is True
    assert bool(screened.loc[0, "risk_control_pass"]) is True
    assert bool(screened.loc[0, "qualified"]) is True
    assert screened.loc[0, "risk_tags"] == ["穩定自由現金流", "高流動性", "絕佳逆向機會"]
    assert pd.isna(screened.loc[0, "operating_cash_flow_3y_pass"])
    assert pd.isna(screened.loc[0, "interest_coverage_pass"])

    assert bool(screened.loc[1, "current_ratio_pass"]) is False
    assert bool(screened.loc[1, "debt_to_equity_pass"]) is True
    assert bool(screened.loc[1, "risk_control_pass"]) is False
    assert bool(screened.loc[1, "qualified"]) is False


def test_screen_stocks_earnings_quality_gate_blocks_and_passes_correctly() -> None:
    common = {
        "close_price": 50.0,
        "ncav_per_share": 100.0,
        "normalized_value": 80.0,
        "current_assets": 300.0,
        "current_liabilities": 100.0,
        "week52_high": 80.0,
        "shareholder_equity": 100.0,
        "total_liabilities": 150.0,
        "operating_income": 60.0,
        "finance_costs": None,
        "fcf_is_undervalued": True,
        "margin_of_safety_label": "+37.5% 安全邊際",
    }
    frame = pd.DataFrame(
        [
            {**common, "ticker": "A.TW", "eps_stability_pass": True},
            {**common, "ticker": "B.TW", "eps_stability_pass": False},
            {**common, "ticker": "C.TW", "eps_stability_pass": None},
        ]
    )

    screened = screen_stocks(frame)

    assert bool(screened.loc[0, "earnings_quality_pass"]) is True
    assert bool(screened.loc[0, "qualified"]) is True

    assert bool(screened.loc[1, "earnings_quality_pass"]) is False
    assert bool(screened.loc[1, "qualified"]) is False

    assert pd.isna(screened.loc[2, "earnings_quality_pass"])
    assert bool(screened.loc[2, "qualified"]) is True  # None/NaN = insufficient history, passes through


def test_screen_stocks_uses_financial_sector_specific_rules() -> None:
    frame = pd.DataFrame(
        [
            {
                "ticker": "2882.TW",
                "sector": "17",
                "close_price": 30.0,
                "ncav_per_share": None,
                "normalized_value": 60.0,
                "current_assets": None,
                "current_liabilities": None,
                "total_assets": 2000.0,
                "week52_high": 50.0,
                "shareholder_equity": 130.0,
                "total_liabilities": 1870.0,
                "eps_year_1": 2.2,
                "pe_ratio": 11.5,
                "pb_ratio": 1.25,
                "operating_income": 400.0,
                "finance_costs": None,
                "fcf_is_undervalued": False,
                "margin_of_safety_label": "+50.0% 安全邊際",
            },
            {
                "ticker": "2881.TW",
                "sector": "17",
                "close_price": 30.0,
                "ncav_per_share": None,
                "normalized_value": 60.0,
                "current_assets": None,
                "current_liabilities": None,
                "total_assets": 2000.0,
                "week52_high": 50.0,
                "shareholder_equity": 60.0,
                "total_liabilities": 1940.0,
                "eps_year_1": -0.2,
                "pe_ratio": 18.0,
                "pb_ratio": 1.8,
                "operating_income": 100.0,
                "finance_costs": None,
                "fcf_is_undervalued": False,
                "margin_of_safety_label": "+50.0% 安全邊際",
            },
        ]
    )

    screened = screen_stocks(frame)

    assert pd.isna(screened.loc[0, "current_ratio"])
    assert pd.isna(screened.loc[0, "current_ratio_pass"])
    assert bool(screened.loc[0, "financial_equity_to_assets_pass"]) is True
    assert bool(screened.loc[0, "financial_eps_positive_pass"]) is True
    assert bool(screened.loc[0, "financial_pb_pass"]) is True
    assert bool(screened.loc[0, "financial_pe_pass"]) is True
    assert bool(screened.loc[0, "risk_control_pass"]) is True
    assert bool(screened.loc[0, "qualified"]) is True
    assert screened.loc[0, "risk_tags"] == ["資本穩健", "低淨值比", "絕佳逆向機會"]
    assert screened.loc[0, "health_checks"][0]["label"] == "股東權益 / 資產 >= 5%"

    assert pd.isna(screened.loc[1, "current_ratio_pass"])
    assert bool(screened.loc[1, "financial_equity_to_assets_pass"]) is False
    assert bool(screened.loc[1, "financial_eps_positive_pass"]) is False
    assert bool(screened.loc[1, "financial_pb_pass"]) is False
    assert bool(screened.loc[1, "financial_pe_pass"]) is False
    assert bool(screened.loc[1, "risk_control_pass"]) is False
    assert bool(screened.loc[1, "qualified"]) is False

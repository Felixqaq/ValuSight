from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd


def _numeric_column(frame: pd.DataFrame, column: str) -> pd.Series:
    if column not in frame.columns:
        return pd.Series(np.nan, index=frame.index, dtype="float64")
    return pd.to_numeric(frame[column], errors="coerce")


def _flag_is_true(value: Any) -> bool:
    if value is None or pd.isna(value):
        return False
    return bool(value)


def _build_risk_tags(row: pd.Series) -> list[str]:
    tags: list[str] = []
    if _flag_is_true(row.get("fcf_is_undervalued")):
        tags.append("穩定自由現金流")
    if _flag_is_true(row.get("current_ratio_pass")):
        tags.append("高流動性")
    if _flag_is_true(row.get("is_contrarian")):
        tags.append("絕佳逆向機會")
    return tags


def _build_health_checks(row: pd.Series) -> list[dict[str, Any]]:
    return [
        {
            "label": "流動比率 >= 150%",
            "passed": _flag_is_true(row.get("current_ratio_pass")),
            "value": f"{row.get('current_ratio', np.nan):.1f}%" if pd.notna(row.get("current_ratio")) else "N/A",
        },
        {
            "label": "營運現金流連 3 年正值",
            "passed": _flag_is_true(row.get("operating_cash_flow_3y_pass")),
            "value": (
                f"最近三年最小值 {row.get('operating_cash_flow_3y_min', np.nan):,.0f}"
                if pd.notna(row.get("operating_cash_flow_3y_min"))
                else "N/A"
            ),
        },
        {
            "label": "負債權益比 <= 200%",
            "passed": _flag_is_true(row.get("debt_to_equity_pass")),
            "value": f"{row.get('debt_to_equity_ratio', np.nan):.1f}%" if pd.notna(row.get("debt_to_equity_ratio")) else "N/A",
        },
        {
            "label": "利息保障倍數 > 5x",
            "passed": _flag_is_true(row.get("interest_coverage_pass")),
            "value": f"{row.get('interest_coverage', np.nan):.1f}x" if pd.notna(row.get("interest_coverage")) else "N/A",
        },
    ]


def screen_stocks(frame: pd.DataFrame) -> pd.DataFrame:
    screened = frame.copy()
    ocf_columns = sorted(column for column in screened.columns if column.startswith("operating_cash_flow_year_"))
    current_assets = _numeric_column(screened, "current_assets")
    current_liabilities = _numeric_column(screened, "current_liabilities")
    total_liabilities = _numeric_column(screened, "total_liabilities")
    shareholder_equity = _numeric_column(screened, "shareholder_equity")
    close_price = _numeric_column(screened, "close_price")
    week52_high = _numeric_column(screened, "week52_high")
    operating_income = _numeric_column(screened, "operating_income")
    finance_costs = _numeric_column(screened, "finance_costs")
    ncav_per_share = _numeric_column(screened, "ncav_per_share")
    normalized_value = _numeric_column(screened, "normalized_value")

    screened["current_ratio"] = np.where(
        current_liabilities > 0,
        current_assets / current_liabilities * 100.0,
        np.nan,
    )
    current_ratio = _numeric_column(screened, "current_ratio")
    current_ratio_pass = pd.Series(None, index=screened.index, dtype="object")
    has_current_ratio = current_ratio.notna()
    current_ratio_pass.loc[has_current_ratio] = current_ratio.loc[has_current_ratio] >= 150.0
    screened["current_ratio_pass"] = current_ratio_pass

    if ocf_columns:
        ocf_history = screened[ocf_columns].apply(pd.to_numeric, errors="coerce")
        has_ocf_history = ocf_history.notna().any(axis=1)
        ocf_pass = pd.Series(None, index=screened.index, dtype="object")
        ocf_pass.loc[has_ocf_history] = ocf_history.loc[has_ocf_history].gt(0).all(axis=1)
        screened["operating_cash_flow_3y_pass"] = ocf_pass
        screened["operating_cash_flow_3y_min"] = ocf_history.min(axis=1, skipna=True)
    else:
        screened["operating_cash_flow_3y_pass"] = pd.Series(None, index=screened.index, dtype="object")
        screened["operating_cash_flow_3y_min"] = np.nan

    screened["safety_margin_pass"] = (
        (close_price < ncav_per_share * 0.7)
        | (close_price < normalized_value * 0.7)
    )
    screened["debt_to_equity_ratio"] = np.where(
        shareholder_equity > 0,
        total_liabilities / shareholder_equity * 100.0,
        np.nan,
    )
    debt_to_equity_ratio = _numeric_column(screened, "debt_to_equity_ratio")
    debt_to_equity_pass = debt_to_equity_ratio.le(200.0) & debt_to_equity_ratio.notna()
    screened["debt_to_equity_pass"] = debt_to_equity_pass

    current_ratio_pass_bool = current_ratio.fillna(np.nan).ge(150.0) & current_ratio.notna()
    screened["risk_control_pass"] = np.where(
        has_current_ratio,
        current_ratio_pass_bool & debt_to_equity_pass,
        debt_to_equity_pass,
    )

    screened["contrarian_drop_pct"] = np.where(
        week52_high > 0,
        (close_price - week52_high) / week52_high * 100.0,
        np.nan,
    )
    screened["is_contrarian"] = screened["contrarian_drop_pct"] <= -30.0

    screened["interest_coverage"] = np.where(
        finance_costs.abs() > 0,
        operating_income / finance_costs.abs(),
        np.nan,
    )
    interest_coverage = _numeric_column(screened, "interest_coverage")
    interest_coverage_pass = pd.Series(None, index=screened.index, dtype="object")
    has_interest_coverage = finance_costs.abs() > 0
    interest_coverage_pass.loc[has_interest_coverage] = (
        interest_coverage.loc[has_interest_coverage] > 5.0
    )
    screened["interest_coverage_pass"] = interest_coverage_pass

    screened["qualified"] = screened["safety_margin_pass"] & screened["risk_control_pass"]
    screened["risk_tags"] = screened.apply(_build_risk_tags, axis=1)
    screened["health_checks"] = screened.apply(_build_health_checks, axis=1)
    return screened

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd


def _build_risk_tags(row: pd.Series) -> list[str]:
    tags: list[str] = []
    if bool(row.get("fcf_is_undervalued")):
        tags.append("穩定自由現金流")
    if bool(row.get("current_ratio_pass")):
        tags.append("高流動性")
    if bool(row.get("is_contrarian")):
        tags.append("絕佳逆向機會")
    return tags


def _build_health_checks(row: pd.Series) -> list[dict[str, Any]]:
    return [
        {
            "label": "流動比率 > 120%",
            "passed": bool(row.get("current_ratio_pass")),
            "value": f"{row.get('current_ratio', np.nan):.1f}%" if pd.notna(row.get("current_ratio")) else "N/A",
        },
        {
            "label": "營運現金流連 3 年正值",
            "passed": bool(row.get("operating_cash_flow_3y_pass")),
            "value": (
                f"最近三年最小值 {row.get('operating_cash_flow_3y_min', np.nan):,.0f}"
                if pd.notna(row.get("operating_cash_flow_3y_min"))
                else "N/A"
            ),
        },
        {
            "label": "負債權益比 < 40%",
            "passed": bool(row.get("debt_to_equity_pass")),
            "value": f"{row.get('debt_to_equity_ratio', np.nan):.1f}%" if pd.notna(row.get("debt_to_equity_ratio")) else "N/A",
        },
        {
            "label": "利息保障倍數 > 5x",
            "passed": bool(row.get("interest_coverage_pass")),
            "value": f"{row.get('interest_coverage', np.nan):.1f}x" if pd.notna(row.get("interest_coverage")) else "N/A",
        },
    ]


def screen_stocks(frame: pd.DataFrame) -> pd.DataFrame:
    screened = frame.copy()
    ocf_columns = sorted(column for column in screened.columns if column.startswith("operating_cash_flow_year_"))

    screened["current_ratio"] = np.where(
        pd.to_numeric(screened["current_liabilities"], errors="coerce") > 0,
        pd.to_numeric(screened["current_assets"], errors="coerce")
        / pd.to_numeric(screened["current_liabilities"], errors="coerce")
        * 100.0,
        np.nan,
    )
    screened["current_ratio_pass"] = screened["current_ratio"] > 120.0

    if ocf_columns:
        ocf_history = screened[ocf_columns].apply(pd.to_numeric, errors="coerce")
        screened["operating_cash_flow_3y_pass"] = ocf_history.gt(0).all(axis=1)
        screened["operating_cash_flow_3y_min"] = ocf_history.min(axis=1, skipna=True)
    else:
        screened["operating_cash_flow_3y_pass"] = False
        screened["operating_cash_flow_3y_min"] = np.nan

    screened["safety_margin_pass"] = (
        (screened["close_price"] < screened["ncav_per_share"] * 0.7)
        | (screened["close_price"] < screened["normalized_value"] * 0.7)
    )
    screened["risk_control_pass"] = screened["current_ratio_pass"] & screened["operating_cash_flow_3y_pass"]

    screened["contrarian_drop_pct"] = np.where(
        pd.to_numeric(screened["week52_high"], errors="coerce") > 0,
        (
            pd.to_numeric(screened["close_price"], errors="coerce")
            - pd.to_numeric(screened["week52_high"], errors="coerce")
        )
        / pd.to_numeric(screened["week52_high"], errors="coerce")
        * 100.0,
        np.nan,
    )
    screened["is_contrarian"] = screened["contrarian_drop_pct"] <= -30.0

    screened["debt_to_equity_ratio"] = np.where(
        pd.to_numeric(screened["shareholder_equity"], errors="coerce") > 0,
        pd.to_numeric(screened["total_liabilities"], errors="coerce")
        / pd.to_numeric(screened["shareholder_equity"], errors="coerce")
        * 100.0,
        np.nan,
    )
    screened["debt_to_equity_pass"] = screened["debt_to_equity_ratio"] < 40.0

    screened["interest_coverage"] = np.where(
        pd.to_numeric(screened["finance_costs"], errors="coerce").abs() > 0,
        pd.to_numeric(screened["operating_income"], errors="coerce")
        / pd.to_numeric(screened["finance_costs"], errors="coerce").abs(),
        np.nan,
    )
    screened["interest_coverage_pass"] = screened["interest_coverage"] > 5.0

    screened["qualified"] = screened["safety_margin_pass"] & screened["risk_control_pass"]
    screened["risk_tags"] = screened.apply(_build_risk_tags, axis=1)
    screened["health_checks"] = screened.apply(_build_health_checks, axis=1)
    return screened

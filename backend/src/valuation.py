from __future__ import annotations

import numpy as np
import pandas as pd

DEFAULT_DEFENSIVE_PE_RATIO = 10.0
DEFAULT_FCF_YIELD_THRESHOLD = 8.0


def _coalesce_columns(frame: pd.DataFrame, *columns: str) -> pd.Series:
    series = pd.Series(np.nan, index=frame.index, dtype="float64")
    for column in columns:
        if column in frame.columns:
            series = series.fillna(pd.to_numeric(frame[column], errors="coerce"))
    return series


def calculate_ncav(frame: pd.DataFrame) -> pd.DataFrame:
    valued = frame.copy()
    shares_outstanding = _coalesce_columns(valued, "shares_outstanding", "shares_outstanding_yf")
    valued["shares_outstanding"] = shares_outstanding
    valued["ncav_per_share"] = np.where(
        shares_outstanding > 0,
        (pd.to_numeric(valued["current_assets"], errors="coerce") - pd.to_numeric(valued["total_liabilities"], errors="coerce"))
        / shares_outstanding,
        np.nan,
    )
    valued["ncav_is_undervalued"] = valued["close_price"] < valued["ncav_per_share"]
    valued["ncav_discount"] = np.where(
        valued["ncav_per_share"] > 0,
        (valued["ncav_per_share"] - valued["close_price"]) / valued["ncav_per_share"] * 100.0,
        np.nan,
    )
    return valued


def calculate_fcf_yield(
    frame: pd.DataFrame,
    *,
    fcf_yield_threshold: float = DEFAULT_FCF_YIELD_THRESHOLD,
) -> pd.DataFrame:
    valued = frame.copy()
    valued["fcf"] = pd.to_numeric(valued["operating_cash_flow"], errors="coerce") - pd.to_numeric(
        valued["capital_expenditure"],
        errors="coerce",
    )
    valued["fcf_yield"] = np.where(
        pd.to_numeric(valued["market_cap"], errors="coerce") > 0,
        valued["fcf"] / pd.to_numeric(valued["market_cap"], errors="coerce") * 100.0,
        np.nan,
    )
    valued["fcf_is_undervalued"] = valued["fcf_yield"] > fcf_yield_threshold
    return valued


def calculate_normalized_earnings(
    frame: pd.DataFrame,
    *,
    defensive_pe_ratio: float = DEFAULT_DEFENSIVE_PE_RATIO,
) -> pd.DataFrame:
    valued = frame.copy()
    eps_columns = sorted(column for column in valued.columns if column.startswith("eps_year_"))
    if not eps_columns:
        valued["normalized_eps"] = np.nan
    else:
        valued["normalized_eps"] = valued[eps_columns].apply(pd.to_numeric, errors="coerce").mean(axis=1)
    valued["normalized_value"] = valued["normalized_eps"] * defensive_pe_ratio
    valued["normalized_is_undervalued"] = valued["close_price"] < valued["normalized_value"]
    valued["normalized_discount"] = np.where(
        valued["normalized_value"] > 0,
        (valued["normalized_value"] - valued["close_price"]) / valued["normalized_value"] * 100.0,
        np.nan,
    )
    return valued


def apply_valuation_models(
    frame: pd.DataFrame,
    *,
    defensive_pe_ratio: float = DEFAULT_DEFENSIVE_PE_RATIO,
    fcf_yield_threshold: float = DEFAULT_FCF_YIELD_THRESHOLD,
) -> pd.DataFrame:
    valued = calculate_ncav(frame)
    valued = calculate_fcf_yield(valued, fcf_yield_threshold=fcf_yield_threshold)
    valued = calculate_normalized_earnings(valued, defensive_pe_ratio=defensive_pe_ratio)
    valued["margin_of_safety"] = valued[["ncav_discount", "normalized_discount"]].max(axis=1, skipna=True)
    valued["margin_of_safety_label"] = valued["margin_of_safety"].apply(
        lambda value: f"{value:+.1f}% 安全邊際" if pd.notna(value) else "N/A"
    )
    return valued

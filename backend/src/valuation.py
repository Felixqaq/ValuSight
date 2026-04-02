from __future__ import annotations

import numpy as np
import pandas as pd

DEFAULT_DEFENSIVE_PE_RATIO = 10.0
DEFAULT_FCF_YIELD_THRESHOLD = 8.0


def _numeric_column(frame: pd.DataFrame, column: str) -> pd.Series:
    if column not in frame.columns:
        return pd.Series(np.nan, index=frame.index, dtype="float64")
    return pd.to_numeric(frame[column], errors="coerce")


def _coalesce_columns(frame: pd.DataFrame, *columns: str) -> pd.Series:
    series = pd.Series(np.nan, index=frame.index, dtype="float64")
    for column in columns:
        if column in frame.columns:
            series = series.fillna(pd.to_numeric(frame[column], errors="coerce"))
    return series


def calculate_ncav(frame: pd.DataFrame) -> pd.DataFrame:
    valued = frame.copy()
    shares_outstanding = _coalesce_columns(valued, "shares_outstanding", "shares_outstanding_yf")
    current_assets = _numeric_column(valued, "current_assets")
    total_liabilities = _numeric_column(valued, "total_liabilities")
    close_price = _numeric_column(valued, "close_price")
    valued["shares_outstanding"] = shares_outstanding
    valued["ncav_per_share"] = np.where(
        shares_outstanding > 0,
        (current_assets - total_liabilities) / shares_outstanding,
        np.nan,
    )
    valued["ncav_is_undervalued"] = close_price < valued["ncav_per_share"]
    valued["ncav_discount"] = np.where(
        valued["ncav_per_share"] > 0,
        (valued["ncav_per_share"] - close_price) / valued["ncav_per_share"] * 100.0,
        np.nan,
    )
    return valued


def calculate_fcf_yield(
    frame: pd.DataFrame,
    *,
    fcf_yield_threshold: float = DEFAULT_FCF_YIELD_THRESHOLD,
) -> pd.DataFrame:
    valued = frame.copy()
    operating_cash_flow = _numeric_column(valued, "operating_cash_flow")
    capital_expenditure = _numeric_column(valued, "capital_expenditure")
    market_cap = _numeric_column(valued, "market_cap")
    valued["fcf"] = operating_cash_flow - capital_expenditure
    valued["fcf_yield"] = np.where(
        market_cap > 0,
        valued["fcf"] / market_cap * 100.0,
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
    close_price = _numeric_column(valued, "close_price")
    eps_columns = sorted(column for column in valued.columns if column.startswith("eps_year_"))
    if not eps_columns:
        valued["normalized_eps"] = np.nan
    else:
        eps_history = valued[eps_columns].apply(pd.to_numeric, errors="coerce")
        valued["normalized_eps"] = eps_history.mean(axis=1)
        if "eps_year_1" in eps_history.columns:
            prior_year_columns = [column for column in eps_history.columns if column != "eps_year_1"]
            if prior_year_columns:
                prior_years_missing = eps_history[prior_year_columns].isna().all(axis=1)
                valued.loc[prior_years_missing, "normalized_eps"] = eps_history.loc[
                    prior_years_missing,
                    "eps_year_1",
                ]
    valued["normalized_value"] = valued["normalized_eps"] * defensive_pe_ratio
    valued["normalized_is_undervalued"] = close_price < valued["normalized_value"]
    valued["normalized_discount"] = np.where(
        valued["normalized_value"] > 0,
        (valued["normalized_value"] - close_price) / valued["normalized_value"] * 100.0,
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

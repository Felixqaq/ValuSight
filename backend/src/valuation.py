from __future__ import annotations

import numpy as np
import pandas as pd

DEFAULT_DEFENSIVE_PE_RATIO = 10.0
DEFAULT_FCF_YIELD_THRESHOLD = 8.0
FINANCIAL_SECTOR_CODE = "17"
ALTMAN_SAFE_THRESHOLD = 2.99
ALTMAN_DISTRESS_THRESHOLD = 1.81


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


def calculate_altman_z_score(frame: pd.DataFrame) -> pd.DataFrame:
    valued = frame.copy()
    current_assets = _numeric_column(valued, "current_assets")
    current_liabilities = _numeric_column(valued, "current_liabilities")
    total_assets = _numeric_column(valued, "total_assets")
    retained_earnings = _numeric_column(valued, "retained_earnings")
    ebit = _coalesce_columns(valued, "ebit", "operating_income")
    market_cap = _numeric_column(valued, "market_cap")
    total_liabilities = _numeric_column(valued, "total_liabilities")
    revenue = _numeric_column(valued, "revenue")
    working_capital = current_assets - current_liabilities

    is_financial_sector = (
        valued["sector"].astype("string").str.strip().eq(FINANCIAL_SECTOR_CODE)
        if "sector" in valued.columns
        else pd.Series(False, index=valued.index, dtype="bool")
    )
    valid_inputs = (
        (~is_financial_sector)
        & total_assets.gt(0)
        & total_liabilities.gt(0)
        & market_cap.gt(0)
        & working_capital.notna()
        & retained_earnings.notna()
        & ebit.notna()
        & revenue.notna()
    )

    valued["working_capital"] = working_capital
    valued["altman_z_score"] = np.nan
    valued.loc[valid_inputs, "altman_z_score"] = (
        1.2 * (working_capital.loc[valid_inputs] / total_assets.loc[valid_inputs])
        + 1.4 * (retained_earnings.loc[valid_inputs] / total_assets.loc[valid_inputs])
        + 3.3 * (ebit.loc[valid_inputs] / total_assets.loc[valid_inputs])
        + 0.6 * (market_cap.loc[valid_inputs] / total_liabilities.loc[valid_inputs])
        + 1.0 * (revenue.loc[valid_inputs] / total_assets.loc[valid_inputs])
    )
    valued["altman_zone"] = valued["altman_z_score"].apply(
        lambda value: (
            "安全區"
            if pd.notna(value) and value > ALTMAN_SAFE_THRESHOLD
            else "灰色區"
            if pd.notna(value) and value >= ALTMAN_DISTRESS_THRESHOLD
            else "危險區"
            if pd.notna(value)
            else None
        )
    )
    return valued


def calculate_eps_quality(frame: pd.DataFrame) -> pd.DataFrame:
    """Calculate multi-year EPS quality indicators from eps_year_* columns."""
    valued = frame.copy()
    eps_columns = sorted(column for column in valued.columns if column.startswith("eps_year_"))

    if not eps_columns:
        valued["eps_history_count"] = 0
        valued["eps_positive_years_5y"] = np.nan
        valued["eps_negative_years_5y"] = np.nan
        valued["eps_stability_pass"] = pd.Series(None, index=valued.index, dtype="object")
        return valued

    eps_history = valued[eps_columns].apply(pd.to_numeric, errors="coerce")
    valued["eps_history_count"] = eps_history.notna().sum(axis=1).astype(int)
    valued["eps_positive_years_5y"] = eps_history.gt(0).sum(axis=1)
    valued["eps_negative_years_5y"] = (eps_history.notna() & eps_history.le(0)).sum(axis=1)

    # Requires at least 4 years of data to evaluate the stability rule
    eps_stability_pass = pd.Series(None, index=valued.index, dtype="object")
    has_sufficient_history = valued["eps_history_count"] >= 4
    eps_stability_pass.loc[has_sufficient_history] = (
        valued.loc[has_sufficient_history, "eps_positive_years_5y"] >= 4
    )
    valued["eps_stability_pass"] = eps_stability_pass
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
    valued = calculate_altman_z_score(valued)
    valued = calculate_eps_quality(valued)
    valued["margin_of_safety"] = valued[["ncav_discount", "normalized_discount"]].max(axis=1, skipna=True)
    valued["margin_of_safety_label"] = valued["margin_of_safety"].apply(
        lambda value: f"{value:+.1f}% 安全邊際" if pd.notna(value) else "N/A"
    )
    return valued

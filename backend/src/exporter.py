from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

FINANCIAL_SECTOR_CODE = "17"
FINANCIAL_PB_RATIO_THRESHOLD = 1.5
FINANCIAL_PE_RATIO_THRESHOLD = 15.0


def _clean_number(value: Any, *, digits: int | None = None) -> float | int | None:
    if value is None or pd.isna(value):
        return None
    numeric = float(value)
    if digits is None:
        return numeric
    return round(numeric, digits)


def _format_market_cap(value: Any) -> str | None:
    cleaned = _clean_number(value)
    if cleaned is None:
        return None

    thresholds = (
        (1_000_000_000_000, "T"),
        (1_000_000_000, "B"),
        (1_000_000, "M"),
    )
    for threshold, suffix in thresholds:
        if cleaned >= threshold:
            return f"${cleaned / threshold:.1f}{suffix}"
    return f"${cleaned:,.0f}"


def _clean_text(value: Any) -> str | None:
    if value is None or pd.isna(value):
        return None
    text = str(value).strip()
    return text or None


def _clean_optional_bool(value: Any) -> bool | None:
    if value is None or pd.isna(value):
        return None
    return bool(value)


def _derive_stock_id(row: pd.Series) -> str | None:
    stock_id = _clean_text(row.get("stock_id"))
    if stock_id is not None:
        return stock_id

    ticker = _clean_text(row.get("ticker"))
    if ticker is None:
        return None

    return ticker.split(".", 1)[0]


def _is_financial_sector(row: pd.Series) -> bool:
    value = _clean_text(row.get("sector"))
    return value == FINANCIAL_SECTOR_CODE


def _financial_value_buffer(row: pd.Series) -> float | None:
    buffers: list[float] = []

    pb_ratio = _clean_number(row.get("pb_ratio"))
    if pb_ratio is not None:
        buffers.append((FINANCIAL_PB_RATIO_THRESHOLD - float(pb_ratio)) / FINANCIAL_PB_RATIO_THRESHOLD * 100.0)

    pe_ratio = _clean_number(row.get("pe_ratio"))
    if pe_ratio is not None:
        buffers.append((FINANCIAL_PE_RATIO_THRESHOLD - float(pe_ratio)) / FINANCIAL_PE_RATIO_THRESHOLD * 100.0)

    if not buffers:
        return None
    return float(min(buffers))


def _value_buffer(row: pd.Series) -> float | None:
    if _is_financial_sector(row):
        return _financial_value_buffer(row)
    return _clean_number(row.get("margin_of_safety"))


def build_price_history_map(
    price_history: pd.DataFrame,
    stocks: pd.DataFrame,
) -> dict[str, list[dict[str, float | str]]]:
    if price_history.empty or stocks.empty:
        return {}

    intrinsic_lookup = stocks.set_index("ticker")["normalized_value"].to_dict()
    history = price_history.copy()
    history["date"] = pd.to_datetime(history["date"]).dt.strftime("%Y-%m")
    history["intrinsic_value"] = history["ticker"].map(intrinsic_lookup)
    history = history.dropna(subset=["price"])
    grouped = history.groupby("ticker", sort=False)

    return {
        ticker: [
            {
                "date": row["date"],
                "price": round(float(row["price"]), 2),
                "intrinsic_value": round(float(row["intrinsic_value"]), 2)
                if pd.notna(row["intrinsic_value"])
                else None,
            }
            for _, row in group.iterrows()
        ]
        for ticker, group in grouped
    }


def build_market_confidence(frame: pd.DataFrame) -> dict[str, float | int]:
    qualified = frame[frame["qualified"]].copy()
    value_buffers = qualified.apply(_value_buffer, axis=1) if not qualified.empty else pd.Series(dtype="float64")
    fcf_yield = pd.to_numeric(qualified.get("fcf_yield"), errors="coerce") if "fcf_yield" in qualified.columns else pd.Series(dtype="float64")
    return {
        "avg_margin_of_safety": round(
            float(value_buffers.dropna().mean()) if value_buffers.notna().any() else 0.0,
            2,
        ),
        "deep_value_signal_count": int(len(qualified)),
        "avg_fcf_yield": round(
            float(fcf_yield.dropna().mean()) if fcf_yield.notna().any() else 0.0,
            2,
        ),
    }


def build_alpha_insight(frame: pd.DataFrame) -> dict[str, str]:
    qualified = frame[frame["qualified"]].copy()
    if qualified.empty:
        return {
            "title": "Alpha 機構洞察",
            "summary": "目前尚未出現同時符合估值條件與風險控制條件的標的。",
            "cta_label": "下載完整分析報告",
            "cta_url": "/reports/latest.pdf",
        }

    qualified["value_buffer"] = qualified.apply(_value_buffer, axis=1)
    sector_stats = (
        qualified.groupby("sector", dropna=False)
        .agg(candidate_count=("ticker", "count"), avg_value_buffer=("value_buffer", "mean"))
        .sort_values(["candidate_count", "avg_value_buffer"], ascending=[False, False])
    )
    top_sector = sector_stats.index[0]
    top_row = sector_stats.iloc[0]
    return {
        "title": "Alpha 機構洞察",
        "summary": (
            f"{top_sector} 板塊目前累積 {int(top_row['candidate_count'])} 檔通過篩選，"
            f"平均估值餘裕約 {float(top_row['avg_value_buffer']):.1f}%，"
            "顯示估值條件與風險控制同步改善。"
        ),
        "cta_label": "下載完整分析報告",
        "cta_url": "/reports/latest.pdf",
    }


def _serialize_stock_row(row: pd.Series) -> dict[str, Any]:
    stock_id = _derive_stock_id(row)
    shares_outstanding = _clean_number(row.get("shares_outstanding"))
    normalized_eps = _clean_number(row.get("normalized_eps"), digits=2)
    normalized_value = _clean_number(row.get("normalized_value"), digits=2)
    normalized_discount = _clean_number(row.get("normalized_discount"), digits=2)
    latest_eps = _clean_number(row.get("eps_year_1"), digits=2)
    pe_ratio = _clean_number(row.get("pe_ratio"), digits=2)
    pb_ratio = _clean_number(row.get("pb_ratio"), digits=2)
    dividend_yield = _clean_number(row.get("dividend_yield"), digits=2)
    altman_z_score = _clean_number(row.get("altman_z_score"), digits=2)
    current_assets = _clean_number(row.get("current_assets"))
    total_liabilities = _clean_number(row.get("total_liabilities"))
    ncav_per_share = _clean_number(row.get("ncav_per_share"), digits=2)
    market_cap = _clean_number(row.get("market_cap"))

    return {
        "stock_id": stock_id,
        "ticker": row["ticker"],
        "name": row["stock_name"],
        "sector": row["sector"],
        "exchange": row["exchange"],
        "close_price": _clean_number(row.get("close_price"), digits=2),
        "currency": "TWD",
        "market_cap": market_cap,
        "market_cap_display": _format_market_cap(row.get("market_cap")),
        "week52_high": _clean_number(row.get("week52_high"), digits=2),
        "week52_low": _clean_number(row.get("week52_low"), digits=2),
        "ncav_per_share": ncav_per_share,
        "fcf_yield": _clean_number(row.get("fcf_yield"), digits=2),
        "normalized_value": normalized_value,
        "margin_of_safety": _clean_number(row.get("margin_of_safety"), digits=2),
        "margin_of_safety_label": row.get("margin_of_safety_label"),
        "altman_z_score": altman_z_score,
        "altman_zone": _clean_text(row.get("altman_zone")),
        "is_contrarian": bool(_clean_optional_bool(row.get("is_contrarian"))),
        "contrarian_drop_pct": _clean_number(row.get("contrarian_drop_pct"), digits=2),
        "risk_tags": row.get("risk_tags") or [],
        "health_checks": row.get("health_checks") or [],
        "price_history": row.get("price_history") or [],
        "financial_statements": row.get("financial_statements"),
        "monthly_revenue": row.get("monthly_revenue") or [],
        "company_details": {
            "stock_id": stock_id,
            "full_name": row["stock_name"],
            "ticker": row["ticker"],
            "exchange": row["exchange"],
            "sector": row["sector"],
            "report_date": _clean_text(row.get("report_date")),
            "shares_outstanding": shares_outstanding,
            "market_cap": market_cap,
            "market_cap_display": _format_market_cap(row.get("market_cap")),
            "close_price": _clean_number(row.get("close_price"), digits=2),
            "week52_high": _clean_number(row.get("week52_high"), digits=2),
            "week52_low": _clean_number(row.get("week52_low"), digits=2),
            "pe_ratio": pe_ratio,
            "pb_ratio": pb_ratio,
            "dividend_yield": dividend_yield,
        },
        "valuation_details": {
            "normalized_formula": "常態化價值 = 常態化 EPS × 防禦性 PE",
            "normalized_eps_formula": "常態化 EPS = 近5年完整年度 EPS 平均（Q4優先）；若歷史不足則退化使用最新年度 EPS",
            "normalized_eps": normalized_eps,
            "latest_annualized_eps": latest_eps,
            "defensive_pe_ratio": 10.0,
            "normalized_value": normalized_value,
            "normalized_discount": normalized_discount,
            "pe_ratio": pe_ratio,
            "pb_ratio": pb_ratio,
            "dividend_yield": dividend_yield,
            "altman_z_score": altman_z_score,
            "altman_zone": _clean_text(row.get("altman_zone")),
            "ncav_formula": "NCAV 每股 = (流動資產 - 總負債) ÷ 流通在外股數",
            "current_assets": current_assets,
            "total_liabilities": total_liabilities,
            "shares_outstanding": shares_outstanding,
            "ncav_per_share": ncav_per_share,
            "fcf": _clean_number(row.get("fcf")),
            "fcf_yield": _clean_number(row.get("fcf_yield"), digits=2),
            "eps_year_1": _clean_number(row.get("eps_year_1"), digits=2),
            "eps_year_2": _clean_number(row.get("eps_year_2"), digits=2),
            "eps_year_3": _clean_number(row.get("eps_year_3"), digits=2),
            "eps_year_4": _clean_number(row.get("eps_year_4"), digits=2),
            "eps_year_5": _clean_number(row.get("eps_year_5"), digits=2),
            "eps_history_count": _clean_number(row.get("eps_history_count")),
            "eps_positive_years_5y": _clean_number(row.get("eps_positive_years_5y")),
            "eps_negative_years_5y": _clean_number(row.get("eps_negative_years_5y")),
            "eps_stability_pass": _clean_optional_bool(row.get("eps_stability_pass")),
        },
    }


def export_data(
    frame: pd.DataFrame,
    output_path: Path,
    *,
    featured_stock_id: str | None = None,
    market_indicators: dict[str, float | None] | None = None,
    updated_at: datetime | None = None,
) -> dict[str, Any]:
    market_indicators = market_indicators or {}
    qualified = frame[frame["qualified"]].sort_values("margin_of_safety", ascending=False).copy()
    timestamp = updated_at or datetime.now().astimezone()
    featured_payload = None
    if featured_stock_id is not None and "stock_id" in frame.columns:
        featured = frame[frame["stock_id"] == featured_stock_id]
        if not featured.empty:
            featured_payload = _serialize_stock_row(featured.iloc[0])

    payload = {
        "meta": {
            "updated_at": timestamp.isoformat(),
            "total_stocks_scanned": int(len(frame)),
            "total_qualified": int(len(qualified)),
            "taiex_index": _clean_number(market_indicators.get("taiex_index"), digits=2),
            "vix": _clean_number(market_indicators.get("vix"), digits=2),
        },
        "market_confidence": build_market_confidence(frame),
        "alpha_insight": build_alpha_insight(frame),
        "featured_stock": featured_payload,
        "stocks": [_serialize_stock_row(row) for _, row in qualified.iterrows()],
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False),
        encoding="utf-8",
    )
    return payload

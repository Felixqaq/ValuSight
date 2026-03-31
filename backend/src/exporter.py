from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd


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
    return {
        "avg_margin_of_safety": round(
            float(frame["margin_of_safety"].dropna().mean()) if frame["margin_of_safety"].notna().any() else 0.0,
            2,
        ),
        "deep_value_signal_count": int(frame["qualified"].sum()),
        "avg_fcf_yield": round(
            float(frame["fcf_yield"].dropna().mean()) if frame["fcf_yield"].notna().any() else 0.0,
            2,
        ),
    }


def build_alpha_insight(frame: pd.DataFrame) -> dict[str, str]:
    qualified = frame[frame["qualified"]].copy()
    if qualified.empty:
        return {
            "title": "Alpha 機構洞察",
            "summary": "目前尚未出現同時符合安全邊際與風險控制條件的標的。",
            "cta_label": "下載完整分析報告",
            "cta_url": "/reports/latest.pdf",
        }

    sector_stats = (
        qualified.groupby("sector", dropna=False)
        .agg(candidate_count=("ticker", "count"), avg_margin=("margin_of_safety", "mean"))
        .sort_values(["candidate_count", "avg_margin"], ascending=[False, False])
    )
    top_sector = sector_stats.index[0]
    top_row = sector_stats.iloc[0]
    return {
        "title": "Alpha 機構洞察",
        "summary": (
            f"{top_sector} 板塊目前累積 {int(top_row['candidate_count'])} 檔通過篩選，"
            f"平均安全邊際約 {float(top_row['avg_margin']):.1f}%，"
            "顯示股價與內在價值出現明顯背離。"
        ),
        "cta_label": "下載完整分析報告",
        "cta_url": "/reports/latest.pdf",
    }


def _serialize_stock_row(row: pd.Series) -> dict[str, Any]:
    return {
        "ticker": row["ticker"],
        "name": row["stock_name"],
        "sector": row["sector"],
        "exchange": row["exchange"],
        "close_price": _clean_number(row.get("close_price"), digits=2),
        "currency": "TWD",
        "market_cap": _clean_number(row.get("market_cap")),
        "market_cap_display": _format_market_cap(row.get("market_cap")),
        "week52_high": _clean_number(row.get("week52_high"), digits=2),
        "week52_low": _clean_number(row.get("week52_low"), digits=2),
        "ncav_per_share": _clean_number(row.get("ncav_per_share"), digits=2),
        "fcf_yield": _clean_number(row.get("fcf_yield"), digits=2),
        "normalized_value": _clean_number(row.get("normalized_value"), digits=2),
        "margin_of_safety": _clean_number(row.get("margin_of_safety"), digits=2),
        "margin_of_safety_label": row.get("margin_of_safety_label"),
        "is_contrarian": bool(row.get("is_contrarian")),
        "contrarian_drop_pct": _clean_number(row.get("contrarian_drop_pct"), digits=2),
        "risk_tags": row.get("risk_tags") or [],
        "health_checks": row.get("health_checks") or [],
        "price_history": row.get("price_history") or [],
    }


def export_data(
    frame: pd.DataFrame,
    output_path: Path,
    *,
    market_indicators: dict[str, float | None] | None = None,
    updated_at: datetime | None = None,
) -> dict[str, Any]:
    market_indicators = market_indicators or {}
    qualified = frame[frame["qualified"]].sort_values("margin_of_safety", ascending=False).copy()
    timestamp = updated_at or datetime.now().astimezone()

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
        "stocks": [_serialize_stock_row(row) for _, row in qualified.iterrows()],
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return payload

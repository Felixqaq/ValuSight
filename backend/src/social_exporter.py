"""Serialise the social trend snapshot into ``social.json``."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

from src.social_trends import ProductTrend

LOGGER = logging.getLogger(__name__)


def _load_screener_stocks(screener_path: Path | None) -> dict[str, dict[str, Any]]:
    if screener_path is None or not screener_path.exists():
        return {}

    try:
        payload = json.loads(screener_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        LOGGER.warning("Could not read screener snapshot %s: %s", screener_path, exc)
        return {}

    return {
        str(stock.get("stock_id")): stock
        for stock in payload.get("stocks", [])
        if stock.get("stock_id")
    }


def attach_screener_context(
    companies: Sequence[dict[str, Any]],
    screener_path: Path | None,
) -> None:
    """Mark which Taiwan supply-chain names already pass the value screener.

    This is what connects the social side of the product back to this project's
    core job: a hot global product is only actionable for a Taiwan investor if a
    listed supplier is also cheap.
    """
    qualified = _load_screener_stocks(screener_path)
    if not qualified:
        return

    for company in companies:
        for link in company.get("tw_supply_chain", []):
            stock = qualified.get(link["stock_id"])
            link["screener_qualified"] = stock is not None
            link["margin_of_safety"] = stock.get("margin_of_safety") if stock else None
            link["close_price"] = stock.get("close_price") if stock else None


def build_summary(
    trends: Sequence[ProductTrend],
    companies: Sequence[dict[str, Any]],
) -> dict[str, Any]:
    breakout_products = [trend for trend in trends if trend.is_breakout]
    buyable = [
        company
        for company in companies
        if company.get("verdict_tone") in {"positive", "accumulate"}
    ]

    if trends:
        top = trends[0]
        top_company = next(
            (company for company in companies if company["company"] == top.product.company),
            None,
        )
        verdict_text = top_company["verdict"] if top_company else "資料不足，暫不評價"
        headline = (
            f"社群當前討論度最高的產品是「{top.product.product}」"
            f"（熱度 {top.buzz_score:.1f}、{top.mentions} 則討論），"
            f"背後公司 {top.product.company} 的估值結論為「{verdict_text}」。"
        )
    else:
        headline = "本次快照沒有足夠的社群討論可供分析。"

    return {
        "headline": headline,
        "tracked_products": len(trends),
        "breakout_products": len(breakout_products),
        "companies_evaluated": len(companies),
        "buy_candidates": len(buyable),
        "top_breakouts": [trend.product.product for trend in breakout_products[:5]],
    }


def build_social_payload(
    trends: Sequence[ProductTrend],
    companies: Sequence[dict[str, Any]],
    collection_stats: dict[str, Any],
    *,
    catalog_version: str,
    hot_window_days: int,
    lookback_days: int,
    generated_at: datetime | None = None,
) -> dict[str, Any]:
    timestamp = generated_at or datetime.now(timezone.utc).astimezone()
    return {
        "meta": {
            "generated_at": timestamp.isoformat(),
            "catalog_version": catalog_version,
            "hot_window_days": hot_window_days,
            "lookback_days": lookback_days,
            "sources": sorted(collection_stats.get("per_source", {}).keys()),
            "posts_collected": collection_stats.get("posts_collected", 0),
            "posts_used": collection_stats.get("posts_used", 0),
            "news_posts_excluded": collection_stats.get("news_posts_excluded", 0),
            "per_source": collection_stats.get("per_source", {}),
        },
        "summary": build_summary(trends, companies),
        "trends": [trend.to_dict() for trend in trends],
        "companies": list(companies),
    }


def export_social_data(payload: dict[str, Any], output_path: Path) -> dict[str, Any]:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False),
        encoding="utf-8",
    )
    LOGGER.info("Wrote social snapshot to %s", output_path)
    return payload

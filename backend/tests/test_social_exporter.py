from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.product_catalog import ProductEntry, SupplyChainLink
from src.social_exporter import (
    attach_screener_context,
    build_social_payload,
    build_summary,
    export_social_data,
)
from src.social_sources import SocialPost
from src.social_trends import ProductTrend

GENERATED_AT = datetime(2026, 8, 27, 20, 0, tzinfo=timezone.utc)

STATS: dict[str, Any] = {
    "posts_collected": 400,
    "posts_after_dedupe": 380,
    "posts_used": 350,
    "news_posts_excluded": 30,
    "per_source": {"hackernews": 120, "reddit": 200, "ptt": 80},
    "lookback_days": 14,
}


def _trend(**overrides: Any) -> ProductTrend:
    product = ProductEntry(
        id="blackwell",
        product="NVIDIA 資料中心 GPU",
        category="AI 加速運算",
        company="NVIDIA Corporation",
        ticker="NVDA",
        exchange="NASDAQ",
        keywords=("blackwell",),
        tw_supply_chain=(
            SupplyChainLink(stock_id="2330", name="台積電", role="先進製程代工"),
            SupplyChainLink(stock_id="3231", name="緯創", role="伺服器組裝"),
        ),
    )
    trend = ProductTrend(product=product, mentions=12, hot_mentions=8, buzz_score=91.2, momentum=2.8)
    trend.is_breakout = True
    trend.communities = ["Hacker News", "r/LocalLLaMA"]
    trend.samples = [
        SocialPost(
            source="hackernews",
            community="Hacker News",
            title="Running Blackwell at home",
            body="",
            url=None,
            permalink="https://news.ycombinator.com/item?id=1",
            score=300,
            comment_count=120,
            created_at=GENERATED_AT,
        )
    ]
    for key, value in overrides.items():
        setattr(trend, key, value)
    return trend


def _company(**overrides: Any) -> dict[str, Any]:
    company: dict[str, Any] = {
        "company": "NVIDIA Corporation",
        "ticker": "NVDA",
        "verdict": "偏貴，不建議追高",
        "verdict_tone": "negative",
        "tw_supply_chain": [
            {"stock_id": "2330", "name": "台積電", "role": "先進製程代工"},
            {"stock_id": "3231", "name": "緯創", "role": "伺服器組裝"},
        ],
    }
    company.update(overrides)
    return company


def test_summary_headline_names_the_top_product_and_verdict() -> None:
    summary = build_summary([_trend()], [_company()])

    assert "NVIDIA 資料中心 GPU" in summary["headline"]
    assert "偏貴，不建議追高" in summary["headline"]
    assert summary["tracked_products"] == 1
    assert summary["breakout_products"] == 1
    assert summary["companies_evaluated"] == 1
    assert summary["buy_candidates"] == 0
    assert summary["top_breakouts"] == ["NVIDIA 資料中心 GPU"]


def test_summary_counts_buy_candidates() -> None:
    companies = [
        _company(verdict="值得買進", verdict_tone="positive"),
        _company(company="Valve", ticker=None, verdict_tone="unlisted"),
        _company(company="Acme", verdict_tone="accumulate"),
    ]

    assert build_summary([_trend()], companies)["buy_candidates"] == 2


def test_summary_handles_an_empty_snapshot() -> None:
    summary = build_summary([], [])

    assert "沒有足夠的社群討論" in summary["headline"]
    assert summary["tracked_products"] == 0


def test_attach_screener_context_marks_qualified_suppliers(tmp_path: Path) -> None:
    screener_path = tmp_path / "data.json"
    screener_path.write_text(
        json.dumps(
            {"stocks": [{"stock_id": "2330", "margin_of_safety": 12.5, "close_price": 900.0}]},
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    companies = [_company()]

    attach_screener_context(companies, screener_path)

    qualified, unqualified = companies[0]["tw_supply_chain"]
    assert qualified["screener_qualified"] is True
    assert qualified["margin_of_safety"] == 12.5
    assert qualified["close_price"] == 900.0
    assert unqualified["screener_qualified"] is False
    assert unqualified["margin_of_safety"] is None


def test_attach_screener_context_is_a_noop_without_a_snapshot(tmp_path: Path) -> None:
    companies = [_company()]

    attach_screener_context(companies, tmp_path / "missing.json")

    assert "screener_qualified" not in companies[0]["tw_supply_chain"][0]


def test_attach_screener_context_survives_corrupt_snapshot(tmp_path: Path) -> None:
    screener_path = tmp_path / "data.json"
    screener_path.write_text("{not json", encoding="utf-8")
    companies = [_company()]

    attach_screener_context(companies, screener_path)

    assert "screener_qualified" not in companies[0]["tw_supply_chain"][0]


def test_payload_carries_meta_trends_and_companies() -> None:
    payload = build_social_payload(
        [_trend()],
        [_company()],
        STATS,
        catalog_version="2026-08",
        hot_window_days=3,
        lookback_days=14,
        generated_at=GENERATED_AT,
    )

    assert payload["meta"]["catalog_version"] == "2026-08"
    assert payload["meta"]["sources"] == ["hackernews", "ptt", "reddit"]
    assert payload["meta"]["news_posts_excluded"] == 30
    assert payload["meta"]["hot_window_days"] == 3
    assert payload["trends"][0]["product"] == "NVIDIA 資料中心 GPU"
    assert payload["trends"][0]["sample_posts"][0]["source"] == "hackernews"
    assert payload["companies"][0]["ticker"] == "NVDA"


def test_export_social_data_writes_readable_json(tmp_path: Path) -> None:
    payload = build_social_payload(
        [_trend()],
        [_company()],
        STATS,
        catalog_version="2026-08",
        hot_window_days=3,
        lookback_days=14,
        generated_at=GENERATED_AT,
    )
    output_path = tmp_path / "nested" / "social.json"

    export_social_data(payload, output_path)

    written = json.loads(output_path.read_text(encoding="utf-8"))
    assert written["summary"]["headline"] == payload["summary"]["headline"]
    assert written["meta"]["generated_at"] == GENERATED_AT.isoformat()

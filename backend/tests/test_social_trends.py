from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from src.product_catalog import ProductCatalog, ProductEntry, SupplyChainLink
from src.social_sources import SocialPost
from src.social_trends import build_product_trends

NOW = datetime(2026, 8, 27, 12, 0, tzinfo=timezone.utc)

GPU = ProductEntry(
    id="gpu",
    product="NVIDIA GeForce RTX",
    category="消費級 GPU",
    company="NVIDIA Corporation",
    ticker="NVDA",
    exchange="NASDAQ",
    keywords=("rtx 5090",),
    tw_supply_chain=(SupplyChainLink(stock_id="2330", name="台積電", role="先進製程代工"),),
)
HANDHELD = ProductEntry(
    id="handheld",
    product="Steam Deck",
    category="掌上型遊戲機",
    company="Valve Corporation",
    ticker=None,
    exchange=None,
    keywords=("steam deck",),
)
CATALOG = ProductCatalog(version="test", products=(GPU, HANDHELD))


def _post(title: str, *, days_ago: float, score: int = 10, comments: int = 5, **overrides: Any) -> SocialPost:
    defaults: dict[str, Any] = {
        "source": "reddit",
        "community": "r/hardware",
        "title": title,
        "body": "",
        "url": None,
        "permalink": f"https://example.com/{title}",
        "score": score,
        "comment_count": comments,
        "created_at": NOW - timedelta(days=days_ago),
    }
    defaults.update(overrides)
    return SocialPost(**defaults)


def test_products_below_min_mentions_are_dropped() -> None:
    posts = [_post("RTX 5090 first impressions", days_ago=1)]

    trends = build_product_trends(posts, CATALOG, now=NOW, min_mentions=2)

    assert trends == []


def test_mentions_split_between_hot_and_baseline_windows() -> None:
    posts = [
        _post("RTX 5090 unboxing", days_ago=0.5),
        _post("RTX 5090 thermals", days_ago=1),
        _post("RTX 5090 vs last gen", days_ago=9),
    ]

    trend = build_product_trends(posts, CATALOG, now=NOW, hot_window_days=3, lookback_days=14)[0]

    assert trend.mentions == 3
    assert trend.hot_mentions == 2
    assert trend.baseline_mentions == 1
    assert trend.engagement == 60  # 3 posts x (10 + 2*5)


def test_posts_older_than_lookback_window_are_ignored() -> None:
    posts = [
        _post("RTX 5090 unboxing", days_ago=1),
        _post("RTX 5090 thermals", days_ago=2),
        _post("RTX 5090 ancient thread", days_ago=40),
    ]

    trend = build_product_trends(posts, CATALOG, now=NOW, lookback_days=14)[0]

    assert trend.mentions == 2


def test_sudden_spike_is_flagged_as_breakout() -> None:
    spike = [_post(f"RTX 5090 build {index}", days_ago=0.5) for index in range(6)]
    steady = [_post(f"Steam deck tip {index}", days_ago=index) for index in range(1, 13)]

    trends = {trend.product.id: trend for trend in build_product_trends(spike + steady, CATALOG, now=NOW)}

    assert trends["gpu"].is_breakout is True
    assert trends["gpu"].momentum > trends["handheld"].momentum
    assert trends["handheld"].is_breakout is False


def test_buzz_score_ranks_the_loudest_product_first() -> None:
    loud = [_post(f"RTX 5090 talk {index}", days_ago=1, score=200, comments=100) for index in range(5)]
    quiet = [_post(f"Steam deck talk {index}", days_ago=1, score=1, comments=1) for index in range(2)]

    trends = build_product_trends(loud + quiet, CATALOG, now=NOW)

    assert [trend.product.id for trend in trends] == ["gpu", "handheld"]
    assert trends[0].buzz_score > trends[1].buzz_score
    assert 0 <= trends[1].buzz_score <= 100


def test_trend_tracks_distinct_communities_and_sources() -> None:
    posts = [
        _post("RTX 5090 on linux", days_ago=1, source="hackernews", community="Hacker News"),
        _post("RTX 5090 drivers", days_ago=1, community="r/hardware"),
        _post("RTX 5090 開箱", days_ago=1, source="ptt", community="PTT/PC_Shopping"),
    ]

    trend = build_product_trends(posts, CATALOG, now=NOW)[0]

    assert trend.communities == ["Hacker News", "r/hardware", "PTT/PC_Shopping"]
    assert sorted(trend.sources) == ["hackernews", "ptt", "reddit"]


def test_samples_are_capped_and_sorted_by_engagement() -> None:
    posts = [
        _post("RTX 5090 low", days_ago=1, score=1, comments=0),
        _post("RTX 5090 high", days_ago=1, score=500, comments=200),
        _post("RTX 5090 mid", days_ago=1, score=50, comments=10),
        _post("RTX 5090 tiny", days_ago=1, score=2, comments=1),
    ]

    trend = build_product_trends(posts, CATALOG, now=NOW, max_samples=2)[0]

    assert [post.title for post in trend.samples] == ["RTX 5090 high", "RTX 5090 mid"]


def test_trend_serialisation_carries_company_and_supply_chain() -> None:
    posts = [_post("RTX 5090 build", days_ago=1), _post("RTX 5090 review", days_ago=2)]

    payload = build_product_trends(posts, CATALOG, now=NOW)[0].to_dict()

    assert payload["company"] == "NVIDIA Corporation"
    assert payload["ticker"] == "NVDA"
    assert payload["tw_supply_chain"] == [
        {"stock_id": "2330", "name": "台積電", "role": "先進製程代工"}
    ]
    assert len(payload["sample_posts"]) == 2
    assert payload["sample_posts"][0]["community"] == "r/hardware"


def test_body_text_is_searched_for_keywords() -> None:
    posts = [
        _post("New handheld thoughts", days_ago=1, body="finally replaced my laptop with a Steam Deck"),
        _post("Another handheld thread", days_ago=2, body="steam deck battery life is fine"),
    ]

    trends = build_product_trends(posts, CATALOG, now=NOW)

    assert [trend.product.id for trend in trends] == ["handheld"]

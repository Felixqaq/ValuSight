"""Turn raw community posts into ranked product buzz.

The scoring answers two questions the screener alone cannot:

1. *What is the community using right now?* — mention volume and engagement.
2. *What just went viral?* — momentum, i.e. how much louder the last few days
   are compared with the preceding baseline window.
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Iterable, Sequence

from src.product_catalog import ProductCatalog, ProductEntry
from src.social_sources import SocialPost

LOGGER = logging.getLogger(__name__)

DEFAULT_HOT_WINDOW_DAYS = 2
DEFAULT_LOOKBACK_DAYS = 7
DEFAULT_MIN_MENTIONS = 2
DEFAULT_MAX_SAMPLES = 3

MIN_BASELINE_RATE = 0.2  # posts/day floor so a cold baseline cannot divide by zero
MAX_MOMENTUM = 10.0
MOMENTUM_SCORE_CAP = 3.0
BREAKOUT_MOMENTUM = 2.0
BREAKOUT_MIN_HOT_MENTIONS = 3

MENTION_WEIGHT = 0.35
ENGAGEMENT_WEIGHT = 0.30
MOMENTUM_WEIGHT = 0.25
DIVERSITY_WEIGHT = 0.10


@dataclass
class ProductTrend:
    product: ProductEntry
    mentions: int = 0
    hot_mentions: int = 0
    baseline_mentions: int = 0
    engagement: int = 0
    hot_engagement: int = 0
    momentum: float = 0.0
    buzz_score: float = 0.0
    is_breakout: bool = False
    communities: list[str] = field(default_factory=list)
    sources: list[str] = field(default_factory=list)
    samples: list[SocialPost] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "product_id": self.product.id,
            "product": self.product.product,
            "category": self.product.category,
            "company": self.product.company,
            "ticker": self.product.ticker,
            "exchange": self.product.exchange,
            "mentions": self.mentions,
            "hot_mentions": self.hot_mentions,
            "baseline_mentions": self.baseline_mentions,
            "engagement": self.engagement,
            "hot_engagement": self.hot_engagement,
            "momentum": round(self.momentum, 2),
            "buzz_score": round(self.buzz_score, 1),
            "is_breakout": self.is_breakout,
            "communities": self.communities,
            "sources": self.sources,
            "tw_supply_chain": [link.to_dict() for link in self.product.tw_supply_chain],
            "sample_posts": [post.to_dict() for post in self.samples],
        }


def _window_bounds(
    now: datetime | None,
    hot_window_days: int,
    lookback_days: int,
) -> tuple[datetime, datetime, datetime]:
    reference = now or datetime.now(timezone.utc)
    hot_start = reference - timedelta(days=hot_window_days)
    baseline_start = reference - timedelta(days=lookback_days)
    return reference, hot_start, baseline_start


def _momentum(hot_mentions: int, baseline_mentions: int, hot_days: int, baseline_days: float) -> float:
    if hot_days <= 0:
        return 0.0
    hot_rate = hot_mentions / hot_days
    baseline_rate = baseline_mentions / baseline_days if baseline_days > 0 else 0.0
    return min(MAX_MOMENTUM, hot_rate / max(baseline_rate, MIN_BASELINE_RATE))


def _score_trends(trends: Sequence[ProductTrend]) -> None:
    """Assign 0-100 buzz scores, normalised against the loudest product."""
    if not trends:
        return

    max_hot_mentions = max(trend.hot_mentions for trend in trends) or 1
    max_hot_engagement = max(trend.hot_engagement for trend in trends)
    max_communities = max(len(trend.communities) for trend in trends) or 1
    engagement_ceiling = math.log1p(max_hot_engagement) or 1.0

    for trend in trends:
        mention_component = trend.hot_mentions / max_hot_mentions
        engagement_component = math.log1p(trend.hot_engagement) / engagement_ceiling
        momentum_component = min(trend.momentum, MOMENTUM_SCORE_CAP) / MOMENTUM_SCORE_CAP
        diversity_component = len(trend.communities) / max_communities

        trend.buzz_score = round(
            100.0
            * (
                MENTION_WEIGHT * mention_component
                + ENGAGEMENT_WEIGHT * engagement_component
                + MOMENTUM_WEIGHT * momentum_component
                + DIVERSITY_WEIGHT * diversity_component
            ),
            1,
        )
        trend.is_breakout = (
            trend.momentum >= BREAKOUT_MOMENTUM and trend.hot_mentions >= BREAKOUT_MIN_HOT_MENTIONS
        )


def build_product_trends(
    posts: Iterable[SocialPost],
    catalog: ProductCatalog,
    *,
    now: datetime | None = None,
    hot_window_days: int = DEFAULT_HOT_WINDOW_DAYS,
    lookback_days: int = DEFAULT_LOOKBACK_DAYS,
    min_mentions: int = DEFAULT_MIN_MENTIONS,
    max_samples: int = DEFAULT_MAX_SAMPLES,
) -> list[ProductTrend]:
    reference, hot_start, baseline_start = _window_bounds(now, hot_window_days, lookback_days)
    baseline_days = max(0.0, float(lookback_days - hot_window_days))

    trends: dict[str, ProductTrend] = {}
    matched_posts: dict[str, list[SocialPost]] = {}

    for post in posts:
        if post.created_at < baseline_start:
            continue
        for product, _keyword in catalog.match(post.title, post.body):
            trend = trends.setdefault(product.id, ProductTrend(product=product))
            trend.mentions += 1
            trend.engagement += post.engagement
            if post.community not in trend.communities:
                trend.communities.append(post.community)
            if post.source not in trend.sources:
                trend.sources.append(post.source)

            if post.created_at >= hot_start:
                trend.hot_mentions += 1
                trend.hot_engagement += post.engagement
            else:
                trend.baseline_mentions += 1

            matched_posts.setdefault(product.id, []).append(post)

    selected = [trend for trend in trends.values() if trend.mentions >= min_mentions]
    for trend in selected:
        trend.momentum = _momentum(
            trend.hot_mentions,
            trend.baseline_mentions,
            hot_window_days,
            baseline_days,
        )
        trend.samples = sorted(
            matched_posts.get(trend.product.id, []),
            key=lambda post: (post.engagement, post.created_at),
            reverse=True,
        )[:max_samples]

    _score_trends(selected)
    selected.sort(key=lambda trend: (trend.buzz_score, trend.mentions), reverse=True)

    LOGGER.info(
        "Built %s product trends from %s tracked products (reference=%s)",
        len(selected),
        len(catalog),
        reference.isoformat(),
    )
    return selected

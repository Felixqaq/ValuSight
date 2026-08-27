"""Entry point for the social trend pipeline.

    uv run python -m src.social_main --output output/social.json

Collects community chatter (never news), maps it to products, resolves the
company behind each product and grades whether that company is worth buying.
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

from src.product_catalog import load_product_catalog
from src.social_exporter import attach_screener_context, build_social_payload, export_social_data
from src.social_sources import DEFAULT_LOOKBACK_DAYS, collect_social_posts
from src.social_trends import (
    DEFAULT_HOT_WINDOW_DAYS,
    DEFAULT_MIN_MENTIONS,
    build_product_trends,
)
from src.social_valuation import build_company_verdicts

LOGGER = logging.getLogger(__name__)

BACKEND_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT_PATH = BACKEND_ROOT / "output" / "social.json"
DEFAULT_SCREENER_PATH = BACKEND_ROOT / "output" / "data.json"
DEFAULT_MAX_PRODUCTS = 30


def run_social_pipeline(
    *,
    output_path: Path = DEFAULT_OUTPUT_PATH,
    lookback_days: int = DEFAULT_LOOKBACK_DAYS,
    hot_window_days: int = DEFAULT_HOT_WINDOW_DAYS,
    min_mentions: int = DEFAULT_MIN_MENTIONS,
    max_products: int = DEFAULT_MAX_PRODUCTS,
    screener_path: Path | None = DEFAULT_SCREENER_PATH,
    skip_valuation: bool = False,
    catalog_path: Path | None = None,
) -> dict[str, Any]:
    catalog = load_product_catalog(catalog_path)
    posts, stats = collect_social_posts(days=lookback_days)

    trends = build_product_trends(
        posts,
        catalog,
        hot_window_days=hot_window_days,
        lookback_days=lookback_days,
        min_mentions=min_mentions,
    )[:max_products]

    companies: list[dict[str, Any]] = []
    if not skip_valuation:
        companies = build_company_verdicts(trends)
        attach_screener_context(companies, screener_path)

    payload = build_social_payload(
        trends,
        companies,
        stats,
        catalog_version=catalog.version,
        hot_window_days=hot_window_days,
        lookback_days=lookback_days,
    )
    return export_social_data(payload, output_path)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run the ValuSight social trend pipeline.")
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_PATH,
        help="Where to write the generated social.json file.",
    )
    parser.add_argument(
        "--lookback-days",
        type=int,
        default=DEFAULT_LOOKBACK_DAYS,
        help="How many days of community posts to collect.",
    )
    parser.add_argument(
        "--hot-window-days",
        type=int,
        default=DEFAULT_HOT_WINDOW_DAYS,
        help="Recent window used to measure what is going viral right now.",
    )
    parser.add_argument(
        "--min-mentions",
        type=int,
        default=DEFAULT_MIN_MENTIONS,
        help="Minimum mentions before a product enters the ranking.",
    )
    parser.add_argument(
        "--max-products",
        type=int,
        default=DEFAULT_MAX_PRODUCTS,
        help="Cap on how many ranked products are exported.",
    )
    parser.add_argument(
        "--screener-path",
        type=Path,
        default=DEFAULT_SCREENER_PATH,
        help="Screener snapshot used to flag qualified Taiwan supply-chain names.",
    )
    parser.add_argument(
        "--skip-valuation",
        action="store_true",
        help="Only collect buzz; skip the fundamentals fetch and buy/hold verdicts.",
    )
    return parser


def main() -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    args = build_parser().parse_args()

    try:
        payload = run_social_pipeline(
            output_path=args.output,
            lookback_days=args.lookback_days,
            hot_window_days=args.hot_window_days,
            min_mentions=args.min_mentions,
            max_products=args.max_products,
            screener_path=args.screener_path,
            skip_valuation=args.skip_valuation,
        )
    except Exception as exc:  # noqa: BLE001
        LOGGER.exception("Social pipeline failed; previous social.json remains untouched: %s", exc)
        return 1

    LOGGER.info(
        "Generated %s with %s trending products and %s company verdicts.",
        args.output,
        len(payload["trends"]),
        len(payload["companies"]),
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

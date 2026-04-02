from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

from src.data_fetcher import (
    fetch_financials,
    fetch_market_indicators,
    fetch_price_history,
    fetch_prices,
    fetch_stock_universe,
    fetch_valuation_metrics,
)
from src.exporter import build_price_history_map, export_data
from src.screener import screen_stocks
from src.valuation import apply_valuation_models

LOGGER = logging.getLogger(__name__)
DEFAULT_OUTPUT_PATH = Path(__file__).resolve().parent.parent / "output" / "data.json"


def run_pipeline(
    *,
    limit: int | None = None,
    output_path: Path = DEFAULT_OUTPUT_PATH,
    stock_id: str | None = None,
    featured_stock_id: str | None = None,
) -> dict[str, Any]:
    stock_universe = fetch_stock_universe()
    if stock_id is not None:
        stock_universe = stock_universe[stock_universe["stock_id"] == stock_id].reset_index(drop=True)
    if limit is not None:
        stock_universe = stock_universe.head(limit).reset_index(drop=True)

    price_frame = fetch_prices(stock_universe)
    active_featured_stock_id = featured_stock_id or stock_id
    financial_frame = fetch_financials(stock_universe, pilot_stock_id=active_featured_stock_id)
    valuation_metrics_frame = fetch_valuation_metrics()
    history_frame = fetch_price_history(stock_universe)

    merged = price_frame.merge(financial_frame, on="stock_id", how="left")
    merged = merged.merge(valuation_metrics_frame, on="stock_id", how="left")
    valued = apply_valuation_models(merged)
    screened = screen_stocks(valued)

    price_history_map = build_price_history_map(history_frame, screened)
    screened["price_history"] = screened["ticker"].map(price_history_map).apply(
        lambda value: value if isinstance(value, list) else []
    )

    market_indicators = fetch_market_indicators()
    return export_data(
        screened,
        output_path,
        market_indicators=market_indicators,
        featured_stock_id=active_featured_stock_id,
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run the ValuSight backend data pipeline.")
    parser.add_argument("--limit", type=int, default=None, help="Only process the first N stocks.")
    parser.add_argument(
        "--stock-id",
        type=str,
        default=None,
        help="Only process a single stock by stock_id (for pilot verification).",
    )
    parser.add_argument(
        "--featured-stock-id",
        type=str,
        default=None,
        help="Emit a featured stock payload even if that stock is not qualified.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_PATH,
        help="Where to write the generated data.json file.",
    )
    return parser


def main() -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    args = build_parser().parse_args()

    try:
        payload = run_pipeline(
            limit=args.limit,
            output_path=args.output,
            stock_id=args.stock_id,
            featured_stock_id=args.featured_stock_id,
        )
    except Exception as exc:  # noqa: BLE001
        LOGGER.exception("Pipeline failed; previous data.json remains untouched: %s", exc)
        return 1

    LOGGER.info(
        "Generated %s with %s qualified stocks.",
        args.output,
        payload["meta"]["total_qualified"],
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

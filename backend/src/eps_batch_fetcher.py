"""
Fetch yfinance EPS history for all stocks in 4 batches (~490 stocks each).
Results are cached to data/eps_history_cache.json for use by the main pipeline.

Usage:
  python -m src.eps_batch_fetcher --batch 0   # stocks 0–489   (run at 0:00)
  python -m src.eps_batch_fetcher --batch 1   # stocks 490–979 (run at 1:00)
  python -m src.eps_batch_fetcher --batch 2   # stocks 980–1469(run at 2:00)
  python -m src.eps_batch_fetcher --batch 3   # stocks 1470+   (run at 3:00)
  python -m src.eps_batch_fetcher --all       # run all 4 batches with 1hr sleep between

GitHub Actions cron (UTC+8 → UTC):
  0 16 * * *  batch 0  (00:00 Taipei)
  0 17 * * *  batch 1  (01:00 Taipei)
  0 18 * * *  batch 2  (02:00 Taipei)
  0 19 * * *  batch 3  (03:00 Taipei)
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

from src.data_fetcher import (
    DEFAULT_FINANCIAL_HISTORY_YEARS,
    _build_eps_history_slots,
    _fetch_yfinance_eps_history_frame,
    _select_best_income_record_per_year,
    fetch_stock_universe,
)

LOGGER = logging.getLogger(__name__)
CACHE_PATH = Path(__file__).resolve().parent.parent / "data" / "eps_history_cache.json"
BATCH_SIZE = 490


def load_cache() -> dict:
    if CACHE_PATH.exists():
        with open(CACHE_PATH) as f:
            return json.load(f)
    return {}


def save_cache(cache: dict) -> None:
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(CACHE_PATH, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False, indent=2)


def fetch_batch_eps(stock_ids: list[str], market_type_lookup: dict[str, str]) -> dict:
    all_frames: list[pd.DataFrame] = []

    for stock_id in stock_ids:
        try:
            market_type = market_type_lookup.get(stock_id)
            hist = _fetch_yfinance_eps_history_frame(stock_id, market_type)
            if not hist.empty:
                all_frames.append(hist)
                LOGGER.debug("%s: %d 年資料", stock_id, len(hist))
            else:
                LOGGER.debug("%s: 無資料", stock_id)
        except Exception as exc:  # noqa: BLE001
            LOGGER.warning("EPS history failed for %s: %s", stock_id, exc)

    if not all_frames:
        return {}

    income_all = pd.concat(all_frames, ignore_index=True)
    income_by_year = _select_best_income_record_per_year(income_all)
    eps_slots = _build_eps_history_slots(
        income_by_year, history_years=DEFAULT_FINANCIAL_HISTORY_YEARS
    )

    today = pd.Timestamp.now().strftime("%Y-%m-%d")
    result: dict = {}
    for _, row in eps_slots.iterrows():
        sid = str(row["stock_id"])
        result[sid] = {
            col: (None if pd.isna(row[col]) else float(row[col]))
            for col in eps_slots.columns
            if col != "stock_id"
        }
        result[sid]["fetched_at"] = today
    return result


def run_batch(batch_num: int, stock_ids: list[str], market_type_lookup: dict[str, str]) -> None:
    LOGGER.info("Batch %d: 開始處理 %d 支股票", batch_num, len(stock_ids))
    batch_result = fetch_batch_eps(stock_ids, market_type_lookup)

    cache = load_cache()
    cache.update(batch_result)
    save_cache(cache)

    LOGGER.info("Batch %d 完成：新增/更新 %d 支，Cache 共 %d 支", batch_num, len(batch_result), len(cache))


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s: %(message)s",
    )
    parser = argparse.ArgumentParser(description="yfinance EPS 歷史批次抓取")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--batch", type=int, choices=[0, 1, 2, 3], help="批次編號 (0–3)")
    group.add_argument("--all", action="store_true", help="依序執行全部 4 批，每批間隔 1 小時")
    args = parser.parse_args()

    universe = fetch_stock_universe()
    all_stock_ids = universe["stock_id"].dropna().tolist()
    if not all_stock_ids:
        LOGGER.error("股票清單為空（fetch_stock_universe 失敗或返回空結果），中止執行")
        sys.exit(1)

    market_type_lookup = (
        universe.set_index("stock_id")["market_type"].to_dict()
        if "market_type" in universe.columns else {}
    )
    batches = [all_stock_ids[i : i + BATCH_SIZE] for i in range(0, len(all_stock_ids), BATCH_SIZE)]
    LOGGER.info("全市場 %d 支股票，分 %d 批", len(all_stock_ids), len(batches))

    if args.all:
        for i, batch in enumerate(batches):
            run_batch(i, batch, market_type_lookup)
            if i < len(batches) - 1:
                LOGGER.info("等待 1 小時後執行下一批...")
                time.sleep(3600)
    else:
        if args.batch < len(batches):
            run_batch(args.batch, batches[args.batch], market_type_lookup)
        else:
            LOGGER.error("批次 %d 超出範圍（共 %d 批），中止執行", args.batch, len(batches))
            sys.exit(1)

    if not CACHE_PATH.exists():
        save_cache(load_cache())


if __name__ == "__main__":
    main()

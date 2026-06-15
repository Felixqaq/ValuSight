"""
Fetch yfinance EPS history for all stocks in 4 batches (stock universe divided evenly).
Results are cached to data/eps_history_cache.json for use by the main pipeline.

Usage:
  python -m src.eps_batch_fetcher --batch 0   # 1st quarter of stocks  (run at 0:00)
  python -m src.eps_batch_fetcher --batch 1   # 2nd quarter of stocks  (run at 1:00)
  python -m src.eps_batch_fetcher --batch 2   # 3rd quarter of stocks  (run at 2:00)
  python -m src.eps_batch_fetcher --batch 3   # 4th quarter of stocks  (run at 3:00)
  python -m src.eps_batch_fetcher --all       # run all 4 batches with 1hr sleep between

GitHub Actions cron (UTC+8 → UTC):
  0 16 * * *  batch 0  (00:00 Taipei)
  0 17 * * *  batch 1  (01:00 Taipei)
  0 18 * * *  batch 2  (02:00 Taipei)
  0 19 * * *  batch 3  (03:00 Taipei)

NUM_BATCHES must match the number of cron schedules in eps-batch-fetcher.yml.
The universe is always split into exactly NUM_BATCHES chunks so a transient TWSE
API failure that returns fewer stocks never causes a valid batch index to be
out of range.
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
    _fetch_finmind_eps_history_frame,
    _fetch_yfinance_eps_history_frame,
    _select_best_income_record_per_year,
    fetch_stock_universe,
)

LOGGER = logging.getLogger(__name__)
CACHE_PATH = Path(__file__).resolve().parent.parent / "data" / "eps_history_cache.json"
NUM_BATCHES = 4  # must match number of cron schedules in eps-batch-fetcher.yml


def _split_universe(all_stock_ids: list[str], n: int) -> list[list[str]]:
    """Split stock list into exactly n batches, distributing remainder evenly."""
    k, rem = divmod(len(all_stock_ids), n)
    result, start = [], 0
    for i in range(n):
        end = start + k + (1 if i < rem else 0)
        result.append(all_stock_ids[start:end])
        start = end
    return result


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
    yf_count = 0
    finmind_count = 0

    for stock_id in stock_ids:
        try:
            market_type = market_type_lookup.get(stock_id)
            hist = _fetch_yfinance_eps_history_frame(stock_id, market_type)
            if not hist.empty:
                all_frames.append(hist)
                yf_count += 1
            else:
                finmind_hist = _fetch_finmind_eps_history_frame(stock_id)
                if not finmind_hist.empty:
                    all_frames.append(finmind_hist)
                    finmind_count += 1
                else:
                    LOGGER.debug("%s: 無資料（yfinance & FinMind 均無回應）", stock_id)
        except Exception as exc:  # noqa: BLE001
            LOGGER.warning("EPS history failed for %s: %s", stock_id, exc)

    LOGGER.info(
        "EPS 資料收集完成：yfinance %d + FinMind fallback %d = 共 %d / %d 支有資料",
        yf_count,
        finmind_count,
        len(all_frames),
        len(stock_ids),
    )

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

    if not batch_result and stock_ids:
        LOGGER.error(
            "Batch %d: 所有 %d 支股票均無 EPS 資料（yfinance 與 FinMind 均失敗），"
            "可能為 API 速率限制或服務中斷",
            batch_num,
            len(stock_ids),
        )
        sys.exit(1)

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
        LOGGER.error("無法取得股票清單（TWSE / TPEX API 均失敗），請確認網路連線與 API 狀態")
        sys.exit(1)

    market_type_lookup = (
        universe.set_index("stock_id")["market_type"].to_dict()
        if "market_type" in universe.columns else {}
    )
    batches = _split_universe(all_stock_ids, NUM_BATCHES)
    LOGGER.info("全市場 %d 支股票，分 %d 批", len(all_stock_ids), len(batches))

    if args.all:
        for i, batch in enumerate(batches):
            if not batch:
                LOGGER.info("Batch %d: 空批次，略過", i)
                continue
            run_batch(i, batch, market_type_lookup)
            if i < len(batches) - 1:
                LOGGER.info("等待 1 小時後執行下一批...")
                time.sleep(3600)
    else:
        batch_stocks = batches[args.batch]
        if not batch_stocks:
            LOGGER.warning(
                "Batch %d: 空批次（股票總數 %d 不足 %d 批平均分配），略過",
                args.batch, len(all_stock_ids), NUM_BATCHES,
            )
        else:
            run_batch(args.batch, batch_stocks, market_type_lookup)

    if not CACHE_PATH.exists():
        save_cache(load_cache())


if __name__ == "__main__":
    main()

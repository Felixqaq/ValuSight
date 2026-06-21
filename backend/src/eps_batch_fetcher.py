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
    _fetch_finmind_eps_history_frame,
    _fetch_yfinance_eps_history_frame,
    _select_best_income_record_per_year,
    fetch_stock_universe,
)

LOGGER = logging.getLogger(__name__)
CACHE_PATH = Path(__file__).resolve().parent.parent / "data" / "eps_history_cache.json"
BATCH_SIZE = 490
# Below this, TWSE or TPEX most likely failed to load and fetch_stock_universe()
# silently dropped that exchange (see data_fetcher.fetch_stock_universe).
MIN_EXPECTED_STOCKS = BATCH_SIZE * 3
UNIVERSE_RETRY_DELAYS_SECONDS: tuple[float, ...] = (30.0, 60.0)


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


def fetch_full_universe() -> pd.DataFrame:
    """Fetch the stock universe, retrying if TWSE or TPEX appears to have failed.

    A transient OpenAPI hiccup on one exchange makes fetch_stock_universe() return
    a partial universe (e.g. TPEX-only), which shrinks the batch count and causes
    later cron-scheduled batch indices to look "non-existent". Retrying with a
    longer backoff than the per-request retries gives the upstream API more time
    to recover before we commit to a (possibly too-small) batch split.
    """
    universe = fetch_stock_universe()
    for attempt, delay in enumerate(UNIVERSE_RETRY_DELAYS_SECONDS, start=1):
        if len(universe) >= MIN_EXPECTED_STOCKS:
            break
        LOGGER.warning(
            "股票清單僅 %d 支（預期 ≥ %d），可能是 TWSE/TPEX 其中一端暫時失敗，%.0f 秒後重試 (%d/%d)",
            len(universe),
            MIN_EXPECTED_STOCKS,
            delay,
            attempt,
            len(UNIVERSE_RETRY_DELAYS_SECONDS),
        )
        time.sleep(delay)
        universe = fetch_stock_universe()
    return universe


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

    universe = fetch_full_universe()
    all_stock_ids = universe["stock_id"].dropna().tolist()
    if not all_stock_ids:
        LOGGER.error("無法取得股票清單（TWSE / TPEX API 均失敗），請確認網路連線與 API 狀態")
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
            LOGGER.error("批次 %d 不存在（共 %d 批），請確認股票數量是否符合預期", args.batch, len(batches))
            sys.exit(1)

    if not CACHE_PATH.exists():
        save_cache(load_cache())


if __name__ == "__main__":
    main()

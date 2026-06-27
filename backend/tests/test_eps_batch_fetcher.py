from __future__ import annotations

from src.eps_batch_fetcher import BATCH_COUNT, split_into_batches


def test_split_into_batches_always_yields_four_batches_for_full_market() -> None:
    stock_ids = [str(i) for i in range(1974)]

    batches = split_into_batches(stock_ids)

    assert len(batches) == BATCH_COUNT
    assert sum(len(batch) for batch in batches) == len(stock_ids)


def test_split_into_batches_keeps_batch_index_2_valid_when_universe_is_degraded() -> None:
    # Mirrors the 2026-06-27 incident: TWSE failed, leaving only the 891
    # TPEX-sourced stocks. A fixed batch size of 490 produced only 2 batches,
    # so the cron-scheduled "--batch 2" crashed with an out-of-range error.
    stock_ids = [str(i) for i in range(891)]

    batches = split_into_batches(stock_ids)

    assert len(batches) == BATCH_COUNT
    assert 2 < len(batches)


def test_split_into_batches_empty_input_returns_no_batches() -> None:
    assert split_into_batches([]) == []

from __future__ import annotations

import pandas as pd

from src.data_fetcher import _retry_call, fetch_stock_universe


def test_retry_call_retries_until_success(monkeypatch) -> None:
    attempts = {"count": 0}
    monkeypatch.setattr("src.data_fetcher.time.sleep", lambda _: None)

    def flaky_operation() -> str:
        attempts["count"] += 1
        if attempts["count"] < 3:
            raise RuntimeError("temporary failure")
        return "ok"

    result = _retry_call(flaky_operation, operation_name="flaky")

    assert result == "ok"
    assert attempts["count"] == 3


def test_fetch_stock_universe_filters_out_etfs_and_warrants(monkeypatch) -> None:
    stock_info = pd.DataFrame(
        [
            {
                "stock_id": "1101",
                "stock_name": "台泥",
                "type": "twse",
                "industry_category": "水泥工業",
            },
            {
                "stock_id": "0050",
                "stock_name": "元大台灣50",
                "type": "twse",
                "industry_category": "ETF",
            },
            {
                "stock_id": "020004",
                "stock_name": "權證示例",
                "type": "twse",
                "industry_category": "其他",
            },
            {
                "stock_id": "6488",
                "stock_name": "環球晶",
                "type": "tpex",
                "industry_category": "半導體業",
            },
        ]
    )
    monkeypatch.setattr("src.data_fetcher._fetch_finmind_dataset", lambda *args, **kwargs: stock_info)

    universe = fetch_stock_universe()

    assert universe["stock_id"].tolist() == ["1101", "6488"]
    assert universe["ticker"].tolist() == ["1101.TW", "6488.TWO"]
    assert universe["exchange"].tolist() == ["TWSE", "TPEX"]
    assert universe["sector"].tolist() == ["水泥工業", "半導體業"]


def test_fetch_stock_universe_uses_env_token_when_not_explicitly_provided(monkeypatch) -> None:
    stock_info = pd.DataFrame(
        [
            {
                "stock_id": "1101",
                "stock_name": "台泥",
                "type": "twse",
                "industry_category": "水泥工業",
            }
        ]
    )
    captured: dict[str, object] = {}

    def fake_fetch(dataset: str, *, token: str | None = None, session=None, **kwargs) -> pd.DataFrame:
        captured["dataset"] = dataset
        captured["token"] = token
        captured["session"] = session
        captured["kwargs"] = kwargs
        return stock_info

    monkeypatch.setenv("FINMIND_TOKEN", "test-token")
    monkeypatch.setattr("src.data_fetcher._fetch_finmind_dataset", fake_fetch)

    universe = fetch_stock_universe()

    assert universe["stock_id"].tolist() == ["1101"]
    assert captured["dataset"] == "TaiwanStockInfo"
    assert captured["token"] == "test-token"

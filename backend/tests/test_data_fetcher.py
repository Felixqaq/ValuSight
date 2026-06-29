from __future__ import annotations

import json

import pandas as pd
import pytest

from src.data_fetcher import (
    _limit_frame_to_latest_dates,
    _retry_call,
    fetch_financials,
    fetch_price_history,
    fetch_stock_universe,
    fetch_valuation_metrics,
)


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


def test_fetch_stock_universe_merges_official_sources_and_filters_non_common_stocks(
    monkeypatch, tmp_path
) -> None:
    monkeypatch.setattr(
        "src.data_fetcher.STOCK_UNIVERSE_CACHE_PATH", tmp_path / "stock_universe_cache.json"
    )
    datasets = {
        "/opendata/t187ap03_L": pd.DataFrame(
            [
                {
                    "公司代號": "1101",
                    "公司名稱": "台泥",
                    "產業別": "水泥工業",
                    "已發行普通股數或TDR原股發行股數": "1,000",
                },
                {
                    "公司代號": "0050",
                    "公司名稱": "元大台灣50",
                    "產業別": "ETF",
                    "已發行普通股數或TDR原股發行股數": "2,000",
                },
            ]
        ),
        "/mopsfin_t187ap03_O": pd.DataFrame(
            [
                {
                    "SecuritiesCompanyCode": "6488",
                    "CompanyName": "環球晶",
                    "SecuritiesIndustryCode": "半導體業",
                    "IssueShares": "2,000",
                },
                {
                    "SecuritiesCompanyCode": "020004",
                    "CompanyName": "權證示例",
                    "SecuritiesIndustryCode": "其他",
                    "IssueShares": "3,000",
                },
            ]
        ),
    }

    monkeypatch.setattr(
        "src.data_fetcher._fetch_openapi_dataset",
        lambda base_url, path, session=None: datasets[path],
    )

    universe = fetch_stock_universe()

    assert universe["stock_id"].tolist() == ["1101", "6488"]
    assert universe["ticker"].tolist() == ["1101.TW", "6488.TWO"]
    assert universe["exchange"].tolist() == ["TWSE", "TPEX"]
    assert universe["sector"].tolist() == ["水泥工業", "半導體業"]
    assert universe["shares_issued"].tolist() == [1000, 2000]


def test_fetch_stock_universe_falls_back_to_cache_when_a_source_fails(
    monkeypatch, tmp_path
) -> None:
    cache_path = tmp_path / "stock_universe_cache.json"
    cache_path.write_text(
        json.dumps(
            [
                {
                    "stock_id": "6488",
                    "stock_name": "環球晶",
                    "sector": "半導體業",
                    "market_type": "tpex",
                    "exchange": "TPEX",
                    "ticker": "6488.TWO",
                    "shares_issued": 2000,
                }
            ]
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr("src.data_fetcher.STOCK_UNIVERSE_CACHE_PATH", cache_path)

    twse_dataset = pd.DataFrame(
        [
            {
                "公司代號": "1101",
                "公司名稱": "台泥",
                "產業別": "水泥工業",
                "已發行普通股數或TDR原股發行股數": "1,000",
            }
        ]
    )

    def fake_fetch(base_url: str, path: str, session=None):
        if path == "/opendata/t187ap03_L":
            return twse_dataset
        raise RuntimeError("520 Server Error")

    monkeypatch.setattr("src.data_fetcher._fetch_openapi_dataset", fake_fetch)

    universe = fetch_stock_universe()

    assert universe["stock_id"].tolist() == ["1101", "6488"]
    assert universe["exchange"].tolist() == ["TWSE", "TPEX"]

    saved_cache = json.loads(cache_path.read_text(encoding="utf-8"))
    assert {row["stock_id"] for row in saved_cache} == {"1101", "6488"}


def test_fetch_financials_normalizes_liability_columns_and_annualizes_eps(monkeypatch) -> None:
    universe = pd.DataFrame(
        [
            {"stock_id": "1101", "shares_issued": 1000},
            {"stock_id": "2882", "shares_issued": 2000},
            {"stock_id": "6488", "shares_issued": 3000},
        ]
    )
    datasets = {
        "/opendata/t187ap07_L_ci": pd.DataFrame(
            [
                {
                    "公司代號": "1101",
                    "出表日期": "2024-12-31",
                    "流動資產": "1,500",
                    "流動負債": "500",
                    "資產總額": "1,900",
                    "負債總額": "400",
                    "保留盈餘": "250",
                    "歸屬於母公司業主之權益合計": "600",
                }
            ]
        ),
        "/opendata/t187ap07_L_basi": pd.DataFrame(
            [
                {
                    "公司代號": "2882",
                    "出表日期": "2024-06-30",
                    "資產總額": "10,000",
                    "負債總額": "6,000",
                    "保留盈餘": "800",
                    "歸屬於母公司業主之權益合計": "4,000",
                }
            ]
        ),
        "/mopsfin_t187ap07_O_ci": pd.DataFrame(
            [
                {
                    "SecuritiesCompanyCode": "6488",
                    "Date": "2024/09/30",
                    "流動資產": "800",
                    "流動負債": "200",
                    "資產總計": "1,050",
                    "負債總計": "250",
                    "保留盈餘": "300",
                    "歸屬於母公司業主之權益合計": "550",
                }
            ]
        ),
        "/opendata/t187ap06_L_ci": pd.DataFrame(
            [
                {
                    "公司代號": "1101",
                    "出表日期": "2024-12-31",
                    "季別": "4",
                    "營業收入": "2,000",
                    "營業利益（損失）": "300",
                    "基本每股盈餘（元）": "8.0",
                }
            ]
        ),
        "/opendata/t187ap06_L_basi": pd.DataFrame(
            [
                {
                    "公司代號": "2882",
                    "出表日期": "2024-06-30",
                    "季別": "2",
                    "營業收入": "1,500",
                    "基本每股盈餘（元）": "1.5",
                }
            ]
        ),
        "/mopsfin_t187ap06_O_ci": pd.DataFrame(
            [
                {
                    "SecuritiesCompanyCode": "6488",
                    "Date": "2024/09/30",
                    "Season": "3",
                    "營業收入": "900",
                    "營業利益（損失）": "120",
                    "基本每股盈餘（元）": "3.0",
                }
            ]
        ),
    }

    monkeypatch.setattr(
        "src.data_fetcher._fetch_openapi_dataset",
        lambda base_url, path, session=None: datasets.get(path, pd.DataFrame()),
    )

    financials = fetch_financials(stock_info=universe).set_index("stock_id")

    assert financials.loc["1101", "report_date"] == "2024-12-31"
    assert financials.loc["1101", "total_liabilities"] == 400.0
    assert financials.loc["1101", "total_assets"] == 1900.0
    assert financials.loc["1101", "retained_earnings"] == 250.0
    assert financials.loc["1101", "revenue"] == 2000.0
    assert financials.loc["1101", "ebit"] == 300.0
    assert financials.loc["1101", "shares_outstanding"] == 1000.0
    assert financials.loc["1101", "eps_year_1"] == 8.0

    assert financials.loc["6488", "report_date"] == "2024-09-30"
    assert financials.loc["6488", "total_liabilities"] == 250.0
    assert financials.loc["6488", "total_assets"] == 1050.0
    assert financials.loc["6488", "retained_earnings"] == 300.0
    assert financials.loc["6488", "revenue"] == 900.0
    assert financials.loc["6488", "ebit"] == 120.0
    assert financials.loc["6488", "eps_year_1"] == 4.0

    assert financials.loc["2882", "report_date"] == "2024-06-30"
    assert pd.isna(financials.loc["2882", "current_assets"])
    assert pd.isna(financials.loc["2882", "current_liabilities"])
    assert financials.loc["2882", "total_assets"] == 10000.0
    assert financials.loc["2882", "retained_earnings"] == 800.0
    assert financials.loc["2882", "revenue"] == 1500.0
    assert pd.isna(financials.loc["2882", "operating_income"])
    assert pd.isna(financials.loc["2882", "ebit"])
    assert financials.loc["2882", "eps_year_1"] == 3.0

    assert financials["finance_costs"].isna().all()
    assert financials["operating_cash_flow"].isna().all()
    assert financials["eps_year_2"].isna().all()


def test_fetch_financials_merges_finmind_pilot_details_for_featured_stock(monkeypatch) -> None:
    universe = pd.DataFrame(
        [
            {"stock_id": "2408", "shares_issued": 1000},
            {"stock_id": "1101", "shares_issued": 2000},
        ]
    )

    monkeypatch.setattr(
        "src.data_fetcher._fetch_openapi_dataset",
        lambda base_url, path, session=None: pd.DataFrame(),
    )
    monkeypatch.setattr(
        "src.data_fetcher._fetch_finmind_pilot_financial_detail",
        lambda stock_id, session=None, start_date=None: pd.DataFrame(
            [
                {
                    "stock_id": stock_id,
                    "report_date": "2025-12-31",
                    "current_assets": 100.0,
                    "current_liabilities": 40.0,
                    "total_liabilities": 60.0,
                    "shareholder_equity": 140.0,
                    "shares_outstanding": None,
                    "operating_income": 25.0,
                    "finance_costs": 5.0,
                    "eps_year_1": 3.58,
                    "eps_year_2": None,
                    "eps_year_3": None,
                    "eps_year_4": None,
                    "eps_year_5": None,
                    "operating_cash_flow": 70.0,
                    "capital_expenditure": 30.0,
                    "operating_cash_flow_year_1": None,
                    "operating_cash_flow_year_2": None,
                    "operating_cash_flow_year_3": None,
                    "financial_statements": {"income_statement": {"title": "近一年綜合損益表"}},
                    "monthly_revenue": [{"date": "2025-12-01", "revenue": 1000.0}],
                }
            ]
        ),
    )

    financials = fetch_financials(stock_info=universe, pilot_stock_id="2408").set_index("stock_id")

    assert financials.loc["2408", "report_date"] == "2025-12-31"
    assert financials.loc["2408", "finance_costs"] == 5.0
    assert financials.loc["2408", "operating_cash_flow"] == 70.0
    assert financials.loc["2408", "financial_statements"]["income_statement"]["title"] == "近一年綜合損益表"
    assert financials.loc["2408", "monthly_revenue"][0]["revenue"] == 1000.0
    assert pd.isna(financials.loc["1101", "finance_costs"])


def test_fetch_financials_financial_sector_falls_back_to_finmind_when_official_data_is_missing(
    monkeypatch,
) -> None:
    universe = pd.DataFrame(
        [
            {"stock_id": "2882", "shares_issued": 2000, "sector": "17"},
        ]
    )

    monkeypatch.setattr(
        "src.data_fetcher._fetch_openapi_dataset",
        lambda base_url, path, session=None: pd.DataFrame(),
    )

    def fake_finmind(dataset: str, *, data_id: str, start_date: str, session=None) -> pd.DataFrame:
        assert data_id == "2882"
        if dataset == "TaiwanStockFinancialStatements":
            return pd.DataFrame(
                [
                    {
                        "date": "2025-12-31",
                        "stock_id": "2882",
                        "type": "IncomeBeforeTaxFromContinuingOperations",
                        "value": 3100.0,
                        "origin_name": "繼續營業單位稅前淨利（淨損）",
                    },
                    {
                        "date": "2025-12-31",
                        "stock_id": "2882",
                        "type": "Revenue",
                        "value": 9800.0,
                        "origin_name": "淨收益",
                    },
                    {
                        "date": "2025-12-31",
                        "stock_id": "2882",
                        "type": "EPS",
                        "value": 2.0,
                        "origin_name": "基本每股盈餘（元）",
                    },
                ]
            )
        if dataset == "TaiwanStockBalanceSheet":
            return pd.DataFrame(
                [
                    {
                        "date": "2025-12-31",
                        "stock_id": "2882",
                        "type": "TotalAssets",
                        "value": 10000.0,
                        "origin_name": "資產總計",
                    },
                    {
                        "date": "2025-12-31",
                        "stock_id": "2882",
                        "type": "Liabilities",
                        "value": 6000.0,
                        "origin_name": "負債總額",
                    },
                    {
                        "date": "2025-12-31",
                        "stock_id": "2882",
                        "type": "Equity",
                        "value": 4000.0,
                        "origin_name": "權益總額",
                    },
                    {
                        "date": "2025-12-31",
                        "stock_id": "2882",
                        "type": "UnappropriatedRetainedEarningsAaccumulatedDeficit",
                        "value": 1200.0,
                        "origin_name": "未分配盈餘",
                    },
                ]
            )
        if dataset == "TaiwanStockCashFlowsStatement":
            return pd.DataFrame(
                [
                    {
                        "date": "2025-12-31",
                        "stock_id": "2882",
                        "type": "CashFlowsFromOperatingActivities",
                        "value": 1800.0,
                        "origin_name": "營業活動之淨現金流入（流出）",
                    },
                    {
                        "date": "2025-12-31",
                        "stock_id": "2882",
                        "type": "InterestExpense",
                        "value": 120.0,
                        "origin_name": "利息費用",
                    },
                    {
                        "date": "2025-12-31",
                        "stock_id": "2882",
                        "type": "PropertyAndPlantAndEquipment",
                        "value": -450.0,
                        "origin_name": "取得不動產、廠房及設備",
                    },
                ]
            )
        raise AssertionError(f"Unexpected dataset {dataset}")

    monkeypatch.setattr("src.data_fetcher._fetch_finmind_dataset", fake_finmind)

    financials = fetch_financials(stock_info=universe).set_index("stock_id")

    assert financials.loc["2882", "report_date"] == "2025-12-31"
    assert financials.loc["2882", "total_assets"] == 10000.0
    assert financials.loc["2882", "total_liabilities"] == 6000.0
    assert financials.loc["2882", "shareholder_equity"] == 4000.0
    assert financials.loc["2882", "retained_earnings"] == 1200.0
    assert financials.loc["2882", "revenue"] == 9800.0
    assert financials.loc["2882", "operating_income"] == 3100.0
    assert financials.loc["2882", "ebit"] == 3100.0
    assert financials.loc["2882", "eps_year_1"] == 2.0
    assert financials.loc["2882", "operating_cash_flow"] == 1800.0
    assert financials.loc["2882", "capital_expenditure"] == 450.0
    assert financials.loc["2882", "finance_costs"] == 120.0


def test_fetch_financials_financial_sector_preserves_official_values_when_fallback_runs(
    monkeypatch,
) -> None:
    universe = pd.DataFrame(
        [
            {"stock_id": "2882", "shares_issued": 2000, "sector": "17"},
        ]
    )
    datasets = {
        "/opendata/t187ap07_L_basi": pd.DataFrame(
            [
                {
                    "公司代號": "2882",
                    "出表日期": "2024-06-30",
                    "資產總額": "10000",
                    "負債總額": "6000",
                    "保留盈餘": "800",
                    "歸屬於母公司業主之權益合計": "4000",
                }
            ]
        ),
        "/opendata/t187ap06_L_basi": pd.DataFrame(
            [
                {
                    "公司代號": "2882",
                    "出表日期": "2024-06-30",
                    "季別": "2",
                    "營業收入": "1500",
                    "基本每股盈餘（元）": "1.5",
                }
            ]
        ),
    }

    monkeypatch.setattr(
        "src.data_fetcher._fetch_openapi_dataset",
        lambda base_url, path, session=None: datasets.get(path, pd.DataFrame()),
    )

    def fake_finmind(dataset: str, *, data_id: str, start_date: str, session=None) -> pd.DataFrame:
        if dataset == "TaiwanStockFinancialStatements":
            return pd.DataFrame(
                [
                    {
                        "date": "2025-12-31",
                        "stock_id": "2882",
                        "type": "PreTaxIncome",
                        "value": 9999.0,
                        "origin_name": "繼續營業單位稅前損益",
                    },
                    {
                        "date": "2025-12-31",
                        "stock_id": "2882",
                        "type": "Revenue",
                        "value": 8888.0,
                        "origin_name": "淨收益",
                    },
                    {
                        "date": "2025-12-31",
                        "stock_id": "2882",
                        "type": "EPS",
                        "value": 9.0,
                        "origin_name": "基本每股盈餘（元）",
                    },
                ]
            )
        if dataset == "TaiwanStockBalanceSheet":
            return pd.DataFrame(
                [
                    {
                        "date": "2025-12-31",
                        "stock_id": "2882",
                        "type": "TotalAssets",
                        "value": 22222.0,
                        "origin_name": "資產總計",
                    },
                    {
                        "date": "2025-12-31",
                        "stock_id": "2882",
                        "type": "Liabilities",
                        "value": 9000.0,
                        "origin_name": "負債總額",
                    },
                    {
                        "date": "2025-12-31",
                        "stock_id": "2882",
                        "type": "Equity",
                        "value": 1000.0,
                        "origin_name": "權益總額",
                    },
                ]
            )
        if dataset == "TaiwanStockCashFlowsStatement":
            return pd.DataFrame(
                [
                    {
                        "date": "2025-12-31",
                        "stock_id": "2882",
                        "type": "InterestExpense",
                        "value": 88.0,
                        "origin_name": "利息費用",
                    }
                ]
            )
        raise AssertionError(f"Unexpected dataset {dataset}")

    monkeypatch.setattr("src.data_fetcher._fetch_finmind_dataset", fake_finmind)

    financials = fetch_financials(stock_info=universe).set_index("stock_id")

    assert financials.loc["2882", "report_date"] == "2024-06-30"
    assert financials.loc["2882", "total_assets"] == 10000.0
    assert financials.loc["2882", "total_liabilities"] == 6000.0
    assert financials.loc["2882", "shareholder_equity"] == 4000.0
    assert financials.loc["2882", "revenue"] == 1500.0
    assert financials.loc["2882", "eps_year_1"] == 3.0
    assert financials.loc["2882", "finance_costs"] == 88.0
    assert financials.loc["2882", "operating_income"] == 9999.0


def test_fetch_financials_financial_sector_failure_does_not_crash_pipeline(monkeypatch) -> None:
    universe = pd.DataFrame(
        [
            {"stock_id": "2882", "shares_issued": 2000, "sector": "17"},
        ]
    )

    monkeypatch.delenv("FINMIND_TOKEN", raising=False)
    monkeypatch.setattr(
        "src.data_fetcher._fetch_openapi_dataset",
        lambda base_url, path, session=None: pd.DataFrame(),
    )
    monkeypatch.setattr(
        "src.data_fetcher._fetch_finmind_dataset",
        lambda dataset, *, data_id, start_date, session=None: (_ for _ in ()).throw(RuntimeError("missing token")),
    )

    financials = fetch_financials(stock_info=universe).set_index("stock_id")

    assert pd.isna(financials.loc["2882", "report_date"])
    assert pd.isna(financials.loc["2882", "total_liabilities"])
    assert pd.isna(financials.loc["2882", "shareholder_equity"])
    assert pd.isna(financials.loc["2882", "operating_income"])
    assert pd.isna(financials.loc["2882", "finance_costs"])


def test_limit_frame_to_latest_dates_keeps_recent_periods_only() -> None:
    raw = pd.DataFrame(
        [
            {"date": "2024-12-31", "type": "Revenue", "value": 1.0},
            {"date": "2025-03-31", "type": "Revenue", "value": 2.0},
            {"date": "2025-06-30", "type": "Revenue", "value": 3.0},
            {"date": "2025-09-30", "type": "Revenue", "value": 4.0},
            {"date": "2025-12-31", "type": "Revenue", "value": 5.0},
        ]
    )

    limited = _limit_frame_to_latest_dates(raw, max_dates=4)

    assert limited["date"].dt.strftime("%Y-%m-%d").drop_duplicates().tolist() == [
        "2025-03-31",
        "2025-06-30",
        "2025-09-30",
        "2025-12-31",
    ]


def test_fetch_price_history_uses_one_year_monthly_window(monkeypatch) -> None:
    captured: dict[str, object] = {}

    def fake_download(*, tickers, period, interval, auto_adjust, progress, threads, group_by):
        captured.update(
            {
                "tickers": tickers,
                "period": period,
                "interval": interval,
                "auto_adjust": auto_adjust,
                "progress": progress,
                "threads": threads,
                "group_by": group_by,
            }
        )
        return pd.DataFrame(
            {
                "Close": [10.0, 11.0],
                "High": [11.0, 12.0],
                "Low": [9.0, 10.0],
                "Volume": [1000.0, 1100.0],
            },
            index=pd.to_datetime(["2025-01-31", "2025-02-28"]),
        )

    monkeypatch.setattr("src.data_fetcher.yf.download", fake_download)

    history = fetch_price_history(pd.DataFrame([{"ticker": "1101.TW"}]))

    assert captured["period"] == "1y"
    assert captured["interval"] == "1mo"
    assert history["ticker"].tolist() == ["1101.TW", "1101.TW"]
    assert history["price"].tolist() == [10.0, 11.0]


def test_fetch_valuation_metrics_normalizes_twse_and_tpex_snapshots(monkeypatch) -> None:
    datasets = {
        "/exchangeReport/BWIBBU_ALL": pd.DataFrame(
            [
                {
                    "Code": "1101",
                    "PEratio": "",
                    "PBratio": "1.25",
                    "DividendYield": "4.5",
                },
                {
                    "Code": "0050",
                    "PEratio": "10.0",
                    "PBratio": "1.10",
                    "DividendYield": "3.0",
                },
            ]
        ),
        "/tpex_mainboard_peratio_analysis": pd.DataFrame(
            [
                {
                    "SecuritiesCompanyCode": "6488",
                    "PriceEarningRatio": "12.5",
                    "PriceBookRatio": "2.75",
                    "YieldRatio": "1.2",
                },
                {
                    "SecuritiesCompanyCode": "020004",
                    "PriceEarningRatio": "9.0",
                    "PriceBookRatio": "1.00",
                    "YieldRatio": "0.5",
                },
            ]
        ),
    }

    monkeypatch.setattr(
        "src.data_fetcher._fetch_openapi_dataset",
        lambda base_url, path, session=None: datasets[path],
    )

    metrics = fetch_valuation_metrics().set_index("stock_id")

    assert metrics.index.tolist() == ["1101", "6488"]
    assert pd.isna(metrics.loc["1101", "pe_ratio"])
    assert metrics.loc["1101", "pb_ratio"] == 1.25
    assert metrics.loc["1101", "dividend_yield"] == 4.5
    assert metrics.loc["6488", "pe_ratio"] == 12.5
    assert metrics.loc["6488", "pb_ratio"] == 2.75
    assert metrics.loc["6488", "dividend_yield"] == 1.2


def test_fetch_financials_builds_eps_history_from_multi_year_income_data(monkeypatch) -> None:
    """eps_year_1~5 are populated when official income data contains multiple fiscal years."""
    universe = pd.DataFrame([{"stock_id": "2330", "shares_issued": 25926}])
    datasets = {
        "/opendata/t187ap06_L_ci": pd.DataFrame(
            [
                {"公司代號": "2330", "出表日期": "2024-12-31", "季別": "4", "營業收入": "2500", "營業利益（損失）": "1000", "基本每股盈餘（元）": "40.00"},
                {"公司代號": "2330", "出表日期": "2023-12-31", "季別": "4", "營業收入": "2200", "營業利益（損失）": "900", "基本每股盈餘（元）": "38.00"},
                {"公司代號": "2330", "出表日期": "2022-12-31", "季別": "4", "營業收入": "2100", "營業利益（損失）": "850", "基本每股盈餘（元）": "35.00"},
                {"公司代號": "2330", "出表日期": "2021-12-31", "季別": "4", "營業收入": "1800", "營業利益（損失）": "700", "基本每股盈餘（元）": "30.00"},
                {"公司代號": "2330", "出表日期": "2020-12-31", "季別": "4", "營業收入": "1500", "營業利益（損失）": "600", "基本每股盈餘（元）": "25.00"},
            ]
        ),
    }
    monkeypatch.setattr(
        "src.data_fetcher._fetch_openapi_dataset",
        lambda base_url, path, session=None: datasets.get(path, pd.DataFrame()),
    )

    financials = fetch_financials(stock_info=universe).set_index("stock_id")

    assert financials.loc["2330", "eps_year_1"] == pytest.approx(40.0)
    assert financials.loc["2330", "eps_year_2"] == pytest.approx(38.0)
    assert financials.loc["2330", "eps_year_3"] == pytest.approx(35.0)
    assert financials.loc["2330", "eps_year_4"] == pytest.approx(30.0)
    assert financials.loc["2330", "eps_year_5"] == pytest.approx(25.0)


def test_fetch_financials_excludes_partial_year_eps_from_historical_slots(monkeypatch) -> None:
    """eps_year_2~5 only use Q4 complete-year records; partial quarters leave the slot as None."""
    universe = pd.DataFrame([{"stock_id": "2330", "shares_issued": 25926}])
    datasets = {
        "/opendata/t187ap06_L_ci": pd.DataFrame(
            [
                # Most recent: Q2 (partial) — annualized for eps_year_1
                {"公司代號": "2330", "出表日期": "2024-06-30", "季別": "2", "營業收入": "1200", "營業利益（損失）": "500", "基本每股盈餘（元）": "10.0"},
                # Q4 2023 — complete year, becomes eps_year_2
                {"公司代號": "2330", "出表日期": "2023-12-31", "季別": "4", "營業收入": "2200", "營業利益（損失）": "900", "基本每股盈餘（元）": "38.0"},
                # Q2 2022 — partial, eps_year_3 stays None
                {"公司代號": "2330", "出表日期": "2022-06-30", "季別": "2", "營業收入": "1000", "營業利益（損失）": "400", "基本每股盈餘（元）": "16.0"},
                # Q4 2021 — complete year, becomes eps_year_4
                {"公司代號": "2330", "出表日期": "2021-12-31", "季別": "4", "營業收入": "1800", "營業利益（損失）": "700", "基本每股盈餘（元）": "30.0"},
            ]
        ),
    }
    monkeypatch.setattr(
        "src.data_fetcher._fetch_openapi_dataset",
        lambda base_url, path, session=None: datasets.get(path, pd.DataFrame()),
    )

    financials = fetch_financials(stock_info=universe).set_index("stock_id")

    # Q2 2024: 10.0 * (4/2) = 20.0
    assert financials.loc["2330", "eps_year_1"] == pytest.approx(20.0)
    assert financials.loc["2330", "eps_year_2"] == pytest.approx(38.0)
    assert pd.isna(financials.loc["2330", "eps_year_3"])
    assert financials.loc["2330", "eps_year_4"] == pytest.approx(30.0)
    assert pd.isna(financials.loc["2330", "eps_year_5"])


def test_fetch_financials_enriches_pilot_stock_with_finmind_detail(monkeypatch) -> None:
    universe = pd.DataFrame(
        [
            {
                "stock_id": "2408",
                "shares_issued": 1000,
            }
        ]
    )

    monkeypatch.setattr(
        "src.data_fetcher._fetch_openapi_dataset",
        lambda base_url, path, session=None: pd.DataFrame(),
    )

    def fake_finmind(dataset: str, *, data_id: str, start_date: str, session=None) -> pd.DataFrame:
        assert data_id == "2408"
        if dataset == "TaiwanStockFinancialStatements":
            return pd.DataFrame(
                [
                    {
                        "date": "2025-12-31",
                        "stock_id": "2408",
                        "type": "OperatingIncome",
                        "value": 1200.0,
                        "origin_name": "營業利益（損失）",
                    },
                    {
                        "date": "2025-12-31",
                        "stock_id": "2408",
                        "type": "EPS",
                        "value": 3.58,
                        "origin_name": "基本每股盈餘",
                    },
                    {
                        "date": "2025-12-31",
                        "stock_id": "2408",
                        "type": "Revenue",
                        "value": 3000.0,
                        "origin_name": "營業收入",
                    },
                ]
            )
        if dataset == "TaiwanStockBalanceSheet":
            return pd.DataFrame(
                [
                    {
                        "date": "2025-12-31",
                        "stock_id": "2408",
                        "type": "CurrentAssets",
                        "value": 5000.0,
                        "origin_name": "流動資產合計",
                    },
                    {
                        "date": "2025-12-31",
                        "stock_id": "2408",
                        "type": "CurrentLiabilities",
                        "value": 1200.0,
                        "origin_name": "流動負債合計",
                    },
                    {
                        "date": "2025-12-31",
                        "stock_id": "2408",
                        "type": "TotalAssets",
                        "value": 7000.0,
                        "origin_name": "資產總計",
                    },
                    {
                        "date": "2025-12-31",
                        "stock_id": "2408",
                        "type": "Liabilities",
                        "value": 2000.0,
                        "origin_name": "負債總額",
                    },
                    {
                        "date": "2025-12-31",
                        "stock_id": "2408",
                        "type": "Equity",
                        "value": 3000.0,
                        "origin_name": "權益總額",
                    },
                    {
                        "date": "2025-12-31",
                        "stock_id": "2408",
                        "type": "RetainedEarnings",
                        "value": 1100.0,
                        "origin_name": "保留盈餘",
                    },
                ]
            )
        if dataset == "TaiwanStockCashFlowsStatement":
            return pd.DataFrame(
                [
                    {
                        "date": "2025-12-31",
                        "stock_id": "2408",
                        "type": "CashFlowsFromOperatingActivities",
                        "value": 800.0,
                        "origin_name": "營業活動之淨現金流入（流出）",
                    },
                    {
                        "date": "2025-12-31",
                        "stock_id": "2408",
                        "type": "PropertyAndPlantAndEquipment",
                        "value": -250.0,
                        "origin_name": "取得不動產、廠房及設備",
                    },
                    {
                        "date": "2025-12-31",
                        "stock_id": "2408",
                        "type": "InterestExpense",
                        "value": 88.0,
                        "origin_name": "利息費用",
                    },
                ]
            )
        if dataset == "TaiwanStockMonthRevenue":
            return pd.DataFrame(
                [
                    {
                        "date": "2025-12-01",
                        "stock_id": "2408",
                        "revenue": 900.0,
                        "revenue_year": 2025,
                        "revenue_month": 11,
                    }
                ]
            )
        raise AssertionError(f"Unexpected dataset {dataset}")

    monkeypatch.setattr("src.data_fetcher._fetch_finmind_dataset", fake_finmind)

    financials = fetch_financials(stock_info=universe, pilot_stock_id="2408").set_index("stock_id")

    assert financials.loc["2408", "report_date"] == "2025-12-31"
    assert financials.loc["2408", "current_assets"] == 5000.0
    assert financials.loc["2408", "current_liabilities"] == 1200.0
    assert financials.loc["2408", "total_assets"] == 7000.0
    assert financials.loc["2408", "total_liabilities"] == 2000.0
    assert financials.loc["2408", "shareholder_equity"] == 3000.0
    assert financials.loc["2408", "retained_earnings"] == 1100.0
    assert financials.loc["2408", "revenue"] == 3000.0
    assert financials.loc["2408", "operating_income"] == 1200.0
    assert financials.loc["2408", "ebit"] == 1200.0
    assert financials.loc["2408", "eps_year_1"] == 3.58
    assert financials.loc["2408", "operating_cash_flow"] == 800.0
    assert financials.loc["2408", "capital_expenditure"] == 250.0
    assert financials.loc["2408", "finance_costs"] == 88.0
    income_labels = [
        row["label"]
        for row in financials.loc["2408", "financial_statements"]["income_statement"]["rows"]
    ]
    assert "營業收入" in income_labels
    assert financials.loc["2408", "monthly_revenue"][0]["revenue"] == 900.0

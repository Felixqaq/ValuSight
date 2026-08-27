from __future__ import annotations

from typing import Any

from src.product_catalog import ProductEntry, SupplyChainLink
from src.social_trends import ProductTrend
from src.social_valuation import (
    CompanyBuzz,
    Fundamentals,
    aggregate_company_buzz,
    build_company_verdicts,
    evaluate_company,
    fetch_fundamentals,
)


def _product(product_id: str, *, company: str, ticker: str | None, supply_chain: tuple = ()) -> ProductEntry:
    return ProductEntry(
        id=product_id,
        product=product_id.upper(),
        category="測試分類",
        company=company,
        ticker=ticker,
        exchange="NASDAQ" if ticker else None,
        keywords=(product_id,),
        tw_supply_chain=supply_chain,
    )


def _buzz(ticker: str | None = "NVDA", **overrides: Any) -> CompanyBuzz:
    buzz = CompanyBuzz(company="Test Co", ticker=ticker, exchange="NASDAQ" if ticker else None)
    for key, value in overrides.items():
        setattr(buzz, key, value)
    return buzz


def test_fundamentals_derive_yield_and_price_position() -> None:
    fundamentals = Fundamentals(
        ticker="X",
        price=90.0,
        market_cap=1_000.0,
        free_cash_flow=60.0,
        week52_high=100.0,
    )

    assert fundamentals.fcf_yield == 6.0
    assert fundamentals.pct_from_52w_high == -10.0


def test_forward_pe_wins_over_trailing_pe() -> None:
    assert Fundamentals(ticker="X", trailing_pe=40.0, forward_pe=18.0).effective_pe == 18.0
    assert Fundamentals(ticker="X", trailing_pe=40.0, forward_pe=-3.0).effective_pe == 40.0
    assert Fundamentals(ticker="X").effective_pe is None


def test_cheap_cash_generative_grower_is_a_buy() -> None:
    fundamentals = Fundamentals(
        ticker="X",
        price=60.0,
        market_cap=1_000.0,
        trailing_pe=12.0,
        free_cash_flow=80.0,
        revenue_growth=25.0,
        profit_margin=28.0,
        return_on_equity=22.0,
        week52_high=100.0,
    )

    result = evaluate_company(_buzz(), fundamentals)

    assert result["verdict"] == "值得買進"
    assert result["verdict_tone"] == "positive"
    assert result["score"] >= 4
    assert any("本益比" in reason for reason in result["reasons"])


def test_expensive_stock_near_its_high_is_not_a_buy() -> None:
    fundamentals = Fundamentals(
        ticker="X",
        price=99.0,
        market_cap=10_000.0,
        trailing_pe=85.0,
        free_cash_flow=50.0,
        revenue_growth=8.0,
        profit_margin=12.0,
        return_on_equity=9.0,
        week52_high=100.0,
    )

    result = evaluate_company(_buzz(is_breakout=True), fundamentals)

    assert result["verdict"] == "偏貴，不建議追高"
    assert result["verdict_tone"] == "negative"
    assert any("52 週高點" in risk for risk in result["risks"])
    assert any("情緒高點" in risk for risk in result["risks"])


def test_high_leverage_and_shrinking_revenue_are_flagged() -> None:
    fundamentals = Fundamentals(
        ticker="X",
        price=50.0,
        market_cap=1_000.0,
        trailing_pe=20.0,
        free_cash_flow=40.0,
        revenue_growth=-12.0,
        debt_to_equity=250.0,
        week52_high=100.0,
    )

    result = evaluate_company(_buzz(), fundamentals)

    assert any("營收年減" in risk for risk in result["risks"])
    assert any("財務槓桿" in risk for risk in result["risks"])


def test_unlisted_company_cannot_be_bought() -> None:
    result = evaluate_company(_buzz(ticker=None), None)

    assert result["verdict_tone"] == "unlisted"
    assert result["score"] is None
    assert result["fundamentals"] is None


def test_thin_data_returns_no_verdict() -> None:
    result = evaluate_company(_buzz(), Fundamentals(ticker="X", trailing_pe=11.0))

    assert result["verdict_tone"] == "unknown"
    assert result["score"] is None
    assert result["fundamentals"]["trailing_pe"] == 11.0


def test_missing_fundamentals_returns_no_verdict() -> None:
    assert evaluate_company(_buzz(), None)["verdict_tone"] == "unknown"


def test_aggregate_company_buzz_merges_products_of_one_issuer() -> None:
    gaming = ProductTrend(
        product=_product("geforce", company="NVIDIA", ticker="NVDA"),
        mentions=4,
        buzz_score=61.0,
        momentum=1.4,
    )
    datacenter = ProductTrend(
        product=_product(
            "blackwell",
            company="NVIDIA",
            ticker="NVDA",
            supply_chain=(SupplyChainLink(stock_id="2330", name="台積電", role="代工"),),
        ),
        mentions=9,
        buzz_score=88.0,
        momentum=3.1,
        is_breakout=True,
        communities=["Hacker News"],
    )

    companies = aggregate_company_buzz([gaming, datacenter])

    assert len(companies) == 1
    merged = companies[0]
    assert merged.ticker == "NVDA"
    assert merged.mentions == 13
    assert merged.buzz_score == 88.0
    assert merged.momentum == 3.1
    assert merged.is_breakout is True
    assert [item["product_id"] for item in merged.products] == ["blackwell", "geforce"]
    assert [link.stock_id for link in merged.tw_supply_chain] == ["2330"]


def test_aggregate_company_buzz_keeps_private_companies_separate() -> None:
    trends = [
        ProductTrend(product=_product("claude", company="Anthropic", ticker=None), mentions=5, buzz_score=70.0),
        ProductTrend(product=_product("chatgpt", company="OpenAI", ticker=None), mentions=4, buzz_score=65.0),
    ]

    companies = aggregate_company_buzz(trends)

    assert [company.company for company in companies] == ["Anthropic", "OpenAI"]


def test_build_company_verdicts_uses_injected_fetcher() -> None:
    trend = ProductTrend(
        product=_product("geforce", company="NVIDIA", ticker="NVDA"),
        mentions=6,
        buzz_score=90.0,
        momentum=2.5,
        is_breakout=True,
    )
    requested: list[str] = []

    def fake_fetcher(ticker: str) -> Fundamentals:
        requested.append(ticker)
        return Fundamentals(
            ticker=ticker,
            price=40.0,
            market_cap=1_000.0,
            trailing_pe=13.0,
            free_cash_flow=70.0,
            revenue_growth=30.0,
            profit_margin=30.0,
            return_on_equity=25.0,
            week52_high=100.0,
        )

    verdicts = build_company_verdicts([trend], fundamentals_fetcher=fake_fetcher)

    assert requested == ["NVDA"]
    assert verdicts[0]["company"] == "NVIDIA"
    assert verdicts[0]["buzz_score"] == 90.0
    assert verdicts[0]["verdict"] == "值得買進"
    assert verdicts[0]["products"][0]["product_id"] == "geforce"


def test_build_company_verdicts_skips_fetch_for_private_companies() -> None:
    trend = ProductTrend(product=_product("claude", company="Anthropic", ticker=None), mentions=5)

    def fail_fetcher(ticker: str) -> Fundamentals:
        raise AssertionError("private companies must not hit the fundamentals API")

    verdicts = build_company_verdicts([trend], fundamentals_fetcher=fail_fetcher)

    assert verdicts[0]["verdict_tone"] == "unlisted"


def test_fetch_fundamentals_maps_yfinance_fields() -> None:
    class _FakeTicker:
        def __init__(self, ticker: str) -> None:
            self.ticker = ticker

        @property
        def info(self) -> dict[str, Any]:
            return {
                "currency": "USD",
                "currentPrice": 120.0,
                "marketCap": 2_000.0,
                "trailingPE": 30.0,
                "forwardPE": 24.0,
                "priceToBook": 12.0,
                "freeCashflow": 100.0,
                "revenueGrowth": 0.42,
                "profitMargins": 0.31,
                "returnOnEquity": 0.55,
                "debtToEquity": 45.0,
                "fiftyTwoWeekHigh": 150.0,
                "fiftyTwoWeekLow": 80.0,
            }

    fundamentals = fetch_fundamentals("NVDA", ticker_factory=_FakeTicker)

    assert fundamentals is not None
    assert fundamentals.forward_pe == 24.0
    assert fundamentals.revenue_growth == 42.0  # fractions become percentages
    assert fundamentals.profit_margin == 31.0
    assert fundamentals.fcf_yield == 5.0
    assert fundamentals.to_dict()["pct_from_52w_high"] == -20.0


def test_fetch_fundamentals_returns_none_when_provider_fails() -> None:
    class _BoomTicker:
        def __init__(self, ticker: str) -> None:
            self.ticker = ticker

        @property
        def info(self) -> dict[str, Any]:
            raise RuntimeError("network down")

    assert fetch_fundamentals("NVDA", ticker_factory=_BoomTicker) is None


def test_fetch_fundamentals_returns_none_on_empty_payload() -> None:
    class _EmptyTicker:
        def __init__(self, ticker: str) -> None:
            self.ticker = ticker

        info: dict[str, Any] = {}

    assert fetch_fundamentals("NVDA", ticker_factory=_EmptyTicker) is None

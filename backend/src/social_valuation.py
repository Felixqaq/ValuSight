"""Judge whether the companies behind the hot products are worth buying.

Buzz tells us what people are using; this module answers the second half of the
question — *is the company that sells it currently a good purchase?*  The verdict
is a transparent rule-based score over valuation, cash generation, growth,
quality and price position, so every conclusion carries its reasons.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable, Sequence

import yfinance as yf

from src.product_catalog import SupplyChainLink
from src.social_trends import ProductTrend

LOGGER = logging.getLogger(__name__)

# Valuation thresholds (P/E multiples).
CHEAP_PE = 15.0
FAIR_PE = 25.0
EXPENSIVE_PE = 40.0
BUBBLE_PE = 60.0

# Cash generation thresholds (free cash flow yield, %).
STRONG_FCF_YIELD = 5.0
DECENT_FCF_YIELD = 3.0
WEAK_FCF_YIELD = 1.0

# Growth thresholds (YoY revenue growth, %).
HIGH_GROWTH = 20.0
MODERATE_GROWTH = 10.0

# Quality thresholds.
STRONG_MARGIN = 20.0
STRONG_ROE = 15.0
HIGH_DEBT_TO_EQUITY = 200.0

# Price position thresholds (% away from the 52-week high).
NEAR_HIGH_PCT = -5.0
DEEP_PULLBACK_PCT = -30.0

BUY_SCORE = 4
ACCUMULATE_SCORE = 1
WATCH_SCORE = -1

MIN_METRICS_FOR_VERDICT = 3


@dataclass(frozen=True)
class Fundamentals:
    ticker: str
    currency: str | None = None
    price: float | None = None
    market_cap: float | None = None
    trailing_pe: float | None = None
    forward_pe: float | None = None
    price_to_book: float | None = None
    price_to_sales: float | None = None
    free_cash_flow: float | None = None
    revenue_growth: float | None = None
    profit_margin: float | None = None
    return_on_equity: float | None = None
    debt_to_equity: float | None = None
    week52_high: float | None = None
    week52_low: float | None = None

    @property
    def effective_pe(self) -> float | None:
        for value in (self.forward_pe, self.trailing_pe):
            if value is not None and value > 0:
                return float(value)
        return None

    @property
    def fcf_yield(self) -> float | None:
        if self.free_cash_flow is None or not self.market_cap:
            return None
        return self.free_cash_flow / self.market_cap * 100.0

    @property
    def pct_from_52w_high(self) -> float | None:
        if self.price is None or not self.week52_high:
            return None
        return (self.price - self.week52_high) / self.week52_high * 100.0

    def available_metric_count(self) -> int:
        candidates = (
            self.effective_pe,
            self.fcf_yield,
            self.revenue_growth,
            self.profit_margin,
            self.return_on_equity,
            self.price_to_book,
            self.pct_from_52w_high,
        )
        return sum(1 for value in candidates if value is not None)

    def to_dict(self) -> dict[str, Any]:
        def rounded(value: float | None, digits: int = 2) -> float | None:
            return round(float(value), digits) if value is not None else None

        return {
            "ticker": self.ticker,
            "currency": self.currency,
            "price": rounded(self.price),
            "market_cap": rounded(self.market_cap, 0),
            "trailing_pe": rounded(self.trailing_pe),
            "forward_pe": rounded(self.forward_pe),
            "price_to_book": rounded(self.price_to_book),
            "price_to_sales": rounded(self.price_to_sales),
            "fcf_yield": rounded(self.fcf_yield),
            "revenue_growth": rounded(self.revenue_growth),
            "profit_margin": rounded(self.profit_margin),
            "return_on_equity": rounded(self.return_on_equity),
            "debt_to_equity": rounded(self.debt_to_equity),
            "week52_high": rounded(self.week52_high),
            "week52_low": rounded(self.week52_low),
            "pct_from_52w_high": rounded(self.pct_from_52w_high),
        }


@dataclass
class CompanyBuzz:
    company: str
    ticker: str | None
    exchange: str | None
    buzz_score: float = 0.0
    mentions: int = 0
    momentum: float = 0.0
    is_breakout: bool = False
    products: list[dict[str, Any]] = field(default_factory=list)
    communities: list[str] = field(default_factory=list)
    tw_supply_chain: list[SupplyChainLink] = field(default_factory=list)


def _as_float(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        return None
    if numeric != numeric or numeric in (float("inf"), float("-inf")):  # NaN / inf guard
        return None
    return numeric


def _as_percent(value: Any) -> float | None:
    """yfinance reports growth/margins as fractions; expose them as percentages."""
    numeric = _as_float(value)
    return numeric * 100.0 if numeric is not None else None


def fetch_fundamentals(
    ticker: str,
    *,
    ticker_factory: Callable[[str], Any] = yf.Ticker,
) -> Fundamentals | None:
    try:
        info = ticker_factory(ticker).info or {}
    except Exception as exc:  # noqa: BLE001 - yfinance raises a wide range of errors
        LOGGER.warning("Failed to fetch fundamentals for %s: %s", ticker, exc)
        return None

    if not isinstance(info, dict) or not info:
        LOGGER.warning("No fundamentals returned for %s", ticker)
        return None

    return Fundamentals(
        ticker=ticker,
        currency=info.get("currency"),
        price=_as_float(info.get("currentPrice") or info.get("regularMarketPrice")),
        market_cap=_as_float(info.get("marketCap")),
        trailing_pe=_as_float(info.get("trailingPE")),
        forward_pe=_as_float(info.get("forwardPE")),
        price_to_book=_as_float(info.get("priceToBook")),
        price_to_sales=_as_float(info.get("priceToSalesTrailing12Months")),
        free_cash_flow=_as_float(info.get("freeCashflow")),
        revenue_growth=_as_percent(info.get("revenueGrowth")),
        profit_margin=_as_percent(info.get("profitMargins")),
        return_on_equity=_as_percent(info.get("returnOnEquity")),
        debt_to_equity=_as_float(info.get("debtToEquity")),
        week52_high=_as_float(info.get("fiftyTwoWeekHigh")),
        week52_low=_as_float(info.get("fiftyTwoWeekLow")),
    )


def _score_valuation(fundamentals: Fundamentals) -> tuple[int, list[str], list[str]]:
    score = 0
    reasons: list[str] = []
    risks: list[str] = []

    pe = fundamentals.effective_pe
    if pe is not None:
        if pe <= CHEAP_PE:
            score += 2
            reasons.append(f"本益比 {pe:.1f} 倍，低於 {CHEAP_PE:.0f} 倍的便宜區間")
        elif pe <= FAIR_PE:
            score += 1
            reasons.append(f"本益比 {pe:.1f} 倍，仍屬合理區間")
        elif pe >= BUBBLE_PE:
            score -= 3
            risks.append(f"本益比 {pe:.1f} 倍，已高於 {BUBBLE_PE:.0f} 倍，估值極度昂貴")
        elif pe >= EXPENSIVE_PE:
            score -= 2
            risks.append(f"本益比 {pe:.1f} 倍，高於 {EXPENSIVE_PE:.0f} 倍，估值偏貴")

    fcf_yield = fundamentals.fcf_yield
    if fcf_yield is not None:
        if fcf_yield >= STRONG_FCF_YIELD:
            score += 2
            reasons.append(f"自由現金流收益率 {fcf_yield:.1f}%，現金創造能力強")
        elif fcf_yield >= DECENT_FCF_YIELD:
            score += 1
            reasons.append(f"自由現金流收益率 {fcf_yield:.1f}%，尚可")
        elif fcf_yield < WEAK_FCF_YIELD:
            score -= 1
            risks.append(f"自由現金流收益率僅 {fcf_yield:.1f}%，價格已反映大量成長預期")

    return score, reasons, risks


def _score_growth_and_quality(fundamentals: Fundamentals) -> tuple[int, list[str], list[str]]:
    score = 0
    reasons: list[str] = []
    risks: list[str] = []

    growth = fundamentals.revenue_growth
    if growth is not None:
        if growth >= HIGH_GROWTH:
            score += 2
            reasons.append(f"營收年增 {growth:.1f}%，成長動能強勁")
        elif growth >= MODERATE_GROWTH:
            score += 1
            reasons.append(f"營收年增 {growth:.1f}%，維持成長")
        elif growth < 0:
            score -= 1
            risks.append(f"營收年減 {abs(growth):.1f}%，本業動能轉弱")

    margin = fundamentals.profit_margin
    if margin is not None and margin >= STRONG_MARGIN:
        score += 1
        reasons.append(f"淨利率 {margin:.1f}%，獲利品質佳")

    roe = fundamentals.return_on_equity
    if roe is not None and roe >= STRONG_ROE:
        score += 1
        reasons.append(f"股東權益報酬率 {roe:.1f}%，資本運用效率佳")

    debt_to_equity = fundamentals.debt_to_equity
    if debt_to_equity is not None and debt_to_equity > HIGH_DEBT_TO_EQUITY:
        score -= 1
        risks.append(f"負債權益比 {debt_to_equity:.0f}%，財務槓桿偏高")

    return score, reasons, risks


def _score_price_position(fundamentals: Fundamentals, buzz: CompanyBuzz) -> tuple[int, list[str], list[str]]:
    score = 0
    reasons: list[str] = []
    risks: list[str] = []

    pct_from_high = fundamentals.pct_from_52w_high
    if pct_from_high is None:
        return score, reasons, risks

    if pct_from_high >= NEAR_HIGH_PCT:
        score -= 1
        risks.append(f"股價距 52 週高點僅 {abs(pct_from_high):.1f}%，追價風險高")
        if buzz.is_breakout:
            risks.append("社群聲量正在爆發且股價同步位於高檔，容易買在情緒高點")
    elif pct_from_high <= DEEP_PULLBACK_PCT:
        score += 1
        reasons.append(f"股價自 52 週高點回落 {abs(pct_from_high):.1f}%，價格已有折價")

    return score, reasons, risks


def _verdict_from_score(score: int) -> tuple[str, str]:
    if score >= BUY_SCORE:
        return "值得買進", "positive"
    if score >= ACCUMULATE_SCORE:
        return "可分批布局", "accumulate"
    if score >= WATCH_SCORE:
        return "中性觀望", "neutral"
    return "偏貴，不建議追高", "negative"


def evaluate_company(buzz: CompanyBuzz, fundamentals: Fundamentals | None) -> dict[str, Any]:
    """Score one company and explain the verdict."""
    if buzz.ticker is None:
        return {
            "verdict": "未上市，無法直接買進",
            "verdict_tone": "unlisted",
            "score": None,
            "reasons": ["該產品由未上市公司提供，散戶無法直接於公開市場買進股票"],
            "risks": [],
            "fundamentals": None,
        }

    if fundamentals is None or fundamentals.available_metric_count() < MIN_METRICS_FOR_VERDICT:
        return {
            "verdict": "資料不足，暫不評價",
            "verdict_tone": "unknown",
            "score": None,
            "reasons": ["公開財務資料不足，無法給出估值結論"],
            "risks": [],
            "fundamentals": fundamentals.to_dict() if fundamentals else None,
        }

    score = 0
    reasons: list[str] = []
    risks: list[str] = []
    for scorer in (
        lambda: _score_valuation(fundamentals),
        lambda: _score_growth_and_quality(fundamentals),
        lambda: _score_price_position(fundamentals, buzz),
    ):
        part_score, part_reasons, part_risks = scorer()
        score += part_score
        reasons.extend(part_reasons)
        risks.extend(part_risks)

    verdict, tone = _verdict_from_score(score)
    return {
        "verdict": verdict,
        "verdict_tone": tone,
        "score": score,
        "reasons": reasons,
        "risks": risks,
        "fundamentals": fundamentals.to_dict(),
    }


def aggregate_company_buzz(trends: Iterable[ProductTrend]) -> list[CompanyBuzz]:
    """Collapse product-level buzz into one row per company."""
    companies: dict[str, CompanyBuzz] = {}

    for trend in trends:
        product = trend.product
        key = product.ticker or f"private::{product.company}"
        buzz = companies.get(key)
        if buzz is None:
            buzz = CompanyBuzz(
                company=product.company,
                ticker=product.ticker,
                exchange=product.exchange,
            )
            companies[key] = buzz

        buzz.buzz_score = max(buzz.buzz_score, trend.buzz_score)
        buzz.momentum = max(buzz.momentum, trend.momentum)
        buzz.mentions += trend.mentions
        buzz.is_breakout = buzz.is_breakout or trend.is_breakout
        buzz.products.append(
            {
                "product_id": product.id,
                "product": product.product,
                "category": product.category,
                "buzz_score": round(trend.buzz_score, 1),
                "mentions": trend.mentions,
                "momentum": round(trend.momentum, 2),
                "is_breakout": trend.is_breakout,
            }
        )
        for community in trend.communities:
            if community not in buzz.communities:
                buzz.communities.append(community)
        for link in product.tw_supply_chain:
            if all(existing.stock_id != link.stock_id for existing in buzz.tw_supply_chain):
                buzz.tw_supply_chain.append(link)

    ranked = sorted(companies.values(), key=lambda item: (item.buzz_score, item.mentions), reverse=True)
    for buzz in ranked:
        buzz.products.sort(key=lambda item: item["buzz_score"], reverse=True)
    return ranked


def build_company_verdicts(
    trends: Sequence[ProductTrend],
    *,
    fundamentals_fetcher: Callable[[str], Fundamentals | None] = fetch_fundamentals,
) -> list[dict[str, Any]]:
    verdicts: list[dict[str, Any]] = []

    for buzz in aggregate_company_buzz(trends):
        fundamentals = fundamentals_fetcher(buzz.ticker) if buzz.ticker else None
        assessment = evaluate_company(buzz, fundamentals)
        verdicts.append(
            {
                "company": buzz.company,
                "ticker": buzz.ticker,
                "exchange": buzz.exchange,
                "buzz_score": round(buzz.buzz_score, 1),
                "mentions": buzz.mentions,
                "momentum": round(buzz.momentum, 2),
                "is_breakout": buzz.is_breakout,
                "communities": buzz.communities,
                "products": buzz.products,
                "tw_supply_chain": [link.to_dict() for link in buzz.tw_supply_chain],
                **assessment,
            }
        )

    LOGGER.info("Evaluated %s companies behind trending products", len(verdicts))
    return verdicts

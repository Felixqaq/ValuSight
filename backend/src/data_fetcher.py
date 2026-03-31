from __future__ import annotations

import logging
import os
import time
from datetime import date, timedelta
from typing import Any, Callable, Sequence

import pandas as pd
import requests
import yfinance as yf

LOGGER = logging.getLogger(__name__)

FINMIND_API_URL = "https://api.finmindtrade.com/api/v4/data"
RETRY_DELAYS_SECONDS: tuple[float, ...] = (1.0, 2.0, 4.0)
DEFAULT_PRICE_BATCH_SIZE = 100
DEFAULT_HISTORY_BATCH_SIZE = 50
DEFAULT_FINANCIAL_LOOKBACK_DAYS = 365 * 6

CURRENT_ASSET_TYPES: tuple[str, ...] = ("CurrentAssets", "TotalCurrentAssets")
TOTAL_LIABILITY_TYPES: tuple[str, ...] = ("TotalLiabilities", "Liabilities")
CURRENT_LIABILITY_TYPES: tuple[str, ...] = ("CurrentLiabilities", "TotalCurrentLiabilities")
SHAREHOLDER_EQUITY_TYPES: tuple[str, ...] = (
    "Equity",
    "TotalEquity",
    "EquityAttributableToOwnersOfParent",
)
SHARES_OUTSTANDING_TYPES: tuple[str, ...] = (
    "WeightedAverageNumberOfSharesOutstanding",
    "NumberOfSharesIssued",
    "SharesOutstanding",
)
EPS_TYPES: tuple[str, ...] = ("EPS",)
OPERATING_INCOME_TYPES: tuple[str, ...] = (
    "OperatingIncome",
    "OperatingProfitLoss",
    "IncomeFromOperations",
)
FINANCE_COST_TYPES: tuple[str, ...] = ("FinanceCosts", "InterestExpense")
OPERATING_CASH_FLOW_TYPES: tuple[str, ...] = (
    "CashFlowsFromOperatingActivities",
    "NetCashProvidedByUsedInOperatingActivities",
    "NetCashFlowsFromUsedInOperatingActivities",
)
CAPEX_TYPES: tuple[str, ...] = (
    "PropertyAndPlantAndEquipment",
    "AcquisitionOfPropertyPlantAndEquipment",
    "PurchaseOfPropertyPlantAndEquipment",
    "CapitalExpenditure",
)


def _retry_call(
    operation: Callable[[], Any],
    *,
    operation_name: str,
    retry_delays: Sequence[float] = RETRY_DELAYS_SECONDS,
) -> Any:
    last_error: Exception | None = None
    for attempt, delay in enumerate(retry_delays, start=1):
        try:
            return operation()
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            if attempt == len(retry_delays):
                break
            LOGGER.warning(
                "%s failed on attempt %s/%s: %s",
                operation_name,
                attempt,
                len(retry_delays),
                exc,
            )
            time.sleep(delay)

    if last_error is None:
        raise RuntimeError(f"{operation_name} failed without raising an error.")
    raise last_error


def _build_yfinance_ticker(stock_id: str, market_type: str | None) -> str:
    normalized_market = (market_type or "").strip().lower()
    suffix = ".TW" if normalized_market in {"twse", "sii", "listed"} else ".TWO"
    return f"{stock_id}{suffix}"


def _market_type_to_exchange(market_type: str | None) -> str:
    normalized_market = (market_type or "").strip().lower()
    return "TWSE" if normalized_market in {"twse", "sii", "listed"} else "TPEX"


def _standardize_download_frame(history: pd.DataFrame, tickers: Sequence[str]) -> pd.DataFrame:
    if history.empty:
        return history

    if isinstance(history.columns, pd.MultiIndex):
        level_zero = set(history.columns.get_level_values(0))
        if "Close" in level_zero:
            history = history.swaplevel(axis=1)
        return history.sort_index(axis=1)

    if not tickers:
        return history
    return pd.concat({tickers[0]: history}, axis=1)


def _summarize_price_history(history: pd.DataFrame, tickers: Sequence[str]) -> pd.DataFrame:
    standardized = _standardize_download_frame(history, tickers)
    if standardized.empty:
        return pd.DataFrame(
            columns=["ticker", "close_price", "week52_high", "week52_low", "volume"]
        )

    closes = standardized.xs("Close", axis=1, level=1)
    highs = standardized.xs("High", axis=1, level=1)
    lows = standardized.xs("Low", axis=1, level=1)
    volumes = standardized.xs("Volume", axis=1, level=1)

    summary = pd.DataFrame(
        {
            "ticker": closes.columns,
            "close_price": closes.ffill().iloc[-1].reindex(closes.columns).to_numpy(),
            "week52_high": highs.max().reindex(closes.columns).to_numpy(),
            "week52_low": lows.min().reindex(closes.columns).to_numpy(),
            "volume": volumes.ffill().iloc[-1].reindex(closes.columns).to_numpy(),
        }
    )
    return summary


def _coerce_market_snapshot(fast_info: Any, info: dict[str, Any] | None = None) -> tuple[float | None, float | None]:
    info = info or {}
    market_cap = None
    shares = None

    for key in ("market_cap", "marketCap"):
        if hasattr(fast_info, "get") and fast_info.get(key) is not None:
            market_cap = float(fast_info.get(key))
            break
        if key in info and info[key] is not None:
            market_cap = float(info[key])
            break

    for key in ("shares", "shares_outstanding", "sharesOutstanding"):
        if hasattr(fast_info, "get") and fast_info.get(key) is not None:
            shares = float(fast_info.get(key))
            break
        if key in info and info[key] is not None:
            shares = float(info[key])
            break

    return market_cap, shares


def _fetch_market_snapshot(ticker: str) -> dict[str, float | str | None]:
    def operation() -> dict[str, float | str | None]:
        ticker_client = yf.Ticker(ticker)
        fast_info = ticker_client.fast_info
        info: dict[str, Any] = {}
        market_cap, shares = _coerce_market_snapshot(fast_info)
        if market_cap is None or shares is None:
            try:
                info = ticker_client.info
            except Exception:  # noqa: BLE001
                info = {}
            market_cap, shares = _coerce_market_snapshot(fast_info, info)
        return {
            "ticker": ticker,
            "market_cap": market_cap,
            "shares_outstanding_yf": shares,
        }

    return _retry_call(operation, operation_name=f"yfinance metadata for {ticker}")


def _fetch_market_snapshots(tickers: Sequence[str]) -> pd.DataFrame:
    snapshots: list[dict[str, float | str | None]] = []
    for ticker in tickers:
        try:
            snapshots.append(_fetch_market_snapshot(ticker))
        except Exception as exc:  # noqa: BLE001
            LOGGER.warning("Failed to fetch yfinance metadata for %s: %s", ticker, exc)
            snapshots.append(
                {
                    "ticker": ticker,
                    "market_cap": None,
                    "shares_outstanding_yf": None,
                }
            )
    return pd.DataFrame(snapshots)


def _finmind_headers(token: str | None) -> dict[str, str]:
    if not token:
        return {}
    return {"Authorization": f"Bearer {token}"}


def _fetch_finmind_dataset(
    dataset: str,
    *,
    token: str | None = None,
    stock_id: str | None = None,
    start_date: str | None = None,
    session: requests.Session | None = None,
) -> pd.DataFrame:
    request_session = session or requests.Session()
    params: dict[str, str] = {"dataset": dataset}
    if stock_id is not None:
        params["data_id"] = stock_id
    if start_date is not None:
        params["start_date"] = start_date

    def operation() -> pd.DataFrame:
        response = request_session.get(
            FINMIND_API_URL,
            params=params,
            headers=_finmind_headers(token),
            timeout=30,
        )
        response.raise_for_status()
        payload = response.json()
        if payload.get("status") not in {None, 200}:
            raise RuntimeError(f"FinMind returned {payload.get('status')}: {payload.get('msg')}")
        return pd.DataFrame(payload.get("data", []))

    return _retry_call(
        operation,
        operation_name=f"FinMind dataset {dataset} for {stock_id or 'all'}",
    )


def fetch_stock_universe(
    *,
    token: str | None = None,
    session: requests.Session | None = None,
) -> pd.DataFrame:
    finmind_token = token or os.getenv("FINMIND_TOKEN")
    stock_info = _fetch_finmind_dataset("TaiwanStockInfo", token=finmind_token, session=session)
    if stock_info.empty:
        raise RuntimeError("FinMind returned an empty TaiwanStockInfo dataset.")

    filtered = stock_info.copy()
    filtered["stock_id"] = filtered["stock_id"].astype(str)
    # Keep only 4-digit stock IDs (1000–9999): regular TWSE/TPEX common stocks.
    # Excludes ETFs (00xxx), warrants (02xxxx/03xxxx), and other structured products.
    filtered = filtered[filtered["stock_id"].str.fullmatch(r"[1-9]\d{3}", na=False)].copy()
    if "type" in filtered.columns:
        filtered["market_type"] = filtered["type"].fillna("").astype(str)
    else:
        filtered["market_type"] = ""
    filtered["ticker"] = filtered.apply(
        lambda row: _build_yfinance_ticker(row["stock_id"], row["market_type"]),
        axis=1,
    )
    filtered["exchange"] = filtered["market_type"].map(_market_type_to_exchange)
    if "industry_category" in filtered.columns:
        filtered["sector"] = filtered["industry_category"].fillna("未知")
    else:
        filtered["sector"] = "未知"

    # Exclude ETFs — they lack financial statements required for value investing analysis
    filtered = filtered[~filtered["sector"].str.contains("ETF", case=False, na=False)]

    universe = filtered[
        ["stock_id", "stock_name", "sector", "market_type", "exchange", "ticker"]
    ].drop_duplicates(subset=["stock_id"])
    return universe.sort_values("stock_id").reset_index(drop=True)


def fetch_prices(
    stock_info: pd.DataFrame | None = None,
    *,
    batch_size: int = DEFAULT_PRICE_BATCH_SIZE,
) -> pd.DataFrame:
    universe = stock_info.copy() if stock_info is not None else fetch_stock_universe()
    if universe.empty:
        return pd.DataFrame(
            columns=[
                "stock_id",
                "stock_name",
                "sector",
                "exchange",
                "ticker",
                "close_price",
                "week52_high",
                "week52_low",
                "market_cap",
                "volume",
                "shares_outstanding_yf",
            ]
        )

    price_batches: list[pd.DataFrame] = []
    tickers = universe["ticker"].tolist()
    for start in range(0, len(tickers), batch_size):
        batch_tickers = tickers[start : start + batch_size]

        def operation() -> pd.DataFrame:
            return yf.download(
                tickers=batch_tickers,
                period="1y",
                interval="1d",
                auto_adjust=False,
                progress=False,
                # Large Taiwan batches intermittently trip yfinance's local cache lock.
                # Single-threaded downloads are slower but materially more reliable.
                threads=False,
                group_by="ticker",
            )

        try:
            history = _retry_call(
                operation,
                operation_name=f"yfinance price batch {start // batch_size + 1}",
            )
        except Exception as exc:  # noqa: BLE001
            LOGGER.warning("Failed to fetch yfinance price batch starting at %s: %s", start, exc)
            continue

        price_summary = _summarize_price_history(history, batch_tickers)
        market_snapshots = _fetch_market_snapshots(batch_tickers)
        price_batches.append(price_summary.merge(market_snapshots, on="ticker", how="left"))

    if not price_batches:
        return pd.DataFrame(
            columns=[
                "stock_id",
                "stock_name",
                "sector",
                "exchange",
                "ticker",
                "close_price",
                "week52_high",
                "week52_low",
                "market_cap",
                "volume",
                "shares_outstanding_yf",
            ]
        )

    prices = pd.concat(price_batches, ignore_index=True)
    merged = universe.merge(prices, on="ticker", how="left")
    return merged[
        [
            "stock_id",
            "stock_name",
            "sector",
            "exchange",
            "ticker",
            "close_price",
            "week52_high",
            "week52_low",
            "market_cap",
            "volume",
            "shares_outstanding_yf",
        ]
    ]


def fetch_price_history(
    stock_info: pd.DataFrame,
    *,
    batch_size: int = DEFAULT_HISTORY_BATCH_SIZE,
) -> pd.DataFrame:
    if stock_info.empty:
        return pd.DataFrame(columns=["ticker", "date", "price"])

    history_batches: list[pd.DataFrame] = []
    tickers = stock_info["ticker"].tolist()
    for start in range(0, len(tickers), batch_size):
        batch_tickers = tickers[start : start + batch_size]

        def operation() -> pd.DataFrame:
            return yf.download(
                tickers=batch_tickers,
                period="5y",
                interval="3mo",
                auto_adjust=False,
                progress=False,
                # Keep historical batch downloads aligned with price-batch stability.
                threads=False,
                group_by="ticker",
            )

        try:
            history = _retry_call(
                operation,
                operation_name=f"yfinance history batch {start // batch_size + 1}",
            )
        except Exception as exc:  # noqa: BLE001
            LOGGER.warning(
                "Failed to fetch historical prices for batch starting at %s: %s",
                start,
                exc,
            )
            continue

        standardized = _standardize_download_frame(history, batch_tickers)
        if standardized.empty:
            continue

        closes = standardized.xs("Close", axis=1, level=1).ffill()
        batch_frame = closes.stack(future_stack=True).dropna().reset_index()
        batch_frame.columns = ["date", "ticker", "price"]
        history_batches.append(batch_frame)

    if not history_batches:
        return pd.DataFrame(columns=["ticker", "date", "price"])

    history_frame = pd.concat(history_batches, ignore_index=True)
    history_frame["date"] = pd.to_datetime(history_frame["date"])
    return history_frame


def _pivot_statement(statement: pd.DataFrame) -> pd.DataFrame:
    if statement.empty:
        return pd.DataFrame()

    pivoted = (
        statement.assign(date=pd.to_datetime(statement["date"]), value=pd.to_numeric(statement["value"]))
        .pivot_table(index="date", columns="type", values="value", aggfunc="last")
        .sort_index()
    )
    return pivoted


def _latest_report_per_year(statement: pd.DataFrame) -> pd.DataFrame:
    if statement.empty:
        return statement
    yearly = (
        statement.assign(report_year=statement.index.year)
        .groupby("report_year", group_keys=False)
        .tail(1)
        .drop(columns=["report_year"])
    )
    return yearly


def _first_available_value(row: pd.Series, candidates: Sequence[str]) -> float | None:
    for candidate in candidates:
        if candidate in row.index and pd.notna(row[candidate]):
            return float(row[candidate])
    return None


def _first_available_series(frame: pd.DataFrame, candidates: Sequence[str]) -> pd.Series:
    for candidate in candidates:
        if candidate in frame.columns:
            return pd.to_numeric(frame[candidate], errors="coerce")
    return pd.Series(index=frame.index, dtype="float64")


def _series_to_fixed_columns(values: pd.Series, *, size: int, prefix: str) -> dict[str, float | None]:
    tail_values = values.dropna().tail(size).tolist()
    padded_values: list[float | None] = [None] * (size - len(tail_values)) + [
        float(value) for value in tail_values
    ]
    return {
        f"{prefix}_{index + 1}": padded_values[index]
        for index in range(size)
    }


def _summarize_financials(
    stock_id: str,
    balance_sheet: pd.DataFrame,
    income_statement: pd.DataFrame,
    cash_flow_statement: pd.DataFrame,
) -> dict[str, Any]:
    balance = _pivot_statement(balance_sheet)
    income = _pivot_statement(income_statement)
    cash_flow = _pivot_statement(cash_flow_statement)

    latest_balance = balance.iloc[-1] if not balance.empty else pd.Series(dtype="float64")
    latest_income = income.iloc[-1] if not income.empty else pd.Series(dtype="float64")
    latest_cash_flow = cash_flow.iloc[-1] if not cash_flow.empty else pd.Series(dtype="float64")

    yearly_income = _latest_report_per_year(income)
    yearly_cash_flow = _latest_report_per_year(cash_flow)

    eps_series = _first_available_series(yearly_income, EPS_TYPES)
    ocf_series = _first_available_series(yearly_cash_flow, OPERATING_CASH_FLOW_TYPES)

    current_assets = _first_available_value(latest_balance, CURRENT_ASSET_TYPES)
    total_liabilities = _first_available_value(latest_balance, TOTAL_LIABILITY_TYPES)
    current_liabilities = _first_available_value(latest_balance, CURRENT_LIABILITY_TYPES)
    shareholder_equity = _first_available_value(latest_balance, SHAREHOLDER_EQUITY_TYPES)
    shares_outstanding = _first_available_value(latest_income, SHARES_OUTSTANDING_TYPES)
    operating_income = _first_available_value(latest_income, OPERATING_INCOME_TYPES)
    finance_costs = _first_available_value(latest_income, FINANCE_COST_TYPES)
    operating_cash_flow = _first_available_value(latest_cash_flow, OPERATING_CASH_FLOW_TYPES)

    capital_expenditure_value = _first_available_value(latest_cash_flow, CAPEX_TYPES)
    capital_expenditure = abs(capital_expenditure_value) if capital_expenditure_value is not None else None

    payload: dict[str, Any] = {
        "stock_id": stock_id,
        "report_date": balance.index.max().isoformat() if not balance.empty else None,
        "current_assets": current_assets,
        "total_liabilities": total_liabilities,
        "current_liabilities": current_liabilities,
        "shareholder_equity": shareholder_equity,
        "shares_outstanding": shares_outstanding,
        "operating_income": operating_income,
        "finance_costs": finance_costs,
        "operating_cash_flow": operating_cash_flow,
        "capital_expenditure": capital_expenditure,
    }
    payload.update(_series_to_fixed_columns(eps_series, size=5, prefix="eps_year"))
    payload.update(_series_to_fixed_columns(ocf_series, size=3, prefix="operating_cash_flow_year"))
    return payload


def fetch_financials(
    stock_info: pd.DataFrame | None = None,
    *,
    token: str | None = None,
    session: requests.Session | None = None,
) -> pd.DataFrame:
    finmind_token = token or os.getenv("FINMIND_TOKEN")
    if not finmind_token:
        raise EnvironmentError("FINMIND_TOKEN is required to fetch financial statements.")

    universe = stock_info.copy() if stock_info is not None else fetch_stock_universe(token=finmind_token)
    if universe.empty:
        return pd.DataFrame(
            columns=[
                "stock_id",
                "report_date",
                "current_assets",
                "total_liabilities",
                "current_liabilities",
                "shareholder_equity",
                "shares_outstanding",
                "operating_income",
                "finance_costs",
                "operating_cash_flow",
                "capital_expenditure",
                "eps_year_1",
                "eps_year_2",
                "eps_year_3",
                "eps_year_4",
                "eps_year_5",
                "operating_cash_flow_year_1",
                "operating_cash_flow_year_2",
                "operating_cash_flow_year_3",
            ]
        )

    start_date = (date.today() - timedelta(days=DEFAULT_FINANCIAL_LOOKBACK_DAYS)).isoformat()
    request_session = session or requests.Session()
    financial_rows: list[dict[str, Any]] = []

    for stock_id in universe["stock_id"].astype(str):
        try:
            balance_sheet = _fetch_finmind_dataset(
                "TaiwanStockBalanceSheet",
                token=finmind_token,
                stock_id=stock_id,
                start_date=start_date,
                session=request_session,
            )
            income_statement = _fetch_finmind_dataset(
                "TaiwanStockFinancialStatements",
                token=finmind_token,
                stock_id=stock_id,
                start_date=start_date,
                session=request_session,
            )
            cash_flow_statement = _fetch_finmind_dataset(
                "TaiwanStockCashFlowsStatement",
                token=finmind_token,
                stock_id=stock_id,
                start_date=start_date,
                session=request_session,
            )
        except Exception as exc:  # noqa: BLE001
            LOGGER.warning("Failed to fetch FinMind statements for %s: %s", stock_id, exc)
            continue

        financial_rows.append(
            _summarize_financials(
                stock_id=stock_id,
                balance_sheet=balance_sheet,
                income_statement=income_statement,
                cash_flow_statement=cash_flow_statement,
            )
        )

    if not financial_rows:
        return pd.DataFrame(
            columns=[
                "stock_id",
                "report_date",
                "current_assets",
                "total_liabilities",
                "current_liabilities",
                "shareholder_equity",
                "shares_outstanding",
                "operating_income",
                "finance_costs",
                "operating_cash_flow",
                "capital_expenditure",
                "eps_year_1",
                "eps_year_2",
                "eps_year_3",
                "eps_year_4",
                "eps_year_5",
                "operating_cash_flow_year_1",
                "operating_cash_flow_year_2",
                "operating_cash_flow_year_3",
            ]
        )
    return pd.DataFrame(financial_rows)


def fetch_market_indicators() -> dict[str, float | None]:
    tickers = ["^TWII", "^VIX"]

    def operation() -> pd.DataFrame:
        return yf.download(
            tickers=tickers,
            period="5d",
            interval="1d",
            auto_adjust=False,
            progress=False,
            threads=True,
            group_by="ticker",
        )

    try:
        history = _retry_call(operation, operation_name="market indicators")
    except Exception as exc:  # noqa: BLE001
        LOGGER.warning("Failed to fetch market indicators: %s", exc)
        return {"taiex_index": None, "vix": None}

    standardized = _standardize_download_frame(history, tickers)
    if standardized.empty:
        return {"taiex_index": None, "vix": None}

    closes = standardized.xs("Close", axis=1, level=1).ffill()
    latest = closes.iloc[-1]
    return {
        "taiex_index": float(latest.get("^TWII")) if pd.notna(latest.get("^TWII")) else None,
        "vix": float(latest.get("^VIX")) if pd.notna(latest.get("^VIX")) else None,
    }

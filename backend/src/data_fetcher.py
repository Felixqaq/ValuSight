from __future__ import annotations

import json
import logging
import os
import re
import time
import warnings
from pathlib import Path
from typing import Any, Callable, Sequence

import pandas as pd
import requests
import urllib3
import yfinance as yf

LOGGER = logging.getLogger(__name__)

TWSE_OPENAPI_URL = "https://openapi.twse.com.tw/v1"
TPEX_OPENAPI_URL = "https://www.tpex.org.tw/openapi/v1"
FINMIND_API_URL = "https://api.finmindtrade.com/api/v4/data"
INSECURE_OPENAPI_HOSTS = frozenset({"openapi.twse.com.tw", "www.tpex.org.tw"})
RETRY_DELAYS_SECONDS: tuple[float, ...] = (1.0, 2.0, 4.0)
DEFAULT_PRICE_BATCH_SIZE = 100
DEFAULT_HISTORY_BATCH_SIZE = 50
DEFAULT_REQUEST_TIMEOUT_SECONDS = 30
DEFAULT_PRICE_HISTORY_PERIOD = "1y"
DEFAULT_PRICE_HISTORY_INTERVAL = "1mo"
DEFAULT_PILOT_LOOKBACK_MONTHS = 15
DEFAULT_PILOT_STATEMENT_PERIODS = 4
DEFAULT_PILOT_MONTHLY_REVENUE_POINTS = 12
DEFAULT_FINANCIAL_HISTORY_YEARS = 5
FINANCIAL_SECTOR_CODE = "17"
FINMIND_TOKEN_ENV_VAR = "FINMIND_TOKEN"
FINMIND_FALLBACK_FIELDS: tuple[str, ...] = (
    "report_date",
    "total_liabilities",
    "shareholder_equity",
    "operating_income",
    "finance_costs",
    "eps_year_1",
    "operating_cash_flow",
    "capital_expenditure",
)

EPS_CACHE_PATH = Path(__file__).resolve().parent.parent / "data" / "eps_history_cache.json"
STOCK_UNIVERSE_CACHE_PATH = Path(__file__).resolve().parent.parent / "data" / "stock_universe_cache.json"

COMMON_STOCK_ID_PATTERN = re.compile(r"[1-9]\d{3}")
NULL_LIKE_STRINGS = frozenset(
    {
        "",
        "-",
        "--",
        "---",
        "nan",
        "n/a",
        "na",
        "null",
        "none",
    }
)
DATE_SORT_FALLBACK = pd.Timestamp("1900-01-01")

UNIVERSE_COLUMNS = [
    "stock_id",
    "stock_name",
    "sector",
    "market_type",
    "exchange",
    "ticker",
    "shares_issued",
]
FINANCIAL_COLUMNS = [
    "stock_id",
    "report_date",
    "current_assets",
    "current_liabilities",
    "total_assets",
    "total_liabilities",
    "shareholder_equity",
    "retained_earnings",
    "shares_outstanding",
    "revenue",
    "operating_income",
    "ebit",
    "finance_costs",
    "eps_year_1",
    "eps_year_2",
    "eps_year_3",
    "eps_year_4",
    "eps_year_5",
    "operating_cash_flow",
    "capital_expenditure",
    "operating_cash_flow_year_1",
    "operating_cash_flow_year_2",
    "operating_cash_flow_year_3",
]
VALUATION_COLUMNS = ["stock_id", "pe_ratio", "pb_ratio", "dividend_yield"]
PILOT_DETAIL_COLUMNS = ["financial_statements", "monthly_revenue"]

STOCK_UNIVERSE_ENDPOINTS: tuple[dict[str, str], ...] = (
    {
        "base_url": TWSE_OPENAPI_URL,
        "path": "/opendata/t187ap03_L",
        "exchange": "TWSE",
        "market_type": "twse",
        "stock_id_column": "公司代號",
        "stock_name_column": "公司名稱",
        "sector_column": "產業別",
        "shares_issued_column": "已發行普通股數或TDR原股發行股數",
    },
    {
        "base_url": TPEX_OPENAPI_URL,
        "path": "/mopsfin_t187ap03_O",
        "exchange": "TPEX",
        "market_type": "tpex",
        "stock_id_column": "SecuritiesCompanyCode",
        "stock_name_column": "CompanyName",
        "sector_column": "SecuritiesIndustryCode",
        "shares_issued_column": "IssueShares",
    },
)
BALANCE_SHEET_ENDPOINTS: tuple[dict[str, str], ...] = (
    {"base_url": TWSE_OPENAPI_URL, "path": "/opendata/t187ap07_L_ci", "industry": "general"},
    {"base_url": TWSE_OPENAPI_URL, "path": "/opendata/t187ap07_L_basi", "industry": "financial"},
    {"base_url": TWSE_OPENAPI_URL, "path": "/opendata/t187ap07_L_ins", "industry": "insurance"},
    {"base_url": TPEX_OPENAPI_URL, "path": "/mopsfin_t187ap07_O_ci", "industry": "general"},
    {"base_url": TPEX_OPENAPI_URL, "path": "/mopsfin_t187ap07_O_basi", "industry": "financial"},
)
INCOME_STATEMENT_ENDPOINTS: tuple[dict[str, str], ...] = (
    {"base_url": TWSE_OPENAPI_URL, "path": "/opendata/t187ap06_L_ci", "industry": "general"},
    {"base_url": TWSE_OPENAPI_URL, "path": "/opendata/t187ap06_L_basi", "industry": "financial"},
    {"base_url": TWSE_OPENAPI_URL, "path": "/opendata/t187ap06_L_ins", "industry": "insurance"},
    {"base_url": TPEX_OPENAPI_URL, "path": "/mopsfin_t187ap06_O_ci", "industry": "general"},
    {"base_url": TPEX_OPENAPI_URL, "path": "/mopsfin_t187ap06_O_basi", "industry": "financial"},
)
VALUATION_ENDPOINTS: tuple[dict[str, str], ...] = (
    {
        "base_url": TWSE_OPENAPI_URL,
        "path": "/exchangeReport/BWIBBU_ALL",
        "stock_id_column": "Code",
        "pe_ratio_column": "PEratio",
        "pb_ratio_column": "PBratio",
        "dividend_yield_column": "DividendYield",
    },
    {
        "base_url": TPEX_OPENAPI_URL,
        "path": "/tpex_mainboard_peratio_analysis",
        "stock_id_column": "SecuritiesCompanyCode",
        "pe_ratio_column": "PriceEarningRatio",
        "pb_ratio_column": "PriceBookRatio",
        "dividend_yield_column": "YieldRatio",
    },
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

    return pd.DataFrame(
        {
            "ticker": closes.columns,
            "close_price": closes.ffill().iloc[-1].reindex(closes.columns).to_numpy(),
            "week52_high": highs.max().reindex(closes.columns).to_numpy(),
            "week52_low": lows.min().reindex(closes.columns).to_numpy(),
            "volume": volumes.ffill().iloc[-1].reindex(closes.columns).to_numpy(),
        }
    )


def _coerce_market_snapshot(
    fast_info: Any,
    info: dict[str, Any] | None = None,
) -> tuple[float | None, float | None]:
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


def _fetch_openapi_dataset(
    base_url: str,
    path: str,
    *,
    session: requests.Session | None = None,
) -> pd.DataFrame:
    request_session = session or requests.Session()
    verify_tls = not any(host in base_url for host in INSECURE_OPENAPI_HOSTS)

    def operation() -> pd.DataFrame:
        with warnings.catch_warnings():
            if not verify_tls:
                warnings.simplefilter("ignore", urllib3.exceptions.InsecureRequestWarning)
            response = request_session.get(
                f"{base_url}{path}",
                timeout=DEFAULT_REQUEST_TIMEOUT_SECONDS,
                verify=verify_tls,
            )
        response.raise_for_status()
        payload = response.json()
        if isinstance(payload, list):
            return pd.DataFrame(payload)
        if isinstance(payload, dict):
            if isinstance(payload.get("data"), list):
                return pd.DataFrame(payload["data"])
            return pd.DataFrame([payload])
        raise RuntimeError(f"Unexpected OpenAPI payload type for {path}: {type(payload)!r}")

    return _retry_call(operation, operation_name=f"OpenAPI {path}")


def _fetch_finmind_dataset(
    dataset: str,
    *,
    data_id: str,
    start_date: str,
    session: requests.Session | None = None,
) -> pd.DataFrame:
    request_session = session or requests.Session()

    def operation() -> pd.DataFrame:
        params = {
            "dataset": dataset,
            "data_id": data_id,
            "start_date": start_date,
        }
        token = _to_text(os.getenv(FINMIND_TOKEN_ENV_VAR))
        if token is not None:
            params["token"] = token

        response = request_session.get(
            FINMIND_API_URL,
            params=params,
            timeout=DEFAULT_REQUEST_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        payload = response.json()
        data = payload.get("data")
        if not isinstance(data, list):
            raise RuntimeError(
                f"Unexpected FinMind payload for {dataset}: {type(payload)!r}"
            )
        return pd.DataFrame(data)

    return _retry_call(operation, operation_name=f"FinMind {dataset} {data_id}")


def _to_text(value: Any) -> str | None:
    if value is None or pd.isna(value):
        return None
    text = str(value).strip()
    if text.casefold() in NULL_LIKE_STRINGS:
        return None
    return text or None


def _to_float(value: Any) -> float | None:
    if value is None or pd.isna(value):
        return None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)

    text = _to_text(value)
    if text is None:
        return None

    normalized = text.replace(",", "").replace("，", "").replace("%", "")
    if normalized.startswith("(") and normalized.endswith(")"):
        normalized = f"-{normalized[1:-1]}"

    try:
        return float(normalized)
    except ValueError:
        return None


def _to_int(value: Any) -> int | None:
    numeric = _to_float(value)
    if numeric is None:
        return None
    return int(numeric)


def _parse_report_date(value: Any) -> pd.Timestamp:
    text = _to_text(value)
    if text is None:
        return pd.NaT

    normalized = text.replace(".", "/").replace("-", "/")
    delimited_match = re.fullmatch(r"(\d{2,4})/(\d{1,2})/(\d{1,2})", normalized)
    if delimited_match:
        year = int(delimited_match.group(1))
        month = int(delimited_match.group(2))
        day = int(delimited_match.group(3))
        if year < 1911:
            year += 1911
        try:
            return pd.Timestamp(year=year, month=month, day=day)
        except ValueError:
            return pd.NaT

    digits = re.sub(r"\D", "", text)
    if len(digits) == 8:
        year = int(digits[:4])
        month = int(digits[4:6])
        day = int(digits[6:8])
        try:
            return pd.Timestamp(year=year, month=month, day=day)
        except ValueError:
            return pd.NaT
    if len(digits) == 7:
        year = int(digits[:3]) + 1911
        month = int(digits[3:5])
        day = int(digits[5:7])
        try:
            return pd.Timestamp(year=year, month=month, day=day)
        except ValueError:
            return pd.NaT

    parsed = pd.to_datetime(text, errors="coerce")
    if pd.isna(parsed):
        return pd.NaT
    return parsed.normalize()


def _first_text(row: pd.Series, candidates: Sequence[str]) -> str | None:
    for candidate in candidates:
        text = _to_text(row.get(candidate))
        if text is not None:
            return text
    return None


def _first_number(row: pd.Series, candidates: Sequence[str]) -> float | None:
    for candidate in candidates:
        numeric = _to_float(row.get(candidate))
        if numeric is not None:
            return numeric
    return None


def _numeric_column(frame: pd.DataFrame, column: str) -> pd.Series:
    if column in frame.columns:
        return pd.to_numeric(frame[column], errors="coerce")
    return pd.Series(index=frame.index, dtype="float64")


def _annualize_eps(eps_raw: float | None, season: int | None) -> float | None:
    if eps_raw is None:
        return None
    if season in {1, 2, 3}:
        return eps_raw * (4.0 / float(season))
    return eps_raw


def _quarter_from_report_date(value: pd.Timestamp | Any) -> int | None:
    timestamp = pd.to_datetime(value, errors="coerce")
    if pd.isna(timestamp):
        return None
    return ((int(timestamp.month) - 1) // 3) + 1


def _default_eps_history_start_date() -> str:
    """Return start date covering DEFAULT_FINANCIAL_HISTORY_YEARS + 1 full calendar years."""
    cutoff = (
        pd.Timestamp.now("UTC").normalize() - pd.DateOffset(years=DEFAULT_FINANCIAL_HISTORY_YEARS + 1)
    ).replace(month=1, day=1)
    return cutoff.strftime("%Y-%m-%d")


def _default_pilot_start_date() -> str:
    # Pull a small buffer beyond 12 months so we can still trim to the latest 4 reported quarters.
    lookback_anchor = (
        pd.Timestamp.now("UTC").normalize() - pd.DateOffset(months=DEFAULT_PILOT_LOOKBACK_MONTHS)
    ).replace(day=1)
    return lookback_anchor.strftime("%Y-%m-%d")


def _limit_frame_to_latest_dates(
    raw: pd.DataFrame,
    *,
    max_dates: int,
    date_column: str = "date",
) -> pd.DataFrame:
    if raw.empty or max_dates <= 0 or date_column not in raw.columns:
        return raw.copy()

    limited = raw.copy()
    limited[date_column] = pd.to_datetime(limited[date_column], errors="coerce")
    limited = limited.dropna(subset=[date_column]).copy()
    if limited.empty:
        return limited

    latest_dates = limited[date_column].drop_duplicates().sort_values().tail(max_dates)
    limited = limited[limited[date_column].isin(latest_dates)].copy()
    return limited.sort_values(date_column).reset_index(drop=True)


def _empty_financial_snapshot_frame(*, include_detail_columns: bool = False) -> pd.DataFrame:
    columns = ["stock_id", *FINANCIAL_COLUMNS[1:]]
    if include_detail_columns:
        columns.extend(PILOT_DETAIL_COLUMNS)
    return pd.DataFrame(columns=columns)


def _prepare_finmind_statement_frame(raw: pd.DataFrame) -> pd.DataFrame:
    if raw.empty:
        return pd.DataFrame(columns=["date", "stock_id", "type", "value", "origin_name"])

    prepared = raw.copy()
    prepared["date"] = pd.to_datetime(prepared["date"], errors="coerce")
    prepared = prepared.dropna(subset=["date"]).copy()
    prepared["type"] = prepared["type"].map(_to_text)
    prepared["origin_name"] = prepared["origin_name"].map(_to_text)
    prepared["value"] = prepared["value"].map(_to_float)
    prepared = prepared.dropna(subset=["type"]).copy()
    prepared = prepared[~prepared["type"].str.endswith("_per", na=False)]
    return prepared.sort_values(["date", "type"]).reset_index(drop=True)


def _extract_finmind_latest_value(
    raw: pd.DataFrame,
    *,
    candidate_types: Sequence[str],
    candidate_names: Sequence[str] = (),
) -> tuple[pd.Timestamp | pd.NaT, float | None]:
    if raw.empty:
        return pd.NaT, None

    frame = _prepare_finmind_statement_frame(raw)
    if frame.empty:
        return pd.NaT, None

    latest_date = frame["date"].max()
    mask = frame["type"].isin(candidate_types)
    if candidate_names:
        mask = mask | frame["origin_name"].isin(candidate_names)

    latest_match = frame[mask & frame["date"].eq(latest_date)]
    if not latest_match.empty:
        return latest_date, _to_float(latest_match.iloc[-1]["value"])

    any_match = frame[mask]
    if any_match.empty:
        return latest_date, None
    latest_row = any_match.sort_values("date").iloc[-1]
    return pd.to_datetime(latest_row["date"], errors="coerce"), _to_float(latest_row["value"])


def _build_finmind_statement_table(raw: pd.DataFrame, *, title: str) -> dict[str, Any] | None:
    frame = _prepare_finmind_statement_frame(raw)
    if frame.empty:
        return None

    periods = [
        timestamp.strftime("%Y-%m-%d")
        for timestamp in frame["date"].drop_duplicates().sort_values().tolist()
    ]
    order_lookup = {
        statement_type: index
        for index, statement_type in enumerate(frame["type"].drop_duplicates().tolist())
    }
    labels = frame.drop_duplicates("type").set_index("type")["origin_name"].to_dict()
    pivot = frame.pivot_table(index="type", columns="date", values="value", aggfunc="last")
    pivot = pivot.reindex(sorted(pivot.index, key=lambda value: order_lookup.get(value, 0)))
    pivot = pivot.sort_index(axis=1)

    rows = [
        {
            "key": str(statement_type),
            "label": labels.get(statement_type) or str(statement_type),
            "values": [
                None if pd.isna(value) else float(value)
                for value in pivot.loc[statement_type].tolist()
            ],
        }
        for statement_type in pivot.index
    ]

    return {
        "title": title,
        "periods": periods,
        "rows": rows,
    }


def _yf_extract_latest(stmt: pd.DataFrame | None, *candidates: str) -> float | None:
    if stmt is None or stmt.empty:
        return None
    for field in candidates:
        if field in stmt.index:
            series = pd.to_numeric(stmt.loc[field], errors="coerce").dropna()
            if not series.empty:
                return float(series.iloc[0])
    return None


def _build_yfinance_statement_table(
    stmt: pd.DataFrame | None, *, title: str
) -> dict[str, Any] | None:
    if stmt is None or stmt.empty:
        return None
    cols = list(stmt.columns)
    periods = [
        col.strftime("%Y-%m-%d") if hasattr(col, "strftime") else str(col)
        for col in reversed(cols)
    ]
    rows = [
        {
            "key": str(field),
            "label": str(field),
            "values": [
                None if pd.isna(v) else float(v)
                for v in reversed(stmt.loc[field].tolist())
            ],
        }
        for field in stmt.index
        if not stmt.loc[field].isna().all()
    ]
    return {"title": title, "periods": periods, "rows": rows}


def _build_yfinance_snapshot_row(
    stock_id: str,
    income: pd.DataFrame | None,
    balance: pd.DataFrame | None,
    cashflow: pd.DataFrame | None,
) -> dict[str, Any]:
    report_date: str | None = None
    if income is not None and not income.empty:
        ts = pd.to_datetime(income.columns[0], errors="coerce")
        if pd.notna(ts):
            report_date = ts.strftime("%Y-%m-%d")

    eps_raw = _yf_extract_latest(income, "Basic EPS", "Diluted EPS")
    report_ts = pd.to_datetime(report_date, errors="coerce") if report_date else None
    season = _quarter_from_report_date(report_ts) if report_ts is not None else None
    capex_raw = _yf_extract_latest(cashflow, "Capital Expenditure")

    return {
        "stock_id": stock_id,
        "report_date": report_date,
        "current_assets": _yf_extract_latest(balance, "Current Assets"),
        "current_liabilities": _yf_extract_latest(balance, "Current Liabilities"),
        "total_assets": _yf_extract_latest(balance, "Total Assets"),
        "total_liabilities": _yf_extract_latest(
            balance, "Total Liabilities Net Minority Interest", "Total Liabilities"
        ),
        "shareholder_equity": _yf_extract_latest(
            balance, "Stockholders Equity", "Common Stock Equity"
        ),
        "retained_earnings": _yf_extract_latest(balance, "Retained Earnings"),
        "shares_outstanding": None,
        "revenue": _yf_extract_latest(income, "Total Revenue"),
        "operating_income": _yf_extract_latest(income, "Operating Income"),
        "ebit": _yf_extract_latest(income, "EBIT", "Operating Income"),
        "finance_costs": _yf_extract_latest(income, "Interest Expense"),
        "eps_year_1": _annualize_eps(eps_raw, season),
        "eps_year_2": None,
        "eps_year_3": None,
        "eps_year_4": None,
        "eps_year_5": None,
        "operating_cash_flow": _yf_extract_latest(cashflow, "Operating Cash Flow"),
        "capital_expenditure": abs(capex_raw) if capex_raw is not None else None,
        "operating_cash_flow_year_1": None,
        "operating_cash_flow_year_2": None,
        "operating_cash_flow_year_3": None,
    }


def _fetch_yfinance_eps_history_frame(
    stock_id: str,
    market_type: str | None = None,
) -> pd.DataFrame:
    ticker_symbol = _build_yfinance_ticker(stock_id, market_type)
    try:
        income = yf.Ticker(ticker_symbol).income_stmt  # annual, columns = dates newest first
    except Exception as exc:  # noqa: BLE001
        LOGGER.warning("yfinance income_stmt failed for %s: %s", ticker_symbol, exc)
        return pd.DataFrame()

    if income is None or income.empty:
        return pd.DataFrame()

    eps_row = None
    for label in ("Basic EPS", "Diluted EPS"):
        if label in income.index:
            eps_row = income.loc[label]
            break

    if eps_row is None:
        return pd.DataFrame()

    rows = []
    for date_col in income.columns:
        report_date = pd.to_datetime(date_col, errors="coerce")
        if pd.isna(report_date):
            continue
        rows.append({
            "stock_id": stock_id,
            "report_date": report_date,
            "fiscal_year": int(report_date.year),
            "season": 4,
            "revenue": None,
            "operating_income": None,
            "ebit": None,
            "eps_raw": _to_float(eps_row.get(date_col)),
        })

    return pd.DataFrame(rows) if rows else pd.DataFrame()


def _fetch_yfinance_financial_snapshot(
    stock_id: str,
    market_type: str | None = None,
) -> pd.DataFrame:
    ticker_symbol = _build_yfinance_ticker(stock_id, market_type)
    try:
        t = yf.Ticker(ticker_symbol)
        income = t.income_stmt
        balance = t.balance_sheet
        cashflow = t.cash_flow
    except Exception as exc:  # noqa: BLE001
        LOGGER.debug("yfinance financials unavailable for %s: %s", ticker_symbol, exc)
        return _empty_financial_snapshot_frame()

    row = _build_yfinance_snapshot_row(stock_id, income, balance, cashflow)
    return pd.DataFrame([row], columns=["stock_id", *FINANCIAL_COLUMNS[1:]])


def _fetch_yfinance_pilot_financial_detail(
    stock_id: str,
    market_type: str | None = None,
) -> pd.DataFrame:
    ticker_symbol = _build_yfinance_ticker(stock_id, market_type)
    try:
        t = yf.Ticker(ticker_symbol)
        income = t.income_stmt
        balance = t.balance_sheet
        cashflow = t.cash_flow
    except Exception as exc:  # noqa: BLE001
        LOGGER.warning("yfinance pilot financials unavailable for %s: %s", ticker_symbol, exc)
        return _empty_financial_snapshot_frame(include_detail_columns=True)

    row = _build_yfinance_snapshot_row(stock_id, income, balance, cashflow)
    row["financial_statements"] = {
        "income_statement": _build_yfinance_statement_table(income, title="年度綜合損益表"),
        "balance_sheet": _build_yfinance_statement_table(balance, title="年度資產負債表"),
        "cash_flow_statement": _build_yfinance_statement_table(cashflow, title="年度現金流量表"),
    }
    row["monthly_revenue"] = []
    return pd.DataFrame([row])


def _build_finmind_monthly_revenue(raw: pd.DataFrame) -> list[dict[str, Any]]:
    if raw.empty:
        return []

    frame = raw.copy()
    frame["date"] = pd.to_datetime(frame["date"], errors="coerce")
    frame["revenue"] = frame["revenue"].map(_to_float)
    frame["revenue_year"] = frame["revenue_year"].map(_to_int)
    frame["revenue_month"] = frame["revenue_month"].map(_to_int)
    frame = frame.dropna(subset=["date"]).sort_values("date")

    return [
        {
            "date": pd.to_datetime(row["date"]).strftime("%Y-%m-%d"),
            "revenue": _to_float(row.get("revenue")),
            "revenue_year": _to_int(row.get("revenue_year")),
            "revenue_month": _to_int(row.get("revenue_month")),
        }
        for _, row in frame.iterrows()
    ]


def _build_finmind_financial_snapshot_row(
    stock_id: str,
    *,
    income_raw: pd.DataFrame,
    balance_raw: pd.DataFrame,
    cash_raw: pd.DataFrame,
) -> dict[str, Any]:
    income_date, operating_income = _extract_finmind_latest_value(
        income_raw,
        candidate_types=(
            "OperatingIncome",
            "PreTaxIncome",
            "IncomeBeforeTaxFromContinuingOperations",
        ),
        candidate_names=(
            "營業利益（損失）",
            "繼續營業單位稅前損益",
            "本期稅前淨利（淨損）",
            "繼續營業單位稅前淨利（淨損）",
            "稅前淨利（淨損）",
        ),
    )
    _, revenue = _extract_finmind_latest_value(
        income_raw,
        candidate_types=("Revenue",),
        candidate_names=("營業收入", "淨收益"),
    )
    _, eps_raw = _extract_finmind_latest_value(
        income_raw,
        candidate_types=("EPS",),
    )
    _, finance_costs = _extract_finmind_latest_value(
        income_raw,
        candidate_types=("FinanceCosts", "InterestExpense"),
        candidate_names=("財務成本淨額", "利息費用"),
    )
    if finance_costs is None:
        _, finance_costs = _extract_finmind_latest_value(
            cash_raw,
            candidate_types=("InterestExpense",),
            candidate_names=("利息費用",),
        )

    balance_date, current_assets = _extract_finmind_latest_value(
        balance_raw,
        candidate_types=("CurrentAssets",),
        candidate_names=("流動資產合計", "流動資產"),
    )
    _, current_liabilities = _extract_finmind_latest_value(
        balance_raw,
        candidate_types=("CurrentLiabilities",),
        candidate_names=("流動負債合計", "流動負債"),
    )
    _, total_assets = _extract_finmind_latest_value(
        balance_raw,
        candidate_types=("TotalAssets",),
        candidate_names=("資產總計", "資產總額"),
    )
    _, total_liabilities = _extract_finmind_latest_value(
        balance_raw,
        candidate_types=("Liabilities", "TotalLiabilities"),
        candidate_names=("負債總額", "負債總計", "負債總"),
    )
    _, shareholder_equity = _extract_finmind_latest_value(
        balance_raw,
        candidate_types=("Equity", "EquityAttributableToOwnersOfParent"),
        candidate_names=("權益總額", "權益總計", "歸屬於母公司業主之權益合計"),
    )
    _, retained_earnings = _extract_finmind_latest_value(
        balance_raw,
        candidate_types=("RetainedEarnings", "UnappropriatedRetainedEarningsAaccumulatedDeficit"),
        candidate_names=("保留盈餘", "未分配盈餘"),
    )
    cash_date, operating_cash_flow = _extract_finmind_latest_value(
        cash_raw,
        candidate_types=(
            "CashFlowsFromOperatingActivities",
            "NetCashInflowFromOperatingActivities",
        ),
        candidate_names=("營業活動之淨現金流入（流出）", "營業活動之淨現金流入"),
    )
    _, capital_expenditure_raw = _extract_finmind_latest_value(
        cash_raw,
        candidate_types=("PropertyAndPlantAndEquipment",),
        candidate_names=("取得不動產、廠房及設備",),
    )

    latest_report_date = (
        pd.Series(
            [
                pd.to_datetime(income_date, errors="coerce"),
                pd.to_datetime(balance_date, errors="coerce"),
                pd.to_datetime(cash_date, errors="coerce"),
            ]
        )
        .dropna()
        .max()
    )
    report_date = (
        pd.to_datetime(latest_report_date, errors="coerce").strftime("%Y-%m-%d")
        if pd.notna(latest_report_date)
        else None
    )

    return {
        "stock_id": stock_id,
        "report_date": report_date,
        "current_assets": current_assets,
        "current_liabilities": current_liabilities,
        "total_assets": total_assets,
        "total_liabilities": total_liabilities,
        "shareholder_equity": shareholder_equity,
        "retained_earnings": retained_earnings,
        "shares_outstanding": None,
        "revenue": revenue,
        "operating_income": operating_income,
        "ebit": operating_income,
        "finance_costs": finance_costs,
        "eps_year_1": _annualize_eps(eps_raw, _quarter_from_report_date(income_date)),
        "eps_year_2": None,
        "eps_year_3": None,
        "eps_year_4": None,
        "eps_year_5": None,
        "operating_cash_flow": operating_cash_flow,
        "capital_expenditure": abs(capital_expenditure_raw) if capital_expenditure_raw is not None else None,
        "operating_cash_flow_year_1": None,
        "operating_cash_flow_year_2": None,
        "operating_cash_flow_year_3": None,
    }


def _fetch_finmind_financial_fallback(
    stock_id: str,
    *,
    session: requests.Session | None = None,
    start_date: str | None = None,
) -> pd.DataFrame:
    normalized_stock_id = _to_text(stock_id)
    if normalized_stock_id is None or COMMON_STOCK_ID_PATTERN.fullmatch(normalized_stock_id) is None:
        return _empty_financial_snapshot_frame()

    start_date = start_date or _default_pilot_start_date()
    request_session = session or requests.Session()
    income_raw = _limit_frame_to_latest_dates(
        _fetch_finmind_dataset(
            "TaiwanStockFinancialStatements",
            data_id=normalized_stock_id,
            start_date=start_date,
            session=request_session,
        ),
        max_dates=DEFAULT_PILOT_STATEMENT_PERIODS,
    )
    balance_raw = _limit_frame_to_latest_dates(
        _fetch_finmind_dataset(
            "TaiwanStockBalanceSheet",
            data_id=normalized_stock_id,
            start_date=start_date,
            session=request_session,
        ),
        max_dates=DEFAULT_PILOT_STATEMENT_PERIODS,
    )
    cash_raw = _limit_frame_to_latest_dates(
        _fetch_finmind_dataset(
            "TaiwanStockCashFlowsStatement",
            data_id=normalized_stock_id,
            start_date=start_date,
            session=request_session,
        ),
        max_dates=DEFAULT_PILOT_STATEMENT_PERIODS,
    )

    row = _build_finmind_financial_snapshot_row(
        normalized_stock_id,
        income_raw=income_raw,
        balance_raw=balance_raw,
        cash_raw=cash_raw,
    )
    return pd.DataFrame([row], columns=["stock_id", *FINANCIAL_COLUMNS[1:]])


def _fetch_finmind_pilot_financial_detail(
    stock_id: str,
    *,
    session: requests.Session | None = None,
    start_date: str | None = None,
) -> pd.DataFrame:
    normalized_stock_id = _to_text(stock_id)
    if normalized_stock_id is None or COMMON_STOCK_ID_PATTERN.fullmatch(normalized_stock_id) is None:
        return _empty_financial_snapshot_frame(include_detail_columns=True)

    start_date = start_date or _default_pilot_start_date()
    request_session = session or requests.Session()

    income_raw = _limit_frame_to_latest_dates(
        _fetch_finmind_dataset(
            "TaiwanStockFinancialStatements",
            data_id=normalized_stock_id,
            start_date=start_date,
            session=request_session,
        ),
        max_dates=DEFAULT_PILOT_STATEMENT_PERIODS,
    )
    balance_raw = _limit_frame_to_latest_dates(
        _fetch_finmind_dataset(
            "TaiwanStockBalanceSheet",
            data_id=normalized_stock_id,
            start_date=start_date,
            session=request_session,
        ),
        max_dates=DEFAULT_PILOT_STATEMENT_PERIODS,
    )
    cash_raw = _limit_frame_to_latest_dates(
        _fetch_finmind_dataset(
            "TaiwanStockCashFlowsStatement",
            data_id=normalized_stock_id,
            start_date=start_date,
            session=request_session,
        ),
        max_dates=DEFAULT_PILOT_STATEMENT_PERIODS,
    )
    revenue_raw = _limit_frame_to_latest_dates(
        _fetch_finmind_dataset(
            "TaiwanStockMonthRevenue",
            data_id=normalized_stock_id,
            start_date=start_date,
            session=request_session,
        ),
        max_dates=DEFAULT_PILOT_MONTHLY_REVENUE_POINTS,
    )

    row = _build_finmind_financial_snapshot_row(
        normalized_stock_id,
        income_raw=income_raw,
        balance_raw=balance_raw,
        cash_raw=cash_raw,
    )
    row["financial_statements"] = {
        "income_statement": _build_finmind_statement_table(
            income_raw,
            title="近一年綜合損益表",
        ),
        "balance_sheet": _build_finmind_statement_table(
            balance_raw,
            title="近一年資產負債表",
        ),
        "cash_flow_statement": _build_finmind_statement_table(
            cash_raw,
            title="近一年現金流量表",
        ),
    }
    row["monthly_revenue"] = _build_finmind_monthly_revenue(revenue_raw)

    return pd.DataFrame([row])


def _normalize_stock_universe_frame(raw: pd.DataFrame, *, source: dict[str, str]) -> pd.DataFrame:
    if raw.empty:
        return pd.DataFrame(columns=UNIVERSE_COLUMNS)

    rows: list[dict[str, Any]] = []
    for _, row in raw.iterrows():
        stock_id = _to_text(row.get(source["stock_id_column"]))
        if stock_id is None or COMMON_STOCK_ID_PATTERN.fullmatch(stock_id) is None:
            continue

        sector = _to_text(row.get(source["sector_column"])) or "未知"
        if "ETF" in sector.upper():
            continue

        rows.append(
            {
                "stock_id": stock_id,
                "stock_name": _to_text(row.get(source["stock_name_column"])) or stock_id,
                "sector": sector,
                "market_type": source["market_type"],
                "exchange": source["exchange"],
                "ticker": _build_yfinance_ticker(stock_id, source["market_type"]),
                "shares_issued": _to_int(row.get(source["shares_issued_column"])),
            }
        )

    return pd.DataFrame(rows, columns=UNIVERSE_COLUMNS)


def _normalize_balance_sheet_frame(raw: pd.DataFrame, *, industry: str) -> pd.DataFrame:
    columns = [
        "stock_id",
        "report_date",
        "current_assets",
        "current_liabilities",
        "total_assets",
        "total_liabilities",
        "shareholder_equity",
        "retained_earnings",
    ]
    if raw.empty:
        return pd.DataFrame(columns=columns)

    rows: list[dict[str, Any]] = []
    for _, row in raw.iterrows():
        stock_id = _first_text(row, ("公司代號", "SecuritiesCompanyCode"))
        if stock_id is None or COMMON_STOCK_ID_PATTERN.fullmatch(stock_id) is None:
            continue

        rows.append(
            {
                "stock_id": stock_id,
                "report_date": _parse_report_date(_first_text(row, ("出表日期", "Date"))),
                "current_assets": _first_number(row, ("流動資產",)) if industry == "general" else None,
                "current_liabilities": (
                    _first_number(row, ("流動負債",)) if industry == "general" else None
                ),
                "total_assets": _first_number(row, ("資產總額", "資產總計")),
                "total_liabilities": _first_number(row, ("負債總額", "負債總計")),
                "shareholder_equity": _first_number(
                    row,
                    (
                        "歸屬於母公司業主之權益合計",
                        "權益總額",
                        "權益總計",
                        "權益合計",
                    ),
                ),
                "retained_earnings": _first_number(row, ("保留盈餘", "未分配盈餘")),
            }
        )

    return pd.DataFrame(rows, columns=columns)


def _normalize_income_statement_frame(raw: pd.DataFrame, *, industry: str) -> pd.DataFrame:
    columns = ["stock_id", "report_date", "fiscal_year", "season", "revenue", "operating_income", "ebit", "eps_raw"]
    if raw.empty:
        return pd.DataFrame(columns=columns)

    rows: list[dict[str, Any]] = []
    for _, row in raw.iterrows():
        stock_id = _first_text(row, ("公司代號", "SecuritiesCompanyCode"))
        if stock_id is None or COMMON_STOCK_ID_PATTERN.fullmatch(stock_id) is None:
            continue

        season = _to_int(row.get("季別"))
        if season is None:
            season = _to_int(row.get("Season"))
        eps_raw = _first_number(row, ("基本每股盈餘（元）",))
        report_date = _parse_report_date(_first_text(row, ("出表日期", "Date")))
        roc_year = _to_int(row.get("年度"))
        if roc_year is not None:
            fiscal_year = roc_year + 1911
        elif pd.notna(report_date):
            fiscal_year = int(report_date.year)
        else:
            fiscal_year = None

        rows.append(
            {
                "stock_id": stock_id,
                "report_date": report_date,
                "fiscal_year": fiscal_year,
                "season": season,
                "revenue": _first_number(row, ("營業收入",)),
                "operating_income": (
                    None if industry == "financial" else _first_number(row, ("營業利益（損失）",))
                ),
                "ebit": None if industry == "financial" else _first_number(row, ("營業利益（損失）",)),
                "eps_raw": eps_raw,
            }
        )

    return pd.DataFrame(rows, columns=columns)


def _normalize_valuation_metrics_frame(raw: pd.DataFrame, *, source: dict[str, str]) -> pd.DataFrame:
    if raw.empty:
        return pd.DataFrame(columns=VALUATION_COLUMNS)

    rows: list[dict[str, Any]] = []
    for _, row in raw.iterrows():
        stock_id = _to_text(row.get(source["stock_id_column"]))
        if stock_id is None or COMMON_STOCK_ID_PATTERN.fullmatch(stock_id) is None:
            continue

        rows.append(
            {
                "stock_id": stock_id,
                "pe_ratio": _to_float(row.get(source["pe_ratio_column"])),
                "pb_ratio": _to_float(row.get(source["pb_ratio_column"])),
                "dividend_yield": _to_float(row.get(source["dividend_yield_column"])),
            }
        )

    return pd.DataFrame(rows, columns=VALUATION_COLUMNS)


def _select_latest_records(frame: pd.DataFrame) -> pd.DataFrame:
    if frame.empty:
        return frame

    latest = frame.copy()
    report_dates = pd.to_datetime(latest["report_date"], errors="coerce")
    latest["_report_date_sort"] = report_dates.where(report_dates.notna(), DATE_SORT_FALLBACK)
    latest = latest.sort_values("_report_date_sort").drop_duplicates(subset=["stock_id"], keep="last")
    return latest.drop(columns="_report_date_sort").reset_index(drop=True)


def _fetch_finmind_eps_history_frame(
    stock_id: str,
    *,
    session: requests.Session | None = None,
    start_date: str | None = None,
) -> pd.DataFrame:
    """Fetch multi-year quarterly EPS records from FinMind for a single stock.

    Returns a DataFrame in the same column format as _normalize_income_statement_frame
    (revenue/operating_income/ebit are None — only eps_raw is populated).
    """
    normalized_stock_id = _to_text(stock_id)
    if normalized_stock_id is None or COMMON_STOCK_ID_PATTERN.fullmatch(normalized_stock_id) is None:
        return pd.DataFrame()

    start_date = start_date or _default_eps_history_start_date()
    request_session = session or requests.Session()

    try:
        raw = _fetch_finmind_dataset(
            "TaiwanStockFinancialStatements",
            data_id=normalized_stock_id,
            start_date=start_date,
            session=request_session,
        )
    except Exception as exc:  # noqa: BLE001
        LOGGER.warning("FinMind EPS history unavailable for %s: %s", normalized_stock_id, exc)
        return pd.DataFrame()

    if raw.empty or "type" not in raw.columns:
        return pd.DataFrame()

    eps_records = raw[raw["type"].eq("EPS")].copy()
    if eps_records.empty:
        return pd.DataFrame()

    rows: list[dict[str, Any]] = []
    for _, row in eps_records.iterrows():
        report_date = pd.to_datetime(row.get("date"), errors="coerce")
        if pd.isna(report_date):
            continue
        season = _quarter_from_report_date(report_date)
        fiscal_year = int(report_date.year)
        rows.append(
            {
                "stock_id": normalized_stock_id,
                "report_date": report_date,
                "fiscal_year": fiscal_year,
                "season": season,
                "revenue": None,
                "operating_income": None,
                "ebit": None,
                "eps_raw": _to_float(row.get("value")),
            }
        )

    if not rows:
        return pd.DataFrame()

    # FinMind stores incremental per-quarter EPS (not cumulative year-to-date).
    # Sum quarters within each fiscal year to produce a single annual record.
    per_quarter = pd.DataFrame(rows)
    per_quarter["report_date"] = pd.to_datetime(per_quarter["report_date"])
    per_quarter["eps_raw"] = pd.to_numeric(per_quarter["eps_raw"], errors="coerce")

    annual_rows: list[dict[str, Any]] = []
    for fiscal_year, group in per_quarter.groupby("fiscal_year"):
        group_sorted = group.sort_values("report_date")
        quarters_available = len(group_sorted)
        cumulative_eps = _to_float(group_sorted["eps_raw"].sum())
        # report_date = period end of the latest available quarter
        latest_date = group_sorted["report_date"].iloc[-1]
        annual_rows.append(
            {
                "stock_id": normalized_stock_id,
                "report_date": latest_date,
                "fiscal_year": int(fiscal_year),
                # season = number of quarters summed (4 = complete year)
                "season": quarters_available,
                "revenue": None,
                "operating_income": None,
                "ebit": None,
                "eps_raw": cumulative_eps,
            }
        )

    return pd.DataFrame(annual_rows)


def _select_best_income_record_per_year(frame: pd.DataFrame) -> pd.DataFrame:
    """For each stock_id + fiscal_year, keep the record with the highest season (Q4 preferred)."""
    if frame.empty or "fiscal_year" not in frame.columns:
        return frame.copy()

    working = frame.copy()
    working["_season_sort"] = pd.to_numeric(working["season"], errors="coerce").fillna(0)
    report_dates = pd.to_datetime(working["report_date"], errors="coerce")
    working["_date_sort"] = report_dates.where(report_dates.notna(), DATE_SORT_FALLBACK)
    working = working.sort_values(
        ["stock_id", "fiscal_year", "_season_sort", "_date_sort"],
        ascending=[True, True, False, False],
    )
    working = working.drop_duplicates(subset=["stock_id", "fiscal_year"], keep="first")
    return working.drop(columns=["_season_sort", "_date_sort"]).reset_index(drop=True)


def _build_eps_history_slots(
    frame: pd.DataFrame,
    *,
    history_years: int = DEFAULT_FINANCIAL_HISTORY_YEARS,
) -> pd.DataFrame:
    """
    Build eps_year_1..N slots from multi-year income records (one per stock per fiscal year).

    - eps_year_1: most recent fiscal year (annualized if Q1/Q2/Q3)
    - eps_year_2..N: older years Q4 (complete fiscal year) only; None for partial-year records
    """
    eps_columns = [f"eps_year_{i}" for i in range(1, history_years + 1)]
    if frame.empty:
        return pd.DataFrame(columns=["stock_id", *eps_columns])

    results: list[dict[str, Any]] = []
    for stock_id, group in frame.groupby("stock_id"):
        group_sorted = group.sort_values("fiscal_year", ascending=False, na_position="last")
        row_dict: dict[str, Any] = {"stock_id": stock_id, **{col: None for col in eps_columns}}

        for slot_idx, (_, income_row) in enumerate(group_sorted.iterrows(), start=1):
            if slot_idx > history_years:
                break
            season = _to_int(income_row.get("season"))
            eps_raw_val = _to_float(income_row.get("eps_raw"))
            col = f"eps_year_{slot_idx}"
            if slot_idx == 1:
                row_dict[col] = _annualize_eps(eps_raw_val, season)
            elif season == 4:
                row_dict[col] = eps_raw_val
            # else: partial year for historical slot → leave as None

        results.append(row_dict)

    return pd.DataFrame(results, columns=["stock_id", *eps_columns])


def _needs_finmind_financial_fallback(row: pd.Series) -> bool:
    if _to_text(row.get("sector")) != FINANCIAL_SECTOR_CODE:
        return False
    return any(pd.isna(row.get(column)) for column in FINMIND_FALLBACK_FIELDS)


def _merge_financial_enrichment(
    financials: pd.DataFrame,
    enrichment: pd.DataFrame,
    *,
    suffix: str,
    prefer_enrichment: bool,
    detail_columns: Sequence[str] = (),
) -> pd.DataFrame:
    if enrichment.empty:
        return financials

    merged = financials.merge(
        enrichment,
        on="stock_id",
        how="left",
        suffixes=("", suffix),
    )
    for column in FINANCIAL_COLUMNS[1:]:
        enrichment_column = f"{column}{suffix}"
        if enrichment_column not in merged.columns:
            continue
        if prefer_enrichment:
            merged[column] = merged[enrichment_column].combine_first(merged[column])
        else:
            merged[column] = merged[column].combine_first(merged[enrichment_column])
        merged = merged.drop(columns=enrichment_column)

    for column in detail_columns:
        enrichment_column = f"{column}{suffix}"
        if enrichment_column not in merged.columns:
            continue
        if prefer_enrichment:
            merged[column] = merged[enrichment_column].where(
                merged[enrichment_column].notna(),
                merged[column],
            )
        else:
            merged[column] = merged[column].where(
                merged[column].notna(),
                merged[enrichment_column],
            )
        merged = merged.drop(columns=enrichment_column)
    return merged


def _load_eps_history_cache() -> pd.DataFrame:
    if not EPS_CACHE_PATH.exists():
        return pd.DataFrame(columns=["stock_id", "eps_year_2", "eps_year_3", "eps_year_4", "eps_year_5"])
    try:
        with open(EPS_CACHE_PATH) as f:
            data = json.load(f)
    except Exception as exc:  # noqa: BLE001
        LOGGER.warning("Failed to load EPS history cache: %s", exc)
        return pd.DataFrame(columns=["stock_id", "eps_year_2", "eps_year_3", "eps_year_4", "eps_year_5"])

    rows = []
    for stock_id, values in data.items():
        rows.append({
            "stock_id": stock_id,
            "eps_year_2": values.get("eps_year_2"),
            "eps_year_3": values.get("eps_year_3"),
            "eps_year_4": values.get("eps_year_4"),
            "eps_year_5": values.get("eps_year_5"),
        })
    return pd.DataFrame(rows, columns=["stock_id", "eps_year_2", "eps_year_3", "eps_year_4", "eps_year_5"])


def _load_stock_universe_cache() -> pd.DataFrame:
    if not STOCK_UNIVERSE_CACHE_PATH.exists():
        return pd.DataFrame(columns=UNIVERSE_COLUMNS)
    try:
        with open(STOCK_UNIVERSE_CACHE_PATH) as f:
            records = json.load(f)
    except Exception as exc:  # noqa: BLE001
        LOGGER.warning("Failed to load stock universe cache: %s", exc)
        return pd.DataFrame(columns=UNIVERSE_COLUMNS)
    return pd.DataFrame(records, columns=UNIVERSE_COLUMNS)


def _save_stock_universe_cache(universe: pd.DataFrame) -> None:
    STOCK_UNIVERSE_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(STOCK_UNIVERSE_CACHE_PATH, "w", encoding="utf-8") as f:
        json.dump(universe[UNIVERSE_COLUMNS].to_dict("records"), f, ensure_ascii=False, indent=2)


def fetch_stock_universe(
    *,
    session: requests.Session | None = None,
) -> pd.DataFrame:
    request_session = session or requests.Session()
    universe_frames: list[pd.DataFrame] = []
    cached_universe: pd.DataFrame | None = None

    for source in STOCK_UNIVERSE_ENDPOINTS:
        try:
            raw = _fetch_openapi_dataset(
                source["base_url"],
                source["path"],
                session=request_session,
            )
        except Exception as exc:  # noqa: BLE001
            LOGGER.warning("Failed to fetch stock universe from %s: %s", source["path"], exc)
            if cached_universe is None:
                cached_universe = _load_stock_universe_cache()
            fallback = cached_universe[cached_universe["exchange"] == source["exchange"]]
            if not fallback.empty:
                LOGGER.warning(
                    "Falling back to cached %s universe (%d stocks) from a previous successful fetch",
                    source["exchange"],
                    len(fallback),
                )
                universe_frames.append(fallback)
            continue
        universe_frames.append(_normalize_stock_universe_frame(raw, source=source))

    if not universe_frames:
        return pd.DataFrame(columns=UNIVERSE_COLUMNS)

    universe = pd.concat(universe_frames, ignore_index=True)
    universe = universe.drop_duplicates(subset=["stock_id"]).sort_values("stock_id").reset_index(drop=True)
    _save_stock_universe_cache(universe)
    return universe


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

        price_batches.append(_summarize_price_history(history, batch_tickers))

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

    shares_issued = _numeric_column(merged, "shares_issued")
    merged["shares_outstanding_yf"] = _numeric_column(merged, "shares_outstanding_yf").fillna(
        shares_issued
    )
    merged["market_cap"] = _numeric_column(merged, "market_cap").fillna(
        _numeric_column(merged, "close_price") * shares_issued
    )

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
    period: str = DEFAULT_PRICE_HISTORY_PERIOD,
    interval: str = DEFAULT_PRICE_HISTORY_INTERVAL,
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
                period=period,
                interval=interval,
                auto_adjust=False,
                progress=False,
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


def fetch_financials(
    stock_info: pd.DataFrame | None = None,
    *,
    session: requests.Session | None = None,
    pilot_stock_id: str | None = None,
) -> pd.DataFrame:
    universe = stock_info.copy() if stock_info is not None else fetch_stock_universe(session=session)
    if universe.empty:
        return pd.DataFrame(columns=[*FINANCIAL_COLUMNS, *PILOT_DETAIL_COLUMNS])

    request_session = session or requests.Session()
    balance_frames: list[pd.DataFrame] = []
    income_frames: list[pd.DataFrame] = []

    for source in BALANCE_SHEET_ENDPOINTS:
        try:
            raw = _fetch_openapi_dataset(
                source["base_url"],
                source["path"],
                session=request_session,
            )
        except Exception as exc:  # noqa: BLE001
            LOGGER.warning("Failed to fetch balance sheet from %s: %s", source["path"], exc)
            continue
        balance_frames.append(_normalize_balance_sheet_frame(raw, industry=source["industry"]))

    for source in INCOME_STATEMENT_ENDPOINTS:
        try:
            raw = _fetch_openapi_dataset(
                source["base_url"],
                source["path"],
                session=request_session,
            )
        except Exception as exc:  # noqa: BLE001
            LOGGER.warning("Failed to fetch income statement from %s: %s", source["path"], exc)
            continue
        income_frames.append(_normalize_income_statement_frame(raw, industry=source["industry"]))

    balance_latest = (
        _select_latest_records(pd.concat(balance_frames, ignore_index=True))
        if balance_frames
        else pd.DataFrame(
            columns=[
                "stock_id",
                "report_date",
                "current_assets",
                "current_liabilities",
                "total_assets",
                "total_liabilities",
                "shareholder_equity",
                "retained_earnings",
            ]
        )
    )
    # Base official income snapshot (latest quarter per stock)
    income_all = (
        pd.concat(income_frames, ignore_index=True)
        if income_frames
        else pd.DataFrame(
            columns=["stock_id", "report_date", "fiscal_year", "season", "revenue", "operating_income", "ebit", "eps_raw"]
        )
    )

    # Build income_latest: snapshot fields from official (latest record) + EPS history slots
    if not income_all.empty:
        income_latest_snapshot = _select_latest_records(income_all)
        income_by_year = _select_best_income_record_per_year(income_all)
        eps_history = _build_eps_history_slots(income_by_year)
        income_latest = income_latest_snapshot[
            ["stock_id", "report_date", "revenue", "operating_income", "ebit"]
        ].merge(eps_history, on="stock_id", how="left")
    else:
        income_latest = pd.DataFrame(
            columns=[
                "stock_id", "report_date", "revenue", "operating_income", "ebit",
                "eps_year_1", "eps_year_2", "eps_year_3", "eps_year_4", "eps_year_5",
            ]
        )

    financials = universe[["stock_id"]].drop_duplicates(subset=["stock_id"]).copy()
    if "shares_issued" in universe.columns:
        share_lookup = universe[["stock_id", "shares_issued"]].drop_duplicates(subset=["stock_id"])
        financials = financials.merge(share_lookup, on="stock_id", how="left")
    else:
        financials["shares_issued"] = None
    if "sector" in universe.columns:
        sector_lookup = universe[["stock_id", "sector"]].drop_duplicates(subset=["stock_id"])
        financials = financials.merge(sector_lookup, on="stock_id", how="left")
    else:
        financials["sector"] = None

    if not balance_latest.empty:
        financials = financials.merge(
            balance_latest.rename(columns={"report_date": "balance_report_date"}),
            on="stock_id",
            how="left",
        )
    else:
        financials["balance_report_date"] = pd.NaT
        financials["current_assets"] = None
        financials["current_liabilities"] = None
        financials["total_assets"] = None
        financials["total_liabilities"] = None
        financials["shareholder_equity"] = None
        financials["retained_earnings"] = None

    if not income_latest.empty:
        financials = financials.merge(
            income_latest.rename(columns={"report_date": "income_report_date"}),
            on="stock_id",
            how="left",
        )
    else:
        financials["income_report_date"] = pd.NaT
        financials["revenue"] = None
        financials["operating_income"] = None
        financials["ebit"] = None
        financials["eps_year_1"] = None

    financials["report_date"] = pd.concat(
        [
            pd.to_datetime(financials["balance_report_date"], errors="coerce"),
            pd.to_datetime(financials["income_report_date"], errors="coerce"),
        ],
        axis=1,
    ).max(axis=1)
    financials["report_date"] = pd.to_datetime(financials["report_date"], errors="coerce").dt.strftime(
        "%Y-%m-%d"
    )
    financials["shares_outstanding"] = _numeric_column(financials, "shares_issued")

    financials["finance_costs"] = None
    financials["operating_cash_flow"] = None
    financials["capital_expenditure"] = None
    financials["operating_cash_flow_year_1"] = None
    financials["operating_cash_flow_year_2"] = None
    financials["operating_cash_flow_year_3"] = None
    financials["financial_statements"] = None
    financials["monthly_revenue"] = None

    fallback_stock_ids = (
        financials[financials.apply(_needs_finmind_financial_fallback, axis=1)]["stock_id"]
        .dropna()
        .tolist()
    )
    if fallback_stock_ids:
        market_type_lookup = (
            universe.set_index("stock_id")["market_type"].to_dict()
            if "market_type" in universe.columns
            else {}
        )
        fallback_frames: list[pd.DataFrame] = []
        for stock_id in fallback_stock_ids:
            try:
                fallback_frame = _fetch_finmind_financial_fallback(
                    stock_id,
                    session=request_session,
                )
            except Exception as exc:  # noqa: BLE001
                LOGGER.warning("Failed to fetch FinMind fallback details for %s: %s", stock_id, exc)
                try:
                    fallback_frame = _fetch_yfinance_financial_snapshot(
                        stock_id,
                        market_type_lookup.get(stock_id),
                    )
                except Exception as yf_exc:  # noqa: BLE001
                    LOGGER.warning("Failed to fetch yfinance fallback details for %s: %s", stock_id, yf_exc)
                    continue
            if not fallback_frame.empty:
                fallback_frames.append(fallback_frame)
        if fallback_frames:
            financials = _merge_financial_enrichment(
                financials,
                pd.concat(fallback_frames, ignore_index=True),
                suffix="__fallback",
                prefer_enrichment=False,
            )

    if pilot_stock_id is not None and not universe[universe["stock_id"] == pilot_stock_id].empty:
        pilot_market_type = (
            universe.loc[universe["stock_id"] == pilot_stock_id, "market_type"].iloc[0]
            if "market_type" in universe.columns
            else None
        )
        try:
            pilot_frame = _fetch_finmind_pilot_financial_detail(
                pilot_stock_id,
                session=request_session,
            )
        except Exception as exc:  # noqa: BLE001
            LOGGER.warning("Failed to fetch FinMind pilot details for %s: %s", pilot_stock_id, exc)
            try:
                pilot_frame = _fetch_yfinance_pilot_financial_detail(
                    pilot_stock_id,
                    pilot_market_type,
                )
            except Exception as yf_exc:  # noqa: BLE001
                LOGGER.warning("Failed to fetch yfinance pilot details for %s: %s", pilot_stock_id, yf_exc)
                pilot_frame = _empty_financial_snapshot_frame(include_detail_columns=True)

        if not pilot_frame.empty:
            financials = _merge_financial_enrichment(
                financials,
                pilot_frame,
                suffix="__pilot",
                prefer_enrichment=True,
                detail_columns=PILOT_DETAIL_COLUMNS,
            )

    eps_cache = _load_eps_history_cache()
    if not eps_cache.empty:
        financials = financials.merge(eps_cache, on="stock_id", how="left", suffixes=("", "__cache"))
        for col in ("eps_year_2", "eps_year_3", "eps_year_4", "eps_year_5"):
            cache_col = f"{col}__cache"
            if cache_col in financials.columns:
                financials[col] = financials[col].combine_first(financials[cache_col])
                financials = financials.drop(columns=cache_col)

    for column in FINANCIAL_COLUMNS:
        if column not in financials.columns:
            financials[column] = None
    for column in PILOT_DETAIL_COLUMNS:
        if column not in financials.columns:
            financials[column] = None
    if "sector" in financials.columns:
        financials = financials.drop(columns="sector")

    return financials[[*FINANCIAL_COLUMNS, *PILOT_DETAIL_COLUMNS]].sort_values("stock_id").reset_index(drop=True)


def fetch_valuation_metrics(
    *,
    session: requests.Session | None = None,
) -> pd.DataFrame:
    request_session = session or requests.Session()
    metric_frames: list[pd.DataFrame] = []

    for source in VALUATION_ENDPOINTS:
        try:
            raw = _fetch_openapi_dataset(
                source["base_url"],
                source["path"],
                session=request_session,
            )
        except Exception as exc:  # noqa: BLE001
            LOGGER.warning("Failed to fetch valuation metrics from %s: %s", source["path"], exc)
            continue
        metric_frames.append(_normalize_valuation_metrics_frame(raw, source=source))

    if not metric_frames:
        return pd.DataFrame(columns=VALUATION_COLUMNS)

    metrics = pd.concat(metric_frames, ignore_index=True)
    metrics = metrics.drop_duplicates(subset=["stock_id"]).sort_values("stock_id").reset_index(drop=True)
    return metrics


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

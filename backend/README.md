# ValuSight Backend

Python data pipeline for ValuSight.

## Current pipeline

- stock universe:
  - TWSE + TPEX official OpenAPI
  - 4-digit common stocks only
  - ETFs and warrants excluded
- prices:
  - `yfinance`
  - latest close, 52-week high/low, market cap fallback
- financial basics:
  - official bulk balance sheet + income statement data
  - general-industry normalization now includes `total_assets`, `retained_earnings`, `revenue`, `ebit`
  - sector `17` financial stocks use official data first, then fill missing values from FinMind without overwriting official values
- valuation metrics:
  - official PE / PB / dividend yield snapshots
- valuation models:
  - `NCAV`
  - `FCF Yield`
  - `Normalized Earnings`
  - `Altman Z-Score` for non-financial stocks only
- screener behavior:
  - general industries keep the existing liquidity + leverage rules
  - sector `17` financial stocks use dedicated checks: equity/assets, EPS, P/B, and P/E
- summary behavior:
  - `market_confidence` now averages qualified names only
  - sector `17` uses a valuation-buffer proxy derived from `P/B` and `P/E` thresholds instead of raw margin of safety
- FinMind enrichments:
  - sector `17` fallback for missing financial fields
  - optional detailed statements and monthly revenue for a single featured stock

## Social trend pipeline

A second, independent pipeline (`src.social_main`) answers "what is the community using
right now, and is the company behind it worth buying?".  Full design notes live in
[`../docs/SOCIAL_TRENDS.md`](../docs/SOCIAL_TRENDS.md).

- sources:
  - Hacker News (Algolia search API), Reddit public listings, PTT board indexes
  - discussion boards only; links to news domains and press-style titles are dropped
    before scoring, and the excluded count is reported in the snapshot meta
- product mapping:
  - `data/product_catalog.json` maps product keywords to company, ticker and TW supply chain
- scoring:
  - buzz score blends recent mentions, engagement, momentum (recent vs baseline window)
    and how many distinct communities are talking
  - `is_breakout` marks products whose discussion rate at least doubled
- company verdict:
  - `yfinance` fundamentals scored on valuation, cash flow, growth, quality and price position
  - unlisted issuers return "未上市，無法直接買進"; thin data returns "資料不足，暫不評價"
- output:
  - `output/social.json`, with TW supply-chain names flagged when they also pass the
    value screener in `output/data.json`

## Common commands

Run the default export:

```bash
uv sync
uv run python -m src.main
```

Generate the featured 2408 pilot snapshot:

```bash
uv run python -m src.main --stock-id 2408 --featured-stock-id 2408 --output output/pilot-2408.json
```

Generate a financial-sector smoke snapshot:

```bash
uv run python -m src.main --stock-id 2882 --featured-stock-id 2882 --output output/pilot-2882.json
```

Collect community product trends and grade the companies behind them:

```bash
uv run python -m src.social_main                   # output/social.json
uv run python -m src.social_main --skip-valuation  # buzz only, no fundamentals calls
```

## Verification

```bash
uv run pytest -q
uv run python -m compileall src tests
```

Live smoke checks worth rerunning after data-source changes:

- `2408` to confirm non-financial data and pilot enrichment still work
- `2882` to confirm sector `17` fallback fills missing financial fields
- a full-market `fetch_financials()` pass to confirm sector `17` coverage improves while non-financial behavior remains unchanged

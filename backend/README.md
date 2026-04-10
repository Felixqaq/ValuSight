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

## Verification

```bash
uv run pytest -q
uv run python -m compileall src tests
```

Live smoke checks worth rerunning after data-source changes:

- `2408` to confirm non-financial data and pilot enrichment still work
- `2882` to confirm sector `17` fallback fills missing financial fields
- a full-market `fetch_financials()` pass to confirm sector `17` coverage improves while non-financial behavior remains unchanged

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
- valuation metrics:
  - official PE / PB / dividend yield snapshots
- featured pilot mode:
  - optional FinMind detailed statements and monthly revenue for a single stock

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

## Verification

```bash
uv run pytest -q
uv run python -m compileall src tests
```

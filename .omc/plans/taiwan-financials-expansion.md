# Plan: Taiwan Stock Financial Data Expansion

## Metadata
- Plan ID: plan-taiwan-financials-001
- Created: 2026-04-02
- Revised: 2026-04-02 (iteration 2 -- Architect/Critic feedback)
- Spec: `.omc/specs/deep-interview-taiwan-financials.md`
- Complexity: HIGH
- Estimated scope: 5-8 files across backend + frontend

---

## RALPLAN-DR Summary

### Principles (5)
1. **Research before implementation** -- Identify and validate data sources before designing any schema or writing any fetcher code ("先去找資料來源，根據找到的資料再去設計欄位").
2. **Incremental integration** -- Extend the existing `data_fetcher.py` architecture (add new fetcher functions alongside existing ones) rather than rewriting it.
3. **Free data only** -- Use only free APIs and public website scraping. No paid subscriptions.
4. **Backward compatibility** -- All existing fields and pipeline behavior must be preserved. New data supplements existing nulls.
5. **Verifiable progress** -- Each phase produces a concrete, testable artifact (research report, schema doc, working fetcher, passing tests).

### Decision Drivers (Top 3)
1. **Data availability** -- Which sources actually provide 5-year historical financial statements (三表) with the needed fields? This is the gating question for everything else.
2. **Reliability and maintainability** -- APIs are preferred over HTML scraping; scraping is acceptable but increases fragility.
3. **Field completeness** -- The 10 hardcoded-null fields must be filled to unblock FCF Yield, Normalized EPS (5-year), and the two broken health checks.

### Viable Options

#### Option A: MOPS (公開資訊觀測站) as primary source
- **Pros**: Authoritative government source; has all three financial statements going back many years; free; structured form-based queries returning HTML/CSV.
- **Cons**: No official REST API -- requires form POST requests with specific parameters; HTML parsing needed; rate limiting unknown (government site, likely lenient but slow).
- **Feasibility**: HIGH. MOPS is the canonical source for all TWSE/TPEX company filings. URLs like `https://mops.twse.com.tw/mops/web/ajax_t164sb03` (income statement) accept `co_id`, `year`, `season` parameters.

#### Option B: FinMind free tier as primary source
- **Pros**: Clean REST API returning JSON; has Taiwan financial statement endpoints (`TaiwanFinancialStatements`); well-documented.
- **Cons**: Free tier has rate limits (likely 300-600 requests/day); may not cover all fields; third-party dependency could disappear.
- **Feasibility**: MEDIUM. Good supplementary source but rate limits may be too restrictive for ~1800 stocks x 5 years.

#### Option C: statementdog.com scraping as primary source
- **Pros**: Has 10+ years of beautifully structured 三表 data; per-stock e-report pages.
- **Cons**: Scraping a commercial site is ethically gray and fragile; site structure can change without notice; may have anti-scraping measures.
- **Feasibility**: LOW as primary. Better as a validation/reference source.

#### Recommended: Option A (MOPS) as primary, Option B (FinMind) as fallback/supplement

**Invalidation rationale for Option C as primary**: Commercial site scraping is fragile and ethically questionable for a primary data pipeline. statementdog.com is best used as a manual reference to validate data correctness during development.

### ADR (Architectural Decision Record)
- **Decision**: Use MOPS as the primary historical financial data source, with FinMind free tier as a validated fallback. A formal Go/No-Go gate after Phase 1 determines which source becomes the implementation target.
- **Drivers**: Data availability (MOPS has everything), reliability (government source), cost (free), caching to reduce request volume from ~36K-108K total to ~1K incremental per run.
- **Alternatives considered**: FinMind (rate-limited), statementdog scraping (fragile), TWSE extended endpoints (no historical data confirmed).
- **Why chosen**: MOPS is the authoritative, free, government-operated source that all other services derive their data from. Decision is gated by Phase 1 research -- if MOPS proves blocked (CAPTCHA, rate limits, unstructured responses), FinMind becomes the primary target.
- **Consequences**: Need to implement form POST request parsing; HTML/CSV response handling; season/year iteration logic; disk-based caching layer for raw responses. If FinMind is chosen instead, JSON parsing is simpler but rate limits require aggressive caching.
- **Follow-ups**: Monitor chosen source for access policy changes; evaluate paid API options only if both free sources fail.

---

## Work Objectives
1. Fill all 10 currently-null financial fields with real data from a validated source.
2. Enable FCF Yield calculation to produce real values.
3. Enable Normalized EPS to use 5-year average.
4. Make both "N/A" health checks (OCF 3-year positive, interest coverage) show actual pass/fail.
5. Add at least one financial ratio category (ROE, ROA, or gross margin).

## Guardrails
### Must Have
- Phase 1 research completed and Go/No-Go decision documented before any implementation code is written.
- Disk-based caching of raw HTTP responses to avoid re-fetching historical data.
- Existing pipeline continues to work (all current tests pass throughout).
- New fetcher functions follow existing patterns in `data_fetcher.py` (retry logic, session handling, normalization functions).
- Industry-aware parsing tested with financial-sector and insurance stocks.

### Must NOT Have
- Paid API subscriptions or API keys that cost money.
- Changes to the pipeline orchestration order in `main.py` that break existing flow.
- Pre-designed field schemas before data source research confirms what is actually available.
- Re-fetching of historical data (completed quarters/years) that is already cached.

### Out of Scope (this iteration)
- Monthly revenue data fetching.
- Dividend history fetching.
- These may be added in a future iteration once the core financial statement pipeline is stable.

---

## Task Flow

### Phase 1: Research and Validate Data Sources
**Goal**: Produce a concrete research report documenting what each candidate source provides, with sample API calls and response structures. Test with diverse stock types including financial-sector companies.

**Deliverable**: `/home/felix/Research/ValuSight/.omc/research/taiwan-data-sources.md`

#### Step 1.1: Probe MOPS endpoints
- Make test requests to MOPS for diverse stocks:
  - **General industry**: `2330` (TSMC) -- standard manufacturing/tech
  - **Financial sector**: `2882` (Cathay Financial Holdings) -- banking/financial holding
  - **Insurance sector**: `2823` (China Life Insurance) -- insurance-specific financial statement format
- For each stock, test all three statement types:
  - Income statement: `POST https://mops.twse.com.tw/mops/web/ajax_t164sb03` with `co_id=2330&year=112&season=4` (ROC year 112 = 2023)
  - Balance sheet: `POST https://mops.twse.com.tw/mops/web/ajax_t164sb02`
  - Cash flow statement: `POST https://mops.twse.com.tw/mops/web/ajax_t164sb05`
- Document: response format (HTML tables? JSON?), available fields, date range coverage, rate limits observed.
- Test with 5 different years (108-112, i.e., 2019-2023) to confirm historical availability.
- **Critically evaluate**: Is data structured and parseable? Response time <2s? Any CAPTCHA or bot detection? Do financial-sector stocks use different field names?

#### Step 1.2: Probe FinMind free tier
- Test `GET https://api.finmindtrade.com/api/v4/data?dataset=TaiwanFinancialStatements&data_id=2330&start_date=2019-01-01`
- Document: fields returned, rate limits hit, data completeness for 5-year window.
- Also test: `TaiwanBalanceSheet`, `TaiwanCashFlowsStatement` datasets if they exist.
- Test with the same 3 stocks (2330, 2882, 2823) for field name comparison.

#### Step 1.3: Check TWSE/TPEX for any undiscovered historical endpoints
- Scan `https://openapi.twse.com.tw/v1` endpoint listing for any financial history paths not currently used.
- Document findings (likely negative -- confirming "latest quarter only" limitation).

#### Step 1.4: Write research report
- Summarize findings per source: fields available, years of history, request format, rate limits, data quality.
- Document industry-specific field name differences discovered.
- Recommend primary and fallback sources.
- Map discovered fields to the spec's required entities (IncomeStatement, BalanceSheet, CashFlowStatement, FinancialRatio).

**Acceptance criteria**:
- [ ] Research report exists at `.omc/research/taiwan-data-sources.md`
- [ ] At least 2 sources tested with real HTTP requests
- [ ] 3 stock types tested per source: general (2330), financial (2882), insurance (2823)
- [ ] Sample response structures documented for each tested source
- [ ] Industry-specific field name differences documented
- [ ] Clear recommendation on which source to use as primary

---

### Phase 1.5: Go/No-Go Decision Gate
**Goal**: Based on Phase 1 findings, make a binding decision on which data source to use before any implementation begins.

**Decision criteria (evaluated in order)**:

| Criterion | MOPS passes if... | FinMind passes if... |
|-----------|-------------------|---------------------|
| Structured data | HTML tables are parseable with consistent column structure | JSON responses have documented field names |
| 5-year coverage | Data available for years 108-112 (2019-2023) for all 3 test stocks | Same coverage via date range query |
| Response time | <2s per request on average | <2s per request on average |
| No CAPTCHA/blocking | No CAPTCHA, cookie walls, or JS-required rendering | N/A (REST API) |
| Financial sector support | Financial/insurance stock field names are documentable and handleable | Same |

**Decision matrix**:
- **MOPS viable** (all criteria pass) --> Proceed with MOPS as primary, FinMind as fallback. Phases 2-4 target MOPS.
- **MOPS blocked, FinMind viable** --> Pivot to FinMind as primary. Phases 2-4 target FinMind. Must account for rate limits (~300-600 req/day) in caching strategy.
- **Both blocked** --> Escalate to user. Document what failed and propose alternatives (paid APIs, hybrid approach, manual data entry for sample stocks).

**Deliverable**: Decision documented in research report with "DECISION: [source]" header and rationale.

**Acceptance criteria**:
- [ ] Each criterion evaluated with evidence (not assumptions)
- [ ] Decision explicitly stated: MOPS / FinMind / Escalate
- [ ] If pivoting to FinMind, rate limit mitigation strategy documented
- [ ] If escalating, specific failure modes documented for user review

---

### Phase 2: Field Schema Design
**Goal**: Define the exact data schema based on Phase 1 findings and the chosen data source.

**Deliverable**: Updated `FINANCIAL_COLUMNS` constant and new type definitions.

#### Step 2.1: Design new column schema
Based on Phase 1 findings, define new columns to add to `FINANCIAL_COLUMNS` in `data_fetcher.py`. Expected additions (pending research confirmation):
- Income statement history: `revenue_year_N`, `gross_profit_year_N`, `operating_income_year_N`, `net_income_year_N` for N=1..5
- Cash flow fields: `operating_cash_flow`, `capital_expenditure`, `investing_cash_flow`, `financing_cash_flow` (latest + 3-year history)
- Balance sheet supplements: any missing fields needed for ratios
- `finance_costs` (for interest coverage)
- Financial ratios: `roe`, `roa`, `gross_margin` (at least one category)

**EPS historical strategy**: For completed years, use Q4 cumulative EPS figures directly (no annualization needed). Only the current incomplete year requires annualization (which the existing `eps_year_1` logic already handles).

#### Step 2.2: Design frontend type extensions
- Plan additions to `frontend/lib/types.ts`: new fields in `CompanyDetails`, `ValuationDetails`, or new interfaces for financial statement detail views.

**Acceptance criteria**:
- [ ] New column list documented and justified by research findings
- [ ] No fields included that the confirmed data source cannot provide
- [ ] EPS historical strategy confirmed: Q4 cumulative for completed years
- [ ] Frontend type changes identified

---

### Phase 3: Implementation
**Goal**: Build the caching layer, data fetchers, integrate into pipeline, update downstream consumers. All step descriptions below are source-agnostic -- the chosen source from Phase 1.5 determines the specific HTTP client and parser code.

#### Step 3.0: Add disk-based response caching layer
**This step must be completed before any data fetching code is written.**

- Implement a caching module (or utility functions in `data_fetcher.py`) with:
  - Cache directory: `backend/output/cache/{statement_type}/{stock_id}/{year}/{season}.html` (for MOPS) or `.json` (for FinMind)
  - **Read**: Before making an HTTP request, check if a cached response exists for the given (statement_type, stock_id, year, season) tuple.
  - **Write**: After a successful HTTP response, write the raw response body to the cache path.
  - **Invalidation rule**: Historical data (any quarter where `year < current_year` OR `(year == current_year AND season < current_season)`) is NEVER re-fetched once cached. Only the current (latest) quarter is re-fetched on each pipeline run.
- **Scale context**: Without caching, fetching 5 years x 4 seasons x 3 statements x ~1800 stocks = ~108K requests. With caching, after initial population, only the current quarter needs fetching: ~1800 stocks x 3 statements = ~5.4K requests per run. After the first full run, incremental runs fetch only ~1K new requests (current quarter for stocks not yet cached).

**Acceptance criteria**:
- [ ] Cache read/write functions exist and are unit-tested
- [ ] Historical responses are never re-fetched when cache file exists
- [ ] Current quarter is always re-fetched (cache bypassed)
- [ ] Cache directory structure is organized by statement_type/stock_id/year/season

#### Step 3.1: Add historical financials fetcher to `data_fetcher.py`
- Add new function `fetch_historical_financials(stock_ids, *, session, years=5)` following existing patterns:
  - Uses `_retry_call` for resilience
  - Uses `requests.Session` for connection pooling
  - Uses the caching layer from Step 3.0 (check cache before HTTP, write cache after HTTP)
  - Returns a `pd.DataFrame` with the schema from Phase 2
- Implement request logic for the chosen source:
  - **If MOPS**: Convert AD year to ROC year (year - 1911); iterate seasons 1-4; parse HTML table responses
  - **If FinMind**: Use REST API with date range parameters; parse JSON responses
- Add normalization functions following the existing `_normalize_*` pattern (see `data_fetcher.py:433-472`):
  - `_normalize_historical_income_statement()`
  - `_normalize_historical_balance_sheet()`
  - `_normalize_historical_cash_flow()`
  - **Each normalize function must handle industry-specific field names** -- financial-sector and insurance stocks use different column headers (e.g., different revenue/expense categories). Follow the existing pattern where `_normalize_balance_sheet_frame()` already accepts an `industry` parameter and conditionally extracts fields.
- Batch requests per stock with appropriate delays to avoid overwhelming the source.

#### Step 3.2: Integrate historical fetcher into pipeline
- In `main.py`, add `fetch_historical_financials` as a **separate pipeline step** (not nested inside `fetch_financials()`):
  ```
  financial_frame = fetch_financials(stock_universe)          # existing -- latest quarter
  historical_frame = fetch_historical_financials(stock_universe)  # NEW -- 5-year history
  ```
- Merge `historical_frame` into the pipeline data alongside `financial_frame`.
- Replace the hardcoded `None` assignments (lines 814-823 of `data_fetcher.py`) with actual data from the historical fetch.
- Fill `eps_year_2` through `eps_year_5`, `operating_cash_flow`, `capital_expenditure`, `finance_costs`, `operating_cash_flow_year_1/2/3`.

#### Step 3.3: Update `valuation.py` (minimal changes expected)
- `calculate_fcf_yield()` -- no code changes needed; it already reads `operating_cash_flow` and `capital_expenditure` columns. Once data is populated, it will work.
- `calculate_normalized_earnings()` -- no code changes needed; it already averages all `eps_year_*` columns. Once `eps_year_2-5` are populated, it will produce 5-year averages.
- Verify both functions work correctly with real data (test-level concern).

#### Step 3.4: Update `screener.py` (minimal changes expected)
- `screen_stocks()` -- no code changes needed for existing health checks. Once `operating_cash_flow_year_*` and `finance_costs` are populated:
  - "OCF 3-year positive" check will produce real pass/fail instead of N/A
  - "Interest coverage" check will produce real pass/fail instead of N/A
- If adding new ratios (ROE, ROA, gross margin), add new health check entries to `_build_health_checks()`.

#### Step 3.5: Update `exporter.py`
- Add new fields to `_serialize_stock_row()` if the frontend needs them (e.g., financial ratios, expanded financial statement data in `valuation_details`).

#### Step 3.6: Update frontend types
- `frontend/lib/types.ts`: Add new fields to existing interfaces as needed.

**Acceptance criteria**:
- [ ] Caching layer prevents re-fetching of historical (completed) quarters
- [ ] `fetch_historical_financials()` function exists and returns data for a test stock
- [ ] Normalization functions handle general, financial-sector, and insurance stocks
- [ ] `fetch_historical_financials()` is called as a separate step in `main.py` (not nested in `fetch_financials()`)
- [ ] `eps_year_2` through `eps_year_5` populated with real values (Q4 cumulative for completed years)
- [ ] `operating_cash_flow` and `capital_expenditure` populated with real values
- [ ] `finance_costs` populated with real values
- [ ] `operating_cash_flow_year_1/2/3` populated with real values
- [ ] Pipeline runs end-to-end without errors (`python -m src.main --limit 5`)
- [ ] Existing fields unchanged for stocks that had data before

---

### Phase 4: Testing and Validation
**Goal**: Verify all acceptance criteria from the spec are met.

#### Step 4.1: Update unit tests
- `backend/tests/test_data_fetcher.py`: Add tests for new fetcher functions with mocked HTTP responses. Include test cases for general, financial-sector, and insurance stocks.
- `backend/tests/test_data_fetcher.py`: Add tests for the caching layer (cache hit skips HTTP, cache miss triggers HTTP and writes cache, current quarter always fetches).
- `backend/tests/test_valuation.py`: Add test cases where `eps_year_2-5` and `operating_cash_flow`/`capital_expenditure` are populated -- verify FCF yield and normalized EPS calculations produce correct results.
- `backend/tests/test_screener.py`: Add test cases verifying OCF 3-year check and interest coverage check produce pass/fail (not N/A) when data is present.

#### Step 4.2: Integration validation
- Run full pipeline with `--limit 10` and inspect output `data.json`:
  - Verify FCF yield is not null for stocks with OCF and CapEx data
  - Verify normalized EPS uses 5-year average (not just eps_year_1)
  - Verify health checks show actual values instead of N/A
- Compare a sample stock (e.g., 2330 TSMC) against statementdog.com to validate data accuracy.
- Compare a financial-sector stock (e.g., 2882) to verify industry-specific parsing is correct.

#### Step 4.3: Run existing test suite
- `cd backend && python -m pytest` -- all existing tests must still pass.

**Acceptance criteria**:
- [ ] All new unit tests pass (including caching and industry-specific parsing tests)
- [ ] All existing unit tests pass (no regressions)
- [ ] `data.json` output contains real FCF yield values for eligible stocks
- [ ] `data.json` output shows normalized EPS based on 5-year average
- [ ] Health checks for OCF and interest coverage show real values
- [ ] At least 2 sample stocks cross-validated (one general, one financial-sector)

---

## Success Criteria (from spec)
- [ ] FCF yield calculation produces real values (not null) for eligible stocks
- [ ] Normalized EPS uses 5-year average (not just 1 year)
- [ ] Cash flow health check shows actual pass/fail instead of N/A
- [ ] Interest coverage health check shows actual pass/fail instead of N/A
- [ ] Income statement has 5 years of: revenue, gross profit, operating income, net income, EPS
- [ ] Cash flow statement has 5 years of: OCF, CapEx (free cash flow derivable)
- [ ] At least one financial ratio category added
- [ ] Pipeline runs end-to-end without errors
- [ ] Existing stocks in data.json maintain all current fields
- [ ] Historical data is cached and never re-fetched for completed quarters

## Key File Paths
| File | Role | Expected Changes |
|------|------|-----------------|
| `backend/src/data_fetcher.py` | Data fetching | New historical fetcher functions, caching layer, industry-aware normalization, updated constants |
| `backend/src/valuation.py` | Valuation models | Minimal -- may need no changes if column names match |
| `backend/src/screener.py` | Health checks | Minimal -- possibly add new ratio-based health checks |
| `backend/src/exporter.py` | JSON export | Add new fields to serialization |
| `backend/src/main.py` | Pipeline orchestration | Add `fetch_historical_financials()` as separate pipeline step |
| `backend/output/cache/` | Response cache | New directory for cached raw HTTP responses |
| `backend/tests/test_data_fetcher.py` | Tests | New tests for fetcher, caching, industry-specific parsing |
| `backend/tests/test_valuation.py` | Tests | Tests with populated multi-year data |
| `backend/tests/test_screener.py` | Tests | Tests for non-N/A health checks |
| `frontend/lib/types.ts` | TypeScript types | Add new fields to interfaces |

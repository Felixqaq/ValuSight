# Deep Interview Spec: Taiwan Stock Financial Data Expansion

## Metadata
- Interview ID: di-valusight-financials-001
- Rounds: 5
- Final Ambiguity Score: 20%
- Type: brownfield
- Generated: 2026-04-02
- Threshold: 20%
- Status: PASSED

## Clarity Breakdown
| Dimension | Score | Weight | Weighted |
|-----------|-------|--------|----------|
| Goal Clarity | 0.88 | 35% | 0.308 |
| Constraint Clarity | 0.80 | 25% | 0.200 |
| Success Criteria | 0.70 | 25% | 0.175 |
| Context Clarity | 0.75 | 15% | 0.113 |
| **Total Clarity** | | | **0.795** |
| **Ambiguity** | | | **20%** |

## Goal
**Research available public data sources for Taiwan stocks first, then implement complete financial statement data (三表) extraction with 5 years of history.**

The three financial statements are mandatory:
1. 損益表 (Income Statement) — revenue, gross profit, operating income, net income, EPS × 5 years
2. 資產負債表 (Balance Sheet) — assets, liabilities, equity × 5 years
3. 現金流量表 (Cash Flow Statement) — OCF, investing CF, financing CF, CapEx × 5 years

Plus derived financial ratios and Taiwan-specific data (monthly revenue, dividend history).

## Constraints
- **Data sources**: Free TWSE/TPEX APIs preferred; scraping public websites is acceptable
- **Historical depth**: 5 years minimum per financial statement
- **Update frequency**: Manual pipeline execution (no scheduling required)
- **Field design**: Design fields based on what data sources actually provide — don't pre-define fields before confirming data availability
- **Existing infrastructure**: Must integrate with current `data_fetcher.py` pipeline architecture

## Non-Goals
- Real-time or streaming financial data
- Paid API subscriptions (FinMind, Bloomberg, etc.) — unless free tier sufficient
- Quarterly earnings calls / analyst estimates
- Intraday price data
- Scheduled/automated data refresh cron jobs

## Acceptance Criteria
- [ ] FCF yield calculation produces real values (not null) for eligible stocks
- [ ] Normalized EPS uses 5-year average (not just 1 year)
- [ ] Cash flow health check ("營運現金流連3年正值") shows actual pass/fail instead of N/A
- [ ] Interest coverage health check shows actual pass/fail instead of N/A
- [ ] Income statement has 5 years of: revenue, gross profit, operating income, net income, EPS
- [ ] Cash flow statement has 5 years of: OCF, CapEx (free cash flow derivable)
- [ ] At least one financial ratio category added (ROE, ROA, or gross margin)
- [ ] Pipeline runs end-to-end without errors after changes
- [ ] Existing stocks in data.json maintain all current fields

## Assumptions Exposed & Resolved
| Assumption | Challenge | Resolution |
|------------|-----------|------------|
| TWSE/TPEX free APIs are the only source | Can we scrape public sites? | Scraping public websites is acceptable |
| All financial data available from one source | What if TWSE/TPEX lack historical cash flow? | Research sources first, then design fields |
| 10 null fields are the only gaps | Should we go beyond? | Yes — full 三表 + ratios + monthly revenue wanted |
| Historical EPS only needs 1 year | How far back needed? | 5 years for Normalized Earnings model |

## Technical Context

### Currently Missing Fields (hardcoded null in `backend/src/data_fetcher.py`)
| Field | Impact |
|-------|--------|
| `eps_year_2` through `eps_year_5` | Normalized EPS degraded to 1-year only |
| `operating_cash_flow` + 3-year history | FCF Yield always null |
| `capital_expenditure` | FCF calculation impossible |
| `finance_costs` | Interest coverage health check always N/A |

### Current Data Sources
- `TWSE OpenAPI` — `https://openapi.twse.com.tw/v1` (free, JSON)
- `TPEX OpenAPI` — `https://www.tpex.org.tw/openapi/v1` (free, JSON)
- `yfinance` — price history, market cap, market indicators

### Known Limitation
TWSE/TPEX OpenAPI endpoints return **latest quarter only** — no date parameter for historical data. Multi-year history requires a different source.

### Candidate Data Sources to Research
1. **MOPS (公開資訊觀測站)** — `https://mops.twse.com.tw` — authoritative source for all listed company filings; has historical financial statements via form queries
2. **TWSE Historical Prices** — already used via yfinance; may have financial history too
3. **statementdog.com** — `/analysis/{stock_id}/e-report` — comprehensive 三表 with 10+ year history (HTML scraping needed)
4. **CMoney / 財報狗 / 台灣股市資訊網** — alternative scraping targets
5. **FinMind free tier** — `https://finmindtrade.com` — has Taiwan financial statements API (free tier with rate limits)

## Ontology (Key Entities)

| Entity | Type | Fields | Relationships |
|--------|------|--------|---------------|
| Stock | core domain | stock_id, ticker, exchange, sector | has IncomeStatement, BalanceSheet, CashFlowStatement |
| IncomeStatement | core domain | revenue, gross_profit, operating_income, net_income, eps × 5 years | belongs to Stock |
| BalanceSheet | core domain | current_assets, total_assets, current_liabilities, total_liabilities, equity × 5 years | belongs to Stock |
| CashFlowStatement | core domain | operating_cf, investing_cf, financing_cf, capex × 5 years | belongs to Stock |
| FinancialRatio | supporting | roe, roa, gross_margin, operating_margin, debt_ratio, interest_coverage | derived from Stock financials |
| MonthlyRevenue | supporting | year, month, revenue, yoy_growth | belongs to Stock |
| DataSource | external system | name, url, type (API/scraping), coverage | provides data for Stock |

## Ontology Convergence
| Round | Entity Count | New | Changed | Stable | Stability |
|-------|-------------|-----|---------|--------|-----------|
| 1 | 3 | 3 | - | - | N/A |
| 2 | 4 | 1 | 0 | 3 | 75% |
| 3 | 6 | 3 | 0 | 3 | 50% |
| 4 | 6 | 0 | 1 | 5 | 100% |
| 5 | 7 | 1 | 0 | 6 | 86% |

## Recommended Implementation Approach
**Phase 1 — Research (before writing any code)**
Investigate each candidate data source to confirm:
- What fields are available
- How many years of history
- Rate limits / scraping feasibility
- Data format (JSON, HTML, CSV)

**Phase 2 — Field Design**
Based on research findings, define the exact field schema for each financial statement.

**Phase 3 — Implementation**
Extend `data_fetcher.py` with new fetchers. Update `valuation.py` and `screener.py` to consume new fields.

## Interview Transcript
<details>
<summary>Full Q&A (5 rounds)</summary>

### Round 1
**Q:** 目前已有 10 個欄位定義了但永遠是 null。你想要的「增加資料量」範圍是？
**A:** 擴充到更多財務指標
**Ambiguity:** 76% (Goal: 0.30, Constraints: 0.10, Criteria: 0.10, Context: 0.60)

### Round 2
**Q:** 資料來源限制：可接受的資料來源是？
**A:** 可以爬取公開網站
**Ambiguity:** 68% (Goal: 0.30, Constraints: 0.40, Criteria: 0.10, Context: 0.60)

### Round 3
**Q:** 參考 statementdog.com 的資料層級，你最想先加入哪些類別？
**A:** 全部 (多年度損益/EPS、現金流量表、財務比率、月營收+股利) + 「財務三表有什麼就要加什麼」
**Ambiguity:** 47% (Goal: 0.70, Constraints: 0.55, Criteria: 0.20, Context: 0.65)

### Round 4
**Q:** 財務三表的歷史深度需要幾年？
**A:** 5 年（近期趨勢）
**Ambiguity:** 28% (Goal: 0.85, Constraints: 0.65, Criteria: 0.60, Context: 0.70)

### Round 5
**Q:** 財務三表資料需要多常更新？
**A:** 手動執行即可
**Ambiguity:** 20% (Goal: 0.88, Constraints: 0.80, Criteria: 0.70, Context: 0.75)
</details>

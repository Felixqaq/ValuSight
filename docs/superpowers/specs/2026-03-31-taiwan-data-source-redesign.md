# Taiwan Data Source Redesign - ValuSight V1

日期: 2026-03-31
狀態: 已實作
最後確認: 2026-04-09

## 背景

原始目標是把全量依賴 FinMind 的台股基本面流程，改成以 TWSE / TPEX 官方 bulk 資料為主，避免全市場掃描時碰到 FinMind 免費配額限制。

## 已交付結果

- `fetch_stock_universe()` 已改為 TWSE / TPEX 官方 OpenAPI
- `fetch_financials()` 已改為官方資產負債表與損益表 bulk endpoints
- `fetch_valuation_metrics()` 已新增，提供 `PE / PB / Dividend Yield`
- `fetch_prices()` 與 `fetch_market_indicators()` 仍使用 `yfinance`
- `fetch_price_history()` 仍保留給前端圖表，但目前已縮為近一年月頻資料
- featured pilot stock 仍保留 FinMind 詳細三表 / 月營收補件能力

## 目前實際行為

### 全市場公司

全市場普通股目前可取得的重點欄位如下:

- `report_date`
- `current_assets`
- `current_liabilities`
- `total_liabilities`
- `shareholder_equity`
- `shares_outstanding`
- `operating_income`
- `eps_year_1`
- `pe_ratio`
- `pb_ratio`
- `dividend_yield`
- `close_price`
- `week52_high`
- `week52_low`

### featured pilot stock

若指定 `pilot_stock_id`，會額外補入:

- `financial_statements`
  - `income_statement`
  - `balance_sheet`
  - `cash_flow_statement`
- `monthly_revenue`
- `finance_costs`
- `operating_cash_flow`
- `capital_expenditure`

目前輸出範圍已限制為:

- 最近 4 個財報期間
- 最近 12 個月月營收

## 目前已知限制

- `eps_year_2~5` 在 bulk 流程中大多仍為 `None`
- `finance_costs`、`operating_cash_flow`、`capital_expenditure` 對全市場 bulk 流程仍缺
- 因此全市場 `fcf` / `fcf_yield` 多半為空值
- 全市場仍沒有本地保存的完整 line-item 三表資料集

## 估值與篩選影響

- Normalized Earnings:
  - 若缺 `eps_year_2~5`，退化使用 `eps_year_1`
- FCF Yield:
  - 欄位缺失時回傳空值，不中斷 pipeline
- NCAV:
  - 仍可對一般產業使用
- 風控:
  - 目前以 `流動比率 >= 150%` 與 `負債權益比 <= 200%` 為核心
  - 金融股等缺 `current_assets` / `current_liabilities` 時，改以可用欄位判斷

## 實作檔案

- `backend/src/data_fetcher.py`
- `backend/src/valuation.py`
- `backend/src/screener.py`
- `backend/tests/test_data_fetcher.py`
- `backend/tests/test_valuation.py`
- `backend/tests/test_screener.py`

## 後續建議

若下一階段要繼續強化資料面，優先順序建議為:

1. 讓 `price_history` 成為真正可選的展示資料
2. 建立全市場現金流 ETL
3. 建立全市場完整 line-item 三表資料倉

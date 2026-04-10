# Taiwan Data Source Redesign - ValuSight V1

日期: 2026-03-31
狀態: 已實作
最後確認: 2026-04-09

## 背景

原始目標是把全量依賴 FinMind 的台股基本面流程，改成以 TWSE / TPEX 官方 bulk 資料為主，避免全市場掃描時碰到 FinMind 免費配額限制。

## 2026-04-09 後續擴充

這次擴充不是再改一次方向，而是補足 V1 的兩個實際缺口:

- sector `17` 金融類股票在官方資料中 coverage 不完整，因此改為「官方優先，FinMind 只補空值」
- 一般產業所需的 `Altman Z-Score` 已可由現有 bulk 欄位支撐，因此新增為非金融股專用風險指標

這個擴充仍維持原本的原則:

- 全市場主路徑仍以官方資料為主
- FinMind 仍不作全市場 primary source
- 尚未進入全市場現金流 ETL 或完整三表資料倉工程

## 已交付結果

- `fetch_stock_universe()` 已改為 TWSE / TPEX 官方 OpenAPI
- `fetch_financials()` 已改為官方資產負債表與損益表 bulk endpoints
- `fetch_financials()` 現在會對 sector `17` 缺值股票做 FinMind fallback，且不覆寫官方已有欄位
- `fetch_valuation_metrics()` 已新增，提供 `PE / PB / Dividend Yield`
- `fetch_prices()` 與 `fetch_market_indicators()` 仍使用 `yfinance`
- `fetch_price_history()` 仍保留給前端圖表，但目前已縮為近一年月頻資料
- featured pilot stock 仍保留 FinMind 詳細三表 / 月營收補件能力
- `Altman Z-Score` 已新增到估值層，但只對非金融股計算

## 目前實際行為

### 全市場公司

全市場普通股目前可取得的重點欄位如下:

- `report_date`
- `current_assets`
- `current_liabilities`
- `total_assets`
- `total_liabilities`
- `shareholder_equity`
- `retained_earnings`
- `shares_outstanding`
- `revenue`
- `operating_income`
- `ebit`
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
- sector `17` 目前是「官方 + FinMind 補洞」，不是純官方覆蓋
- 因此全市場 `fcf` / `fcf_yield` 多半為空值
- 全市場仍沒有本地保存的完整 line-item 三表資料集

## 估值與篩選影響

- Normalized Earnings:
  - 若缺 `eps_year_2~5`，退化使用 `eps_year_1`
- FCF Yield:
  - 欄位缺失時回傳空值，不中斷 pipeline
- NCAV:
  - 仍可對一般產業使用
- Altman Z-Score:
  - 只對非金融股計算
  - sector `17` 一律輸出空值，避免錯用一般企業公式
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
4. 為 sector `17` 建立更穩定的官方來源或專屬財務模型，逐步降低 fallback 依賴

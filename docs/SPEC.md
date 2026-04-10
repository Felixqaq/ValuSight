# ValuSight Current Spec

更新日期: 2026-04-09

## 1. 產品定位

ValuSight 是一個台股價值投資分析儀表板。後端負責產生靜態 `data.json`，前端直接讀取這份資料來呈現篩選結果、featured stock 詳情、估值摘要與財務視圖。

目前 repo 內的開發重心是:

- 先穩定抓到近一年內足夠支撐估值的資料
- 先算出內在價值與安全邊際
- 全市場先用簡化財務欄位
- 詳細三表仍只保留在 featured pilot stock 驗證模式
- sector `17` 金融股的全市場缺值會以 FinMind 補件

## 2. 技術棧

| 層級 | 技術 | 用途 |
| --- | --- | --- |
| 前端 | Next.js App Router | 靜態頁面與互動式 detail panel |
| UI | Tailwind CSS, shadcn/ui, Recharts | 版面、元件、圖表 |
| 後端 | Python 3.11+, uv | 資料抓取、估值、輸出 |
| 資料處理 | Pandas, NumPy | 批次整理與計算 |
| 官方資料 | TWSE OpenAPI, TPEX OpenAPI | universe、財務基本欄位、估值快照 |
| 補充資料 | yfinance | 最新價格、52 週高低、指數 |
| Pilot / Fallback 補件 | FinMind | featured stock 詳細三表、月營收與 sector `17` 缺值補件 |
| 自動化 | GitHub Actions | 產生並同步 `data.json` |

## 3. 目前目錄與資料交換

核心檔案如下:

- `backend/src/data_fetcher.py`
- `backend/src/valuation.py`
- `backend/src/screener.py`
- `backend/src/exporter.py`
- `backend/src/main.py`
- `frontend/public/data.json`
- `.github/workflows/daily-scan.yml`

資料交換方式:

- 後端輸出到 `backend/output/data.json`
- workflow 會把它複製到 `frontend/public/data.json`
- 前端由 `frontend/lib/data.ts` 直接讀取 `public/data.json`

## 4. 後端資料管道

### 4.1 股票 universe

來源:

- TWSE `/opendata/t187ap03_L`
- TPEX `/mopsfin_t187ap03_O`

規則:

- 只保留 4 位數普通股代碼
- 排除 ETF
- 排除 6 位數權證
- 補出 `ticker`:
  - TWSE -> `{stock_id}.TW`
  - TPEX -> `{stock_id}.TWO`

### 4.2 價格與市場指標

來源:

- `yfinance`

欄位:

- `close_price`
- `week52_high`
- `week52_low`
- `market_cap`
- `volume`
- `taiex_index`
- `vix`

說明:

- `fetch_prices()` 只抓估值與篩選需要的近期價格快照
- `fetch_price_history()` 目前只保留近一年、月頻資料，主要供前端價格對照圖使用

### 4.3 全市場財務基本欄位

來源:

- TWSE / TPEX 官方資產負債表與損益表 bulk endpoints

主要輸出欄位:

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

特性:

- 一般產業可直接映射流動資產 / 流動負債
- sector `17` 金融類股票若官方資料缺值，會以 FinMind 只補空值，不覆寫官方已有欄位
- `total_assets` / `retained_earnings` / `revenue` / `ebit` 主要用於 `Altman Z-Score`
- `eps_year_2~5` 目前 bulk 流程多半為空

### 4.4 全市場估值快照

來源:

- TWSE `BWIBBU_ALL`
- TPEX `tpex_mainboard_peratio_analysis`

輸出欄位:

- `pe_ratio`
- `pb_ratio`
- `dividend_yield`

### 4.5 featured pilot stock

若指定 `pilot_stock_id`，後端會再向 FinMind 抓取單股詳細資料，並覆蓋該股票的簡化欄位。

目前 pilot 額外輸出:

- `financial_statements`
  - `income_statement`
  - `balance_sheet`
  - `cash_flow_statement`
- `monthly_revenue`
- `finance_costs`
- `operating_cash_flow`
- `capital_expenditure`

目前輸出範圍:

- 最近 4 個財報期間
- 最近 12 個月月營收

### 4.6 sector `17` 金融股 fallback

若股票 `sector == '17'`，且官方資料不足以填滿主 pipeline 需要的欄位，後端會向 FinMind 補抓:

- `report_date`
- `total_liabilities`
- `shareholder_equity`
- `operating_income`
- `finance_costs`
- `eps_year_1`
- `operating_cash_flow`
- `capital_expenditure`

規則:

- 官方資料優先
- FinMind 只補空值
- fallback 失敗時不中斷 pipeline，僅保留空值並記錄 warning

## 5. 估值模型

### 5.1 NCAV

```python
ncav_per_share = (current_assets - total_liabilities) / shares_outstanding
```

用途:

- 計算淨流動資產價值
- 與目前股價比較後，產生 `ncav_discount`

### 5.2 FCF Yield

```python
fcf = operating_cash_flow - capital_expenditure
fcf_yield = fcf / market_cap * 100
```

說明:

- 對全市場 bulk 流程，這兩個來源欄位通常缺失
- 缺失時 `fcf` / `fcf_yield` 會是空值，不中斷 pipeline
- 在 pilot stock 上可由 FinMind 補齊

### 5.3 Normalized Earnings

```python
normalized_eps = mean(eps_year_*)
normalized_value = normalized_eps * 10
```

退化邏輯:

- 若只有 `eps_year_1` 有值，直接使用 `eps_year_1`

### 5.4 Altman Z-Score

```python
z = 1.2 * (working_capital / total_assets)
  + 1.4 * (retained_earnings / total_assets)
  + 3.3 * (ebit / total_assets)
  + 0.6 * (market_cap / total_liabilities)
  + 1.0 * (revenue / total_assets)
```

說明:

- 只對非 sector `17` 的一般產業計算
- sector `17` 一律輸出 `null`
- 缺少必要欄位時回傳空值，不中斷 pipeline

## 6. 篩選規則

### 6.1 安全邊際

符合任一條件即通過:

- `close_price < ncav_per_share * 0.7`
- `close_price < normalized_value * 0.7`

### 6.2 風險控制

目前核心條件為:

- `current_ratio >= 150%`
- `debt_to_equity_ratio <= 200%`

補充:

- `current_ratio` 缺失時，`risk_control_pass` 退化為只看 `debt_to_equity_pass`
- `interest_coverage_pass` 仍會輸出，但不是最終 `qualified` 的 gating 條件
- `operating_cash_flow_3y_pass` 仍保留為健康檢查欄位；若沒有歷史 OCF，則輸出空值
- sector `17` 不使用這組規則

### 6.3 sector `17` 金融股篩選

sector `17` 金融股改用專屬檢查:

- `equity_to_assets_ratio >= 5%`
- `eps_year_1 > 0`
- `pb_ratio <= 1.5`
- `pe_ratio <= 15`

規則:

- `risk_control_pass` 由 `equity_to_assets_ratio` 與 `eps_year_1` 判定
- `safety_margin_pass` 由 `pb_ratio` 與 `pe_ratio` 判定
- 不再使用 `current_ratio`、`debt_to_equity_ratio`、`interest_coverage` 當作金融股的 gating 條件

### 6.4 逆向指標

```python
contrarian_drop_pct = (close_price - week52_high) / week52_high * 100
is_contrarian = contrarian_drop_pct <= -30
```

## 7. `data.json` 輸出

頂層欄位:

- `meta`
- `market_confidence`
- `alpha_insight`
- `featured_stock`
- `stocks`

說明:

- `stocks` 只包含 `qualified` 的股票
- `featured_stock` 可存在於 `stocks` 之外
- `market_confidence.avg_margin_of_safety` 欄位名稱維持不變，但前端文案改解讀為「平均估值餘裕」
- 一般產業沿用 `margin_of_safety`
- sector `17` 會改用 `P/B` / `P/E` 相對門檻推算的 valuation buffer
- pilot 模式下常見情況是:
  - `featured_stock` 有資料
  - `stocks` 為空

### 7.1 股票資料重點欄位

每筆 `StockRecord` 目前會包含:

- 基本資料:
  - `stock_id`
  - `ticker`
  - `name`
  - `sector`
  - `exchange`
- 價格與估值:
  - `close_price`
  - `market_cap`
  - `week52_high`
  - `week52_low`
  - `ncav_per_share`
  - `fcf_yield`
  - `normalized_value`
  - `margin_of_safety`
  - `altman_z_score`
  - `altman_zone`
- 額外資訊:
  - `risk_tags`
  - `health_checks`
  - `price_history`
  - `company_details`
  - `valuation_details`
  - `financial_statements`
  - `monthly_revenue`

### 7.2 `price_history`

目前格式仍保留，但資料範圍已縮為近一年月頻:

```json
[
  { "date": "2025-04", "price": 62.5, "intrinsic_value": 35.8 },
  { "date": "2025-05", "price": 58.2, "intrinsic_value": 35.8 }
]
```

用途:

- 只供 detail panel 的價格對照圖
- 不作為內在價值模型的核心輸入

### 7.3 `financial_statements`

這個欄位目前不保證全市場都有。

- featured pilot stock:
  - 通常會有完整近一年三表
- 一般全市場公司:
  - 目前大多為 `null`

## 8. 前端目前行為

前端 detail panel 目前包含以下區塊:

- 估值摘要
- 估值推導
- 公司資料
- 財務報表
- 月營收
- 價格對照
- 健康檢查

目前 UI 對 featured pilot stock 特別友善，因為它通常擁有:

- 三表
- 月營收
- 較完整的估值明細

## 9. 自動化流程

目前 workflow 位於 `.github/workflows/daily-scan.yml`。

高層流程:

1. 安裝 backend 依賴
2. 執行 backend pipeline
3. 將 `backend/output/data.json` 複製到 `frontend/public/data.json`
4. commit 最新資料檔

## 10. 驗證方式

backend:

- `uv run pytest -q`
- `uv run python -m compileall src tests`

frontend:

- 目前 repo 內仍以前端靜態資料渲染為主
- 如需驗證 UI，應另外執行前端 build / dev 流程

## 11. 已知限制

- repo 內沒有「全部台股公司完整三表」本地資料庫
- 全市場公司目前主要只有簡化財務欄位
- `fcf_yield` 對大多數 bulk 公司仍可能是空值
- sector `17` 目前依賴 FinMind 補件，不是完整官方-only coverage
- `Altman Z-Score` 目前刻意不套用到金融股
- `price_history` 仍存在於 schema，但它是展示資料，不是估值核心
- repo 內的 JSON 快照代表當下測試或輸出結果，不代表完整資料倉

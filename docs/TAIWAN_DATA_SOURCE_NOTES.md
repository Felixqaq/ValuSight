# Taiwan Data Source Notes

更新日期: 2026-04-09

## 目前實作狀態

ValuSight 目前已從「全量依賴 FinMind 基本面」切到「官方 bulk 資料為主」，但不再把 FinMind 只限於單股 pilot。

目前策略改為:

- 一般產業:
  - 官方 bulk 為主
- sector `17` 金融類股票:
  - 官方資料優先
  - 若主 pipeline 需要的欄位缺失，才以 FinMind 補件
- featured pilot stock:
  - 仍保留 FinMind 詳細三表與月營收

- 股票 universe:
  - TWSE `https://openapi.twse.com.tw/v1/opendata/t187ap03_L`
  - TPEX `https://www.tpex.org.tw/openapi/v1/mopsfin_t187ap03_O`
- 財務基本欄位:
  - TWSE / TPEX 官方資產負債表與損益表 bulk endpoints
  - 目前供估值與篩選使用的核心欄位為 `current_assets`、`current_liabilities`、`total_assets`、`total_liabilities`、`shareholder_equity`、`retained_earnings`、`shares_outstanding`、`revenue`、`operating_income`、`ebit`、`eps_year_1`
- 估值快照:
  - TWSE `BWIBBU_ALL`
  - TPEX `tpex_mainboard_peratio_analysis`
  - 提供 `pe_ratio`、`pb_ratio`、`dividend_yield`
- FinMind fallback:
  - `TaiwanStockFinancialStatements`
  - `TaiwanStockBalanceSheet`
  - `TaiwanStockCashFlowsStatement`
  - sector `17` 缺洞時只補 `report_date`、`total_liabilities`、`shareholder_equity`、`operating_income`、`finance_costs`、`eps_year_1`、`operating_cash_flow`、`capital_expenditure`
- 價格與市場指標:
  - `yfinance`
  - `fetch_prices()` 取最新收盤價、52 週高低點、市值
  - `fetch_price_history()` 目前縮到近一年月頻資料，用於前端價格對照圖
- 單股詳細模式:
  - 若指定 `pilot_stock_id`，才用 FinMind 補抓詳細三表與月營收
  - 詳細三表只保留最近 4 個申報期間
  - 月營收只保留最近 12 個月

## 目前覆蓋範圍

- universe 目標是上市櫃 4 位數普通股
- ETF、權證、非普通股代碼不納入
- 全市場公司可拿到的是「簡化財務欄位」，不是完整 line-item 三表
- sector `17` 的 coverage 不再完全受限於官方金融 / 保險 bulk 清單
- 官方已覆蓋的金融股欄位不會被 FinMind 覆寫；FinMind 只補空值
- 完整 `financial_statements` 與 `monthly_revenue` 目前只保證在 featured pilot stock 上存在

## 估值相關現況

目前四個估值模型的資料需求與限制如下:

- NCAV:
  - 依賴 `current_assets`、`total_liabilities`、`shares_outstanding`
  - 可直接使用官方 bulk 財報欄位
- Normalized Earnings:
  - 目前實務上多半只拿得到 `eps_year_1`
  - 當 `eps_year_2~5` 缺失時，直接退化使用 `eps_year_1`
- FCF Yield:
  - 對大多數非金融全市場 bulk 資料通常缺 `operating_cash_flow` 與 `capital_expenditure`
  - 因此多數公司 `fcf` / `fcf_yield` 仍為空值
  - 在 pilot stock 與部分 sector `17` fallback 上可由 FinMind 補齊
- Altman Z-Score:
  - 依賴 `working_capital`、`retained_earnings`、`ebit`、`market_cap`、`revenue`、`total_assets`、`total_liabilities`
  - 目前只對非 sector `17` 的一般產業計算
  - sector `17` 直接輸出 `null`，避免對金融股硬套公式

## 金融股篩選現況

sector `17` 現在不再沿用一般產業的健康檢查。

目前金融股專屬檢查為:

- `股東權益 / 資產 >= 5%`
- `年化 EPS > 0`
- `P/B <= 1.5x`
- `P/E <= 15x`

說明:

- 前兩項作為金融股 `risk_control_pass`
- 後兩項作為金融股 `safety_margin_pass`
- 這比直接套用 `流動比率`、`負債權益比`、`利息保障倍數` 更符合金控 / 銀行 / 保險的財務結構
- `market_confidence` 與 `alpha_insight` 也同步改為金融股可讀的摘要邏輯，不再直接沿用負的 `margin_of_safety`

## 目前 repo 內的資料快照

- `backend/output/data.json`
  - 後端最新輸出位置
- `backend/output/pilot-2408.json`
  - 單股 pilot 快照
- `frontend/public/data.json`
  - 前端實際讀取的 JSON

注意:

- repo 內的 JSON 快照不代表「完整全市場三表資料庫」
- `stocks` 陣列只會保存通過篩選的標的
- 若是 pilot 模式，可能會出現 `featured_stock` 有內容、但 `stocks` 為空的情況

## 已知缺口

- 尚未建立「全市場完整三表 line-item」本地資料集
- 尚未建立穩定可重跑的全市場現金流 ETL
- sector `17` 目前仍依賴 FinMind 補洞，不是完整官方-only 解法
- `price_history` 仍屬前端展示用途，並非內在價值計算的核心輸入
- `yfinance` 仍是價格與市場指標依賴點

## 建議後續方向

若目標是先穩定計算內在價值，優先順序建議如下:

1. 維持近一年財報與價格視窗，避免不必要的長歷史抓取成本
2. 將 `price_history` 視為可選展示資料，而非 pipeline 必要步驟
3. 若要補齊全市場 FCF，下一步應走官方資料 ETL 或 MOPS/XBRL 整併，而不是猜測不存在的 bulk JSON endpoint
4. 若要補齊全市場完整三表，應新增獨立的財報倉儲流程，而不是只靠 `data.json`
5. 若要對金融股做更嚴謹估值，應另建金融股專屬模型，不使用 Altman Z-Score 這類一般產業公式

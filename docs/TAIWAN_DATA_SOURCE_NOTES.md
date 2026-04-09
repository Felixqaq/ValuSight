# Taiwan Data Source Notes

更新日期: 2026-04-09

## 目前實作狀態

ValuSight 目前已從「全量依賴 FinMind 基本面」切到「官方 bulk 資料為主，FinMind 只保留單股 pilot 詳細資料」。

- 股票 universe:
  - TWSE `https://openapi.twse.com.tw/v1/opendata/t187ap03_L`
  - TPEX `https://www.tpex.org.tw/openapi/v1/mopsfin_t187ap03_O`
- 財務基本欄位:
  - TWSE / TPEX 官方資產負債表與損益表 bulk endpoints
  - 目前供估值與篩選使用的核心欄位為 `current_assets`、`current_liabilities`、`total_liabilities`、`shareholder_equity`、`shares_outstanding`、`operating_income`、`eps_year_1`
- 估值快照:
  - TWSE `BWIBBU_ALL`
  - TPEX `tpex_mainboard_peratio_analysis`
  - 提供 `pe_ratio`、`pb_ratio`、`dividend_yield`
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
- 完整 `financial_statements` 與 `monthly_revenue` 目前只保證在 featured pilot stock 上存在

## 估值相關現況

目前三個估值模型的資料需求與限制如下:

- NCAV:
  - 依賴 `current_assets`、`total_liabilities`、`shares_outstanding`
  - 可直接使用官方 bulk 財報欄位
- Normalized Earnings:
  - 目前實務上多半只拿得到 `eps_year_1`
  - 當 `eps_year_2~5` 缺失時，直接退化使用 `eps_year_1`
- FCF Yield:
  - 對全市場 bulk 資料通常缺 `operating_cash_flow` 與 `capital_expenditure`
  - 因此多數公司 `fcf` / `fcf_yield` 仍為空值
  - 在 pilot stock 上可由 FinMind 補齊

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
- 尚未建立官方現金流量資料的全市場 ETL
- `price_history` 仍屬前端展示用途，並非內在價值計算的核心輸入
- `yfinance` 仍是價格與市場指標依賴點

## 建議後續方向

若目標是先穩定計算內在價值，優先順序建議如下:

1. 維持近一年財報與價格視窗，避免不必要的長歷史抓取成本
2. 將 `price_history` 視為可選展示資料，而非 pipeline 必要步驟
3. 若要補齊全市場 FCF，下一步應走官方資料 ETL 或 MOPS/XBRL 整併
4. 若要補齊全市場完整三表，應新增獨立的財報倉儲流程，而不是只靠 `data.json`

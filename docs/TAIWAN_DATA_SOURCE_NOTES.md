# Taiwan Data Source Notes

更新日期: 2026-03-31

## 目前狀態

- backend 目前的 pipeline 主要依賴 `FinMind + yfinance`
- `fetch_stock_universe()` 已修正為:
  - 只保留 4 位數台股代碼
  - 排除 ETF
  - 排除 6 位數權證
  - 可自動使用 `FINMIND_TOKEN`
- `yfinance.download()` 已改成單執行緒，避免大批量掃描時出現 `database is locked`
- backend 測試目前通過: `6 passed`

## 已確認的問題

### 1. FinMind 無法支撐全市場掃描

- 全台股一般股票 universe 約 `2,492` 檔
- 現行 pipeline 若逐檔抓三張基本面表:
  - `TaiwanStockBalanceSheet`
  - `TaiwanStockFinancialStatements`
  - `TaiwanStockCashFlowsStatement`
- 粗估需要約 `2,492 x 3 = 7,476` 次 FinMind 請求
- 實測 FinMind 回傳 `402 Payment Required`
- 回應內容:

```text
{"msg":"Requests reach the upper limit. https://finmindtrade.com/","status":402}
```

- 結論: 以目前帳號/配額，無法直接完成全台股完整掃描

### 2. yfinance 對台股大批量抓取不夠穩定

- 在全量掃描時曾出現:
  - `possibly delisted`
  - `OperationalError('database is locked')`
- `database is locked` 應是 yfinance 本地快取與多執行緒衝突
- 已先改為 `threads=False`

### 3. 免費官方資料較分散

- 不像 FinMind 那樣有單一、整理好的台股基本面 API
- 若改走免費官方資料，需要自行整合:
  - TWSE
  - TPEx
  - data.gov.tw
  - 可能還要補 MOPS/XBRL

## 已查到的免費台股資料源

### A. 股票宇宙

- 上市公司基本資料
  - https://data.gov.tw/dataset/18419
- 上櫃公司基本資料
  - https://data.gov.tw/dataset/25036
- 官方 OpenAPI 說明
  - https://openapi.twse.com.tw/v1/swagger.json
  - https://www.tpex.org.tw/openapi/swagger.json

用途:

- 建立台股 universe
- 區分上市 / 上櫃
- 取得公司代碼、公司名稱、產業別等基礎欄位

### B. 價格與成交量

- 上市個股日成交資訊
  - https://data.gov.tw/en/datasets/11549
- 上市個股日收盤價與月均價
  - https://data.gov.tw/en/datasets/11548
- 上櫃行情 / 歷史資料入口
  - https://www.tpex.org.tw/en-us/mainboard/trading/info/stock-pricing.html
  - https://www.tpex.org.tw/en/stock/aftertrading/otc_quotes_no1430/stk_wn1430.php

用途:

- 取代 `yfinance` 的台股日價資料
- 自建 52 週高低點與歷史價格序列

### C. 本益比 / 殖利率 / 股價淨值比

- 上市股票個股本益比、殖利率、股價淨值比
  - https://data.gov.tw/dataset/11764
- 上櫃股票個股本益比、殖利率、股價淨值比
  - https://data.gov.tw/dataset/11373

用途:

- 可作為價值篩選的免費估值欄位
- 特別適合第一版先做 PB / PE / Dividend Yield 導向的篩選器

### D. 月營收

- 上市公司月營收
  - https://data.gov.tw/en/datasets/18420
- 上櫃公司月營收
  - https://data.gov.tw/dataset/56510

用途:

- 可用於基本成長性/趨勢輔助
- 不足以完全取代完整財報，但可以補強營運面訊號

### E. 財報資料

已找到的免費官方資料集:

- 上市公司綜合損益表(一般業)
  - https://data.gov.tw/en/datasets/91998
- 上市公司資產負債表(一般業)
  - https://data.gov.tw/en/datasets/94831
- 上櫃公司財報資訊(一般業)
  - https://data.gov.tw/dataset/94865
- 上櫃公司資產負債表(一般業)
  - https://data.gov.tw/en/datasets/91967

補充:

- data.gov.tw 上還有依產業拆分的版本，例如保險業、金控業、證券期貨業
- 若要做完整全市場版，可能需要把一般業與特殊產業資料集合併

用途:

- 可取代部分 `FinMind` 基本面欄位
- 至少能支撐:
  - 流動資產
  - 流動負債
  - 總負債
  - 股東權益
  - EPS
  - 營業利益

## 目前還沒找到的免費官方替代

### 1. 乾淨、可直接 bulk 抓的現金流量資料 API

- 目前沒有找到一個像 FinMind 那樣好用、免費、適合直接程式化全市場抓取的官方現金流量 API
- 因此現行策略中的這些欄位可能要先暫緩或改寫:
  - `operating_cash_flow`
  - `capital_expenditure`
  - `fcf`
  - `fcf_yield`

### 2. 免費、官方、單一入口的完整財報 line-item API

- 免費資料存在，但分散在 data.gov / TWSE / TPEx / MOPS
- 如果要維持現在這種「直接拿整理好欄位」的開發體驗，需要自己做 ETL

## 已查到但不是免費首選的資料源

### 1. Fugle Marketdata API

- 官方文件:
  - https://developer.fugle.tw/docs/data/intro
  - https://developer.fugle.tw/docs/data/http-api/getting-started/
  - https://developer.fugle.tw/docs/pricing
- 優點:
  - 文件好
  - 台股行情資料完整
  - 適合取代 yfinance
- 缺點:
  - 進階使用需要付費

### 2. TEJ API

- 官方文件:
  - https://api.tej.com.tw/
  - https://api.tej.com.tw/documents.html
  - https://api.tej.com.tw/document_rest.html
  - https://www.tejwin.com/en/solution/taiwan-stock-data/
- 優點:
  - 台股資料完整
  - 很適合做穩定的基本面掃描
- 缺點:
  - 商業方案

### 3. MOPS Push Server / TWSE Data E-Shop

- 官方頁面:
  - https://www.twse.com.tw/en/products/information/history.html
  - https://eshop.twse.com.tw/en/mops/list
- 補充:
  - 看起來較完整、較適合 bulk 的財報路徑偏付費

## 建議的免費實作方向

### 第一階段

改成先用免費官方資料做出可跑版本，不追求完全複製 FinMind 欄位:

- universe: `TWSE + TPEx` 基本資料
- prices: `TWSE + TPEx` 日價資料
- valuation factors:
  - `PE`
  - `PB`
  - `Dividend Yield`
- financial basics:
  - `Current Assets`
  - `Current Liabilities`
  - `Total Liabilities`
  - `Equity`
  - `EPS`
  - `Operating Income`

### 第二階段

再決定以下二選一:

- 路線 A: 繼續挖免費官方資料，把 MOPS/XBRL 納進來，自建現金流量 ETL
- 路線 B: 保留免費版核心功能，將 FCF/CapEx 相關條件先拿掉

## 明天建議直接接續的工作

1. 先定義第一版免費資料模型
2. 實作新的 `fetch_stock_universe()`
3. 用官方資料取代 `fetch_prices()`
4. 補一個新的 `fetch_valuation_metrics()`
5. 重新設計 `fetch_financials()`，先只支援免費可穩定取得的欄位
6. 視欄位落差調整 `valuation.py` 與 `screener.py`

## 備註

- 今天已驗證:
  - ETF 問題已修正
  - 權證問題已修正
  - yfinance 大批量鎖表問題已做穩定性修正
- 真正阻塞全市場掃描的是 FinMind 配額，不是本地程式壞掉

## 直接對照目前 backend 的欄位依賴

目前 `backend/src/data_fetcher.py`、`valuation.py`、`screener.py` 實際依賴的欄位如下。

### 1. `fetch_stock_universe()`

目前輸出欄位:

- `stock_id`
- `stock_name`
- `sector`
- `market_type`
- `exchange`
- `ticker`

用途:

- 後續所有價格、財報、匯出都靠這份 universe 當主鍵
- `ticker` 目前是為了 `yfinance` 才組出來的 `1101.TW` / `6488.TWO`

### 2. `fetch_prices()`

目前輸出欄位:

- `close_price`
- `week52_high`
- `week52_low`
- `market_cap`
- `volume`
- `shares_outstanding_yf`

用途:

- `close_price` / `week52_high` / `week52_low` 給估值與逆向指標
- `market_cap` 給 FCF Yield
- `shares_outstanding_yf` 在 `shares_outstanding` 缺值時可作為 NCAV 備援

### 3. `fetch_financials()`

目前輸出欄位:

- `report_date`
- `current_assets`
- `total_liabilities`
- `current_liabilities`
- `shareholder_equity`
- `shares_outstanding`
- `operating_income`
- `finance_costs`
- `operating_cash_flow`
- `capital_expenditure`
- `eps_year_1` ~ `eps_year_5`
- `operating_cash_flow_year_1` ~ `operating_cash_flow_year_3`

### 4. `valuation.py`

目前三個模型實際依賴:

- NCAV:
  - `current_assets`
  - `total_liabilities`
  - `shares_outstanding` 或 `shares_outstanding_yf`
  - `close_price`
- FCF Yield:
  - `operating_cash_flow`
  - `capital_expenditure`
  - `market_cap`
- Normalized Earnings:
  - `eps_year_1` ~ `eps_year_5`
  - `close_price`

### 5. `screener.py`

目前風險與標記實際依賴:

- 流動比率:
  - `current_assets`
  - `current_liabilities`
- 近 3 年營運現金流:
  - `operating_cash_flow_year_1` ~ `operating_cash_flow_year_3`
- 逆向指標:
  - `close_price`
  - `week52_high`
- 負債權益比:
  - `total_liabilities`
  - `shareholder_equity`
- 利息保障倍數:
  - `operating_income`
  - `finance_costs`

結論:

- 真正不能直接被免費官方資料無痛取代的，不是全部 pipeline
- 卡最兇的是:
  - `operating_cash_flow`
  - `capital_expenditure`
  - `operating_cash_flow_year_*`
- 這代表第一版免費資料方案，最需要處理的是:
  - `FCF Yield` 模型怎麼降級
  - `risk_control_pass` 怎麼改寫

## 建議的免費官方版資料契約

最務實的作法不是一次重寫所有 downstream 邏輯，而是:

- 保持 DataFrame 主欄位結構盡量不變
- 免費官方抓不到的欄位先明確回傳 `None`
- 再讓 `valuation.py` / `screener.py` 對缺值做「可降級」處理

### V1 必保留欄位

這些欄位在免費官方路線下，應優先保證可產出:

- `stock_id`
- `stock_name`
- `sector`
- `exchange`
- `ticker`
- `close_price`
- `week52_high`
- `week52_low`
- `volume`
- `report_date`
- `current_assets`
- `total_liabilities`
- `current_liabilities`
- `shareholder_equity`
- `shares_outstanding`
- `operating_income`
- `finance_costs`
- `eps_year_1` ~ `eps_year_5`

### V1 可接受先留空的欄位

- `market_cap`
- `shares_outstanding_yf`
- `operating_cash_flow`
- `capital_expenditure`
- `operating_cash_flow_year_1`
- `operating_cash_flow_year_2`
- `operating_cash_flow_year_3`

### V1 建議新增的中介欄位

為了讓免費資料路線更好維護，建議在 normalize 階段多保留幾個中介欄位:

- `source_exchange`:
  - `TWSE` / `TPEX`
- `source_dataset`:
  - 方便追蹤此列來自哪個官方資料集
- `statement_type`:
  - 一般業 / 金融業 / 保險業 / 其他特殊產業
- `data_quality_flags`:
  - 例如 `missing_finance_costs`
  - 例如 `missing_5y_eps`
  - 例如 `market_cap_derived_from_price_and_shares`

## 欄位映射的工程策略

### 1. Universe

免費官方版 `fetch_stock_universe()` 應維持與現有函式一樣的輸出欄位，只是來源改為:

- `TWSE` 上市公司基本資料
- `TPEx` 上櫃公司基本資料

轉換原則:

- `stock_id` 保持 4 位數普通股過濾規則
- `stock_name` 直接沿用官方公司名稱
- `exchange` 由資料源直接標記 `TWSE` / `TPEX`
- `ticker` 仍可保留 `1101.TW` / `6488.TWO`

保留 `ticker` 的原因:

- 即使未來逐步移除 `yfinance`，目前 `exporter` / `price_history` / 前端資料格式都還在用
- 先保留可減少大範圍連動修改

### 2. Prices

免費官方版 `fetch_prices()` 的目標，是取代目前對 `yfinance.download()` 的大批量依賴。

V1 建議:

- `close_price`
  - 由官方日價資料提供
- `volume`
  - 由官方日成交資料提供
- `week52_high` / `week52_low`
  - 由官方歷史日價自行回算
- `market_cap`
  - 若官方日價來源沒有直接欄位，先用 `close_price * shares_outstanding`

注意:

- `market_cap` 在免費官方版不一定能當天精準取得
- 但若能用最新股本近似，足夠支撐初版排序與顯示

### 3. Financials

免費官方版 `fetch_financials()` 不應再假設會拿到像 FinMind 那樣已標準化的英文 `type`。

需要新增一層 normalization:

- 將官方原始欄位或中文科目名稱
- 映射到目前 backend 使用的 canonical 欄位

V1 優先映射:

- `current_assets`
- `total_liabilities`
- `current_liabilities`
- `shareholder_equity`
- `shares_outstanding`
- `operating_income`
- `finance_costs`
- `eps_year_*`

V1 暫不強求:

- `operating_cash_flow`
- `capital_expenditure`
- `operating_cash_flow_year_*`

### 4. Valuation Metrics

目前 notes 裡已找到官方免費的:

- `PE`
- `PB`
- `Dividend Yield`

這組資料不一定要塞進現有 `fetch_financials()`。

比較乾淨的做法是新增:

- `fetch_valuation_metrics()`

輸出欄位:

- `stock_id`
- `pe_ratio`
- `pb_ratio`
- `dividend_yield`

用途:

- 第一版就算先把 FCF 模型降級，前端與篩選器仍可用 `PB` / `PE` / `Dividend Yield` 提供價值訊號

## 功能降級與相容策略

### 1. NCAV 模型可保留

NCAV 只需要:

- `current_assets`
- `total_liabilities`
- `shares_outstanding`
- `close_price`

這條在免費官方版最有機會完整保住。

### 2. Normalized Earnings 模型大致可保留

前提是能穩定整理出最近 5 年 EPS。

但要注意一個重要實作細節:

- 現有程式的 `_latest_report_per_year()` 是「每年取最後一筆」
- 若官方資料是季報累積數或不同格式，不能直接假設最後一筆就是可比較的全年 EPS

因此:

- `eps_year_*` 的生成規則需要明確重寫
- 最好在 normalize 階段就直接產出年化後的 EPS，而不是把這個責任留給 `valuation.py`

### 3. FCF Yield 模型建議在 V1 暫停

原因很直接:

- 缺少穩定、免費、官方、可 bulk 化的現金流量資料
- 若硬湊，穩定性與維護成本都會很差

V1 建議作法:

- `valuation.py` 保留 `calculate_fcf_yield()` 但允許全欄位為空
- 若 `operating_cash_flow` 或 `capital_expenditure` 不可用，則:
  - `fcf`
  - `fcf_yield`
  - `fcf_is_undervalued`
  - 全部回傳 `NaN` / `False` 或明確標記 unavailable

### 4. `risk_control_pass` 需要改寫

目前 `screen_stocks()` 寫死:

- `current_ratio_pass`
- `operating_cash_flow_3y_pass`

免費官方 V1 若沒有 3 年 OCF，現狀會導致:

- 大量股票直接因資料缺失而 fail
- 這不是投資邏輯上的 fail，而是資料來源切換造成的假陰性

V1 建議改成以下其中一種:

- 方案 A:
  - `risk_control_pass = current_ratio_pass`
  - `operating_cash_flow_3y_pass` 僅作顯示，不作 hard gate
- 方案 B:
  - `risk_control_pass = current_ratio_pass & debt_to_equity_pass`
  - 用免費可取到的資產負債表欄位補一個替代 gate

我較偏向方案 B，因為:

- 仍保留「不能只看便宜，還要看體質」的精神
- 不會因現金流欄位缺席讓結果全變形

### 5. `fetch_market_indicators()` 不必急著一起換掉

目前 `yfinance` 最痛的是:

- 台股全市場大批量抓價
- 大批量 metadata

但 `^TWII` / `^VIX` 這種少量市場指標:

- 請求量小
- 穩定性問題遠低於全市場掃描

所以:

- `fetch_market_indicators()` 可先保留不動
- 先把 bulk 台股資料移出 `yfinance`

## 推薦的重構方式

不要直接在現有函式裡塞一大堆 `if exchange == ...` 的條件分支。

建議改成兩層:

### 第一層: source adapter

例如:

- `fetch_stock_universe_finmind()`
- `fetch_stock_universe_official()`
- `fetch_prices_yfinance()`
- `fetch_prices_official()`
- `fetch_financials_finmind()`
- `fetch_financials_official()`

### 第二層: stable public API

保留現在對外名稱:

- `fetch_stock_universe()`
- `fetch_prices()`
- `fetch_financials()`

再用參數或環境變數切 source:

```python
DATA_SOURCE_MODE=finmind
DATA_SOURCE_MODE=official_free
```

好處:

- 可以逐步切換，不用一次砍掉舊流程
- 測試可以新舊路徑並存
- 一旦官方版出問題，回退成本低

## 建議的實作順序

### Step 1. 先做 schema compatibility

先明確定義免費官方版也要回傳的欄位集合。

目標:

- downstream 先不用大改 merge 邏輯
- 只處理「缺值怎麼算」這件事

### Step 2. 重寫 `fetch_stock_universe()`

先把 universe 從 FinMind 切掉。

原因:

- 這是整條 pipeline 的入口
- 完成後就能先把普通股、上市櫃分類、公司名稱穩定下來

### Step 3. 重寫 `fetch_prices()` 與 `fetch_price_history()`

這一步完成後，可先移除最不穩定的 bulk `yfinance` 依賴。

重點:

- 官方日價資料 normalize
- 自建 52 週高低點
- 必要時為歷史價格做月度或日度回補流程

### Step 4. 新增 `fetch_valuation_metrics()`

把免費可用的:

- `PE`
- `PB`
- `Dividend Yield`

先接進 pipeline。

這樣就算 FCF 還沒補，也能讓前端先顯示更像「價值分析產品」的欄位。

### Step 5. 重寫 `fetch_financials()`

優先只支援:

- 一般業
- 可穩定對應的資產負債表與損益表欄位

特殊產業先明確標註:

- `statement_type = financial`
- 或直接先跳過，避免混入錯誤欄位

### Step 6. 調整 `valuation.py` / `screener.py`

這一步不是為了加新功能，而是讓它們對缺資料更誠實。

至少要做到:

- FCF 欄位缺失時不報錯
- OCF 歷史缺失時不把所有股票都判定為不合格
- health check 顯示 `N/A` 時有一致邏輯

### Step 7. 補測試

至少要補這幾類:

- 官方 universe merge 後仍只保留 4 位數普通股
- 官方價格資料可正確回推出 `week52_high` / `week52_low`
- 官方 financial normalize 後可產出 canonical 欄位
- 缺 `operating_cash_flow` / `capital_expenditure` 時估值函式不崩潰
- 缺 `operating_cash_flow_year_*` 時篩選器仍可依替代 gate 運作

## 現在最值得先做的決策

如果今天就要開始改 code，我認為先決定這三件事最重要:

1. V1 是否正式拿掉 `FCF Yield` 作為 hard screening 條件
2. `risk_control_pass` 要選方案 A 還是方案 B
3. 特殊產業財報第一版要先跳過，還是先用一般業欄位硬對

我的建議:

1. 是，V1 先停用 FCF hard gate
2. 選方案 B
3. 特殊產業第一版先跳過

原因:

- 這三個決策可以大幅降低資料清洗複雜度
- 也最能避免做出「看似全市場、實際欄位錯置」的假完整版本

## 目前仍需特別注意的風險

### 1. EPS 的年度化邏輯

- 官方資料若是季累計值，不能直接拿最後一筆當全年 EPS
- 這是 `Normalized Earnings` 準確度的核心風險

### 2. 特殊產業報表科目不一致

- 金控、保險、證券期貨業的科目通常不能直接套一般業 mapping
- 第一版若強上，錯誤率可能比缺資料更糟

### 3. `market_cap` 的近似值問題

- 若改用 `close_price * shares_outstanding`，要接受這可能不是完全即時股本
- 但初版可以接受，前提是文件裡要講清楚

### 4. 中文科目名稱 normalization

- FinMind 目前幫忙做掉很多科目標準化
- 官方資料版若不建立 mapping layer，後面程式會變得非常脆弱

## 建議把這份 notes 視為今天的實作基準

今天如果正式開工，最合理的切法是:

1. 先讓 `fetch_stock_universe()` 不再依賴 FinMind
2. 再把 `fetch_prices()` 從 bulk `yfinance` 切到官方資料
3. 然後把 `valuation.py` / `screener.py` 改成容忍免費版缺欄位
4. 最後才處理 `fetch_financials()` 的細節 mapping

這樣能先拆掉最大的穩定性與配額風險，再慢慢處理最複雜的財報清洗問題。

# 擴大財務歷史視窗 TODO

## 背景

目前後端雖然有保留 `eps_year_2~5`、`operating_cash_flow_year_1~3` 這些欄位，但實際主流程大多只拿到最新一期資料：

- `backend/src/data_fetcher.py` 會先把官方資產負債表 / 損益表壓成每家公司最新一筆
- `backend/src/valuation.py` 雖然支援 `eps_year_*` 平均，但實際上常退化成只用 `eps_year_1`
- `backend/src/screener.py` 的 `operating_cash_flow_3y_pass` 因為沒有歷史現金流，幾乎等於失效

結果是目前比較像「最新一年/最新一季快照篩選」，很容易把景氣循環股、一次性高低點，或只是短期波動的公司誤判成好公司或壞公司。

## 目標

- 讓全市場篩選至少能吃到最近 `5` 個年度的獲利歷史
- 維持目前「官方 bulk 為主、FinMind 只補洞 / 單股 detail」的方向
- 先補資料層，再調整估值與篩選，避免前端 schema 大改
- 讓「好的公司」判斷不再只看最新一期，而是看多年度穩定度

## 問題定位

### 1. 資料層目前只保留最新一筆

目前 `fetch_financials()` 會把官方資料先做最新值收斂，後面再把：

- `eps_year_2`
- `eps_year_3`
- `eps_year_4`
- `eps_year_5`
- `operating_cash_flow_year_1~3`

全部留成 `None`。

這代表資料 schema 看起來像有歷史，其實全市場 bulk 路徑並沒有真的把歷史資料放進來。

### 2. 常態化 EPS 幾乎退化成單一年份

目前 `calculate_normalized_earnings()` 的公式沒有問題，問題在上游沒有餵進足夠歷史，所以：

- `normalized_eps` 常常幾乎等於 `eps_year_1`
- `normalized_value` 很容易被最新一年的高低波動帶著走

### 3. 篩選邏輯缺少「好公司」的歷史品質檢查

目前 `qualified` 主要還是：

- 安全邊際
- 最新一期風控

但少了多年度獲利穩定度，所以沒有辦法把「便宜但品質差」和「便宜且長期穩定」分得夠開。

## 設計原則

- 不改成 FinMind 全市場 primary source
- 不新增 dependency
- 儘量維持 `run_pipeline()` 與輸出 JSON 的相容性
- 歷史計算放在 backend，不把核心判斷邏輯丟到 frontend
- 先做低風險高報酬的改動：先補 `EPS` 多年度，再補現金流歷史

## 建議方案

### Phase 1: 把官方財報從單點快照改成多年度歷史

目標：先讓 `eps_year_1~5` 真正有值，這是最直接改善篩選品質的第一步。

#### 要改的檔案

- `backend/src/data_fetcher.py`
- `backend/tests/test_data_fetcher.py`

#### 具體改法

1. 新增歷史視窗常數

- `DEFAULT_FINANCIAL_HISTORY_YEARS = 5`
- 若後續要補現金流，可另外加 `DEFAULT_CASHFLOW_HISTORY_YEARS = 3`

2. 不要太早做 `_select_latest_records()`

- 官方 balance / income raw 資料先保留多期
- 改成先依 `stock_id + fiscal_year` 分組，再決定每年要保留哪一筆

3. 新增年度挑選 helper

建議新增這類 helper：

- `_select_latest_records_by_stock_year(...)`
- `_prefer_full_year_record(...)`
- `_build_annual_history_slots(...)`

4. 年度選取規則要避免把季資料誤當完整年度

- 優先使用 `season == 4` 或 `report_date` 落在 `12/31` 的完整年度資料
- 如果最新年度還沒出年報，`eps_year_1` 可以退化使用最新季的年化值
- 但 `eps_year_2~5` 應優先保留完整年度，不要被 `Q1/Q2/Q3` 年化值污染

5. 維持目前輸出 schema

- `report_date` 仍保留「最新可用一期」
- `current_assets`、`total_assets`、`shareholder_equity` 這類 snapshot 欄位先維持最新值
- 新增價值最大的歷史填充：`eps_year_1~5`

#### 這階段先不要做的事

- 不急著改 frontend
- 不急著把完整三表 line-item 全市場化
- 不急著把所有 balance/income 指標都做成 `year_1~5`

先把 `EPS` 的 5 年資料補齊，就能立刻改善估值與篩選品質。

### Phase 2: 讓估值真的吃到完整年度歷史

目標：讓 `normalized_eps` 不再只是最新一年 EPS 的別名。

#### 要改的檔案

- `backend/src/valuation.py`
- `backend/tests/test_valuation.py`
- `backend/src/exporter.py`

#### 具體改法

1. 調整 `normalized_eps` 的使用規則

- 優先使用最近 `5` 個完整年度 `EPS` 做平均
- 如果完整年度不足，再退化回目前邏輯
- 若最新 `eps_year_1` 是「最新季年化值」，不要無條件跟完整年度混平均

2. 新增歷史品質指標

建議至少補這些衍生欄位：

- `eps_positive_years_5y`
- `eps_negative_years_5y`
- `eps_history_count`
- `eps_stability_pass`

建議規則先從簡單可驗證開始：

- 近 5 年至少 4 年 EPS > 0
- 或近 3 年連續 EPS > 0

3. 更新 export 說明文字

目前 `frontend` 與輸出的 `valuation_details.normalized_eps_formula` 還在描述：

- `常態化 EPS = 歷史 EPS 平均；若 eps_year_2~5 缺值則直接採用 eps_year_1`

補完多年度歷史後，這段公式說明也要同步更新，避免 UI 說法和實際邏輯不一致。

### Phase 3: 把「好公司」判斷升級成多年度品質篩選

目標：不要只找便宜公司，而是找便宜且有歷史品質的公司。

#### 要改的檔案

- `backend/src/screener.py`
- `backend/tests/test_screener.py`

#### 具體改法

1. 一般產業

保留現在已有的：

- `safety_margin_pass`
- `current_ratio_pass`
- `debt_to_equity_pass`

但新增一個歷史品質 gate：

- `earnings_quality_pass`

建議第一版規則：

- `eps_positive_years_5y >= 4`

然後把最終條件改成：

- `qualified = safety_margin_pass & risk_control_pass & earnings_quality_pass`

2. 金融股

目前金融股只看：

- `equity_to_assets_ratio >= 5%`
- `eps_year_1 > 0`
- `pb_ratio <= 1.5`
- `pe_ratio <= 15`

建議把單一年份 EPS 條件升級成歷史條件：

- `近 5 年至少 4 年 EPS > 0`

這樣比較不會因為某一年短期獲利波動，就把本來不錯的金融股錯殺，或把一次性獲利的公司誤判成好公司。

3. Health checks 同步升級

新增可讀的多年度健康檢查，例如：

- `近 5 年 EPS 至少 4 年為正`
- `近 5 年 EPS 歷史完整度`

這樣前端 detail panel 雖然不用大改，也能清楚看出為什麼一家公司有過或沒過。

### Phase 4: 補目前幾乎失效的三年現金流檢查

目標：讓 `operating_cash_flow_3y_pass` 不是名義存在，而是真的能用。

#### 要改的檔案

- `backend/src/data_fetcher.py`
- `backend/src/valuation.py`
- `backend/src/screener.py`
- `backend/tests/test_data_fetcher.py`
- `backend/tests/test_screener.py`
- `docs/TAIWAN_DATA_SOURCE_NOTES.md`

#### 具體改法

因為 repo 內文件已經明確寫到「全市場穩定現金流 ETL 尚未建立」，所以這一段建議分開做，不要和 EPS 歷史混在同一波。

建議兩條路擇一：

1. 正式建立全市場現金流歷史 ETL

- 補出 `operating_cash_flow_year_1~3`
- 讓 `operating_cash_flow_3y_pass` 真正生效
- 進一步讓 `fcf` / `fcf_yield` 不再只在 pilot 或少數 fallback 股票上有值

2. 在 ETL 完成前，先把這個訊號降級成明確 optional

- 保留欄位
- 但文件和 health checks 要清楚標示「目前全市場 coverage 不完整」

我會比較建議先做第 1 條，但若想先快速提升選股品質，仍應優先做 `EPS 5 年歷史`。

## 建議優先順序

### 最小可交付版本

如果想先用最小風險改善結果，先做這三件事就很有感：

1. `data_fetcher` 補齊官方 `eps_year_1~5`
2. `valuation` 讓 `normalized_eps` 優先吃完整年度歷史
3. `screener` 新增 `earnings_quality_pass`

這一版就能顯著降低「只因某一年爆發/衰退就誤判公司品質」的問題。

### 第二波再做

4. 金融股改成多年度 EPS gate
5. 現金流 3 年歷史 ETL
6. 視需要再補 `revenue_year_*` / `operating_income_year_*`

## 測試補強清單

### `backend/tests/test_data_fetcher.py`

- 官方 raw 含多年度資料時，`eps_year_1~5` 能正確落槽
- 若最新年度只有 `Q2` / `Q3`，只能讓 `eps_year_1` 退化成年化值，不能污染 `eps_year_2~5`
- 官方與 FinMind fallback 混用時，不覆寫已有的完整年度官方資料

### `backend/tests/test_valuation.py`

- `normalized_eps` 在 5 年歷史存在時，不再等同 `eps_year_1`
- 歷史不足時，仍維持目前 fallback 行為

### `backend/tests/test_screener.py`

- 新增 `earnings_quality_pass` 測試
- 金融股改成多年度 EPS gating 後，要補對應測試

## 驗收標準

- 多數非金融股不再出現 `eps_year_2~5` 全空
- `normalized_eps` 不再只是最新一年 EPS 的鏡像
- `qualified` 名單不再被單一年份極端值主導
- 金融股不再只靠單一年份 EPS 做風控
- 若現金流 ETL 尚未完成，文件與輸出要明確標示 coverage 限制

## 這次設計的核心結論

這個問題的關鍵不是前端，也不是 `price_history`，而是目前全市場主流程把財報歷史過早壓扁成單期快照。

所以正確順序應該是：

1. 先在 `data_fetcher` 保留並整理多年度 EPS 歷史
2. 再讓 `valuation` 用這些歷史做常態化處理
3. 最後讓 `screener` 用多年度穩定度去判斷「好公司」

照這個順序改，會最符合目前專案架構，也最容易在不大改 frontend 的前提下，把選股品質拉上來。

# Taiwan Data Source Redesign — ValuSight V1

**日期：** 2026-03-31
**狀態：** 已核准，待實作

---

## 背景與目標

目前 backend 依賴 FinMind 抓台股基本面，但 FinMind 免費配額無法支撐全市場掃描（2,492 檔 × 3 張報表 = 7,476 次請求，實測回傳 402）。

目標：將 `fetch_stock_universe()` 與 `fetch_financials()` 切換為 TWSE/TPEX 官方免費 OpenAPI，同時新增 `fetch_valuation_metrics()`。`fetch_prices()`、`fetch_price_history()`、`fetch_market_indicators()` 繼續使用 yfinance，不動。

---

## 核心決策

| 決策 | 結論 |
|---|---|
| Normalized Earnings 模型 | 降級：只用最新年化 EPS（`eps_year_1`），`eps_year_2~5` 全部回傳 `None` |
| 歷史價格 / 52 週高低 | 保留 yfinance，只用於 `fetch_prices()` 與 `fetch_price_history()` |
| FinMind | 直接替換，不保留 adapter |
| 特殊產業（金融業、保險業） | 資產負債表欄位不同，`current_assets` / `current_liabilities` 回傳 `None`，不強行對應 |
| FCF Yield 模型 | V1 暫停：欄位缺失時回傳 `None`，不報錯 |
| `risk_control_pass` | 改成 `current_ratio_pass AND debt_to_equity_pass` |
| 遷移策略 | 逐函式替換（不 big bang），對外函式名稱不變 |

---

## 實作範圍

### 替換（FinMind → 官方 OpenAPI）
- `fetch_stock_universe()`
- `fetch_financials()`

### 新增
- `fetch_valuation_metrics()`

### 調整降級邏輯
- `valuation.py`
- `screener.py`

### 不動
- `fetch_prices()`
- `fetch_price_history()`
- `fetch_market_indicators()`

---

## API 驗證結果（2026-03-31 實測）

以下端點均已確認可正常存取、欄位正確、資料合理。

| 用途 | Base URL | 路徑 | 筆數 |
|---|---|---|---|
| TWSE 上市公司基本資料 | `https://openapi.twse.com.tw/v1` | `/opendata/t187ap03_L` | 1,080 |
| TPEX 上櫃公司基本資料 | `https://www.tpex.org.tw/openapi/v1` | `/mopsfin_t187ap03_O` | 881 |
| TWSE 資產負債表（一般業） | `https://openapi.twse.com.tw/v1` | `/opendata/t187ap07_L_ci` | 1,010 |
| TWSE 資產負債表（金融業） | `https://openapi.twse.com.tw/v1` | `/opendata/t187ap07_L_basi` | 10 |
| TWSE 資產負債表（保險業） | `https://openapi.twse.com.tw/v1` | `/opendata/t187ap07_L_ins` | 6 |
| TPEX 資產負債表（一般業） | `https://www.tpex.org.tw/openapi/v1` | `/mopsfin_t187ap07_O_ci` | 816 |
| TWSE 損益表（一般業） | `https://openapi.twse.com.tw/v1` | `/opendata/t187ap06_L_ci` | 1,010 |
| TWSE 損益表（金融業） | `https://openapi.twse.com.tw/v1` | `/opendata/t187ap06_L_basi` | 10 |
| TWSE 損益表（保險業） | `https://openapi.twse.com.tw/v1` | `/opendata/t187ap06_L_ins` | 6 |
| TPEX 損益表（一般業） | `https://www.tpex.org.tw/openapi/v1` | `/mopsfin_t187ap06_O_ci` | 816 |
| TWSE PE/PB/殖利率 | `https://openapi.twse.com.tw/v1` | `/exchangeReport/BWIBBU_ALL` | 1,070 |
| TPEX PE/PB/殖利率 | `https://www.tpex.org.tw/openapi/v1` | `/tpex_mainboard_peratio_analysis` | 881 |

> **重要：** 不要使用 `t187ap07_X_ci`（X 版本只有 58 筆，是近期零散申報，不是完整資料集）。一律使用 `L`（上市）和 `O`（上櫃）版本。

---

## 各函式設計

### 1. `fetch_stock_universe()`

**取代：** FinMind `TaiwanStockInfo`

**資料流：**
1. GET `t187ap03_L`（TWSE 上市）
2. GET `mopsfin_t187ap03_O`（TPEX 上櫃）
3. 合併、標準化欄位、過濾

**欄位映射：**

| 官方欄位（TWSE） | 官方欄位（TPEX） | 輸出欄位 | 備註 |
|---|---|---|---|
| `公司代號` | `SecuritiesCompanyCode` | `stock_id` | str，過濾只保留 `[1-9]\d{3}` |
| `公司名稱` | `CompanyName` | `stock_name` | |
| `產業別` | `SecuritiesIndustryCode` | `sector` | 缺值填 `"未知"` |
| 來源 | 來源 | `exchange` | `"TWSE"` 或 `"TPEX"` |
| 來源 | 來源 | `market_type` | `"twse"` 或 `"tpex"` |
| 來源 | 來源 | `ticker` | TWSE → `"{stock_id}.TW"`，TPEX → `"{stock_id}.TWO"` |
| `已發行普通股數或TDR原股發行股數` | `IssueShares` | `shares_issued` | 新增欄位，整數，供 `market_cap` 備援與 `shares_outstanding` 來源 |

**過濾規則（與現行相同）：**
- `stock_id` 只保留符合 `[1-9]\d{3}` 的 4 位數代碼
- 排除 `sector` 含 `"ETF"` 的（不分大小寫）

**注意：**
- 移除 `token` 參數（不再需要 FinMind token）
- `shares_issued` 為新增欄位，downstream 函式不需強制使用，但 `fetch_financials()` 會 join 它作為 `shares_outstanding`

---

### 2. `fetch_financials()`

**取代：** FinMind 逐檔請求（~7,476 次 → 改為 10 次 bulk GET）

**資料流：**
1. GET 10 個財報端點（5 TWSE + 5 TPEX，見下表）
2. 各自 normalize 欄位名稱到 canonical 名稱
3. 合併 TWSE + TPEX 成一個 DataFrame
4. 用 `fetch_stock_universe()` 的 `shares_issued` join `shares_outstanding`
5. 回傳與現行相同欄位結構（缺值欄位填 `None`）

**財報端點清單：**

| 端點路徑 | 交易所 | 產業 | 報表 |
|---|---|---|---|
| `/opendata/t187ap07_L_ci` | TWSE | 一般業 | 資產負債表 |
| `/opendata/t187ap07_L_basi` | TWSE | 金融業 | 資產負債表 |
| `/opendata/t187ap07_L_ins` | TWSE | 保險業 | 資產負債表 |
| `/mopsfin_t187ap07_O_ci` | TPEX | 一般業 | 資產負債表 |
| `/mopsfin_t187ap07_O_basi` | TPEX | 金融業 | 資產負債表 |
| `/opendata/t187ap06_L_ci` | TWSE | 一般業 | 損益表 |
| `/opendata/t187ap06_L_basi` | TWSE | 金融業 | 損益表 |
| `/opendata/t187ap06_L_ins` | TWSE | 保險業 | 損益表 |
| `/mopsfin_t187ap06_O_ci` | TPEX | 一般業 | 損益表 |
| `/mopsfin_t187ap06_O_basi` | TPEX | 金融業 | 損益表 |

**欄位映射（資產負債表，一般業）：**

| 官方欄位（TWSE） | 官方欄位（TPEX） | 輸出欄位 |
|---|---|---|
| `流動資產` | `流動資產` | `current_assets` |
| `流動負債` | `流動負債` | `current_liabilities` |
| `負債總額` | `負債總計` | `total_liabilities` |
| `歸屬於母公司業主之權益合計` | `歸屬於母公司業主之權益合計` | `shareholder_equity` |
| `出表日期` | `Date` | `report_date` |

> ⚠️ **注意：** TWSE 用 `負債總額`（額），TPEX 用 `負債總計`（計），兩者不同，normalize 時需分別處理。

**欄位映射（損益表，一般業）：**

| 官方欄位（TWSE） | 官方欄位（TPEX） | 輸出欄位 |
|---|---|---|
| `營業利益（損失）` | `營業利益（損失）` | `operating_income` |
| `基本每股盈餘（元）` | `基本每股盈餘（元）` | `eps_raw` |

**EPS 年化邏輯：**

官方 Q4 財報的 `基本每股盈餘（元）` 是**全年累計數**，Q1~Q3 是年初至今累計數：

```python
season = int(row["季別"])
eps_raw = float(row["基本每股盈餘（元）"])
if season == 4:
    eps_year_1 = eps_raw              # 全年，直接使用
else:
    eps_year_1 = eps_raw * (4 / season)  # 年化
```

**特殊產業（金融業 basi、保險業 ins）處理：**
- 資產負債表：無 `流動資產`、`流動負債`，這兩欄填 `None`
- `total_liabilities` 和 `shareholder_equity` 仍可對應（欄位名稱相同）
- 損益表：金融業（basi）無 `營業利益（損失）`，`operating_income` 填 `None`

**輸出欄位（完整，與現行相同）：**

```
stock_id, report_date,
current_assets, current_liabilities, total_liabilities, shareholder_equity,
shares_outstanding,
operating_income, finance_costs,
eps_year_1, eps_year_2, eps_year_3, eps_year_4, eps_year_5,
operating_cash_flow, capital_expenditure,
operating_cash_flow_year_1, operating_cash_flow_year_2, operating_cash_flow_year_3
```

永遠回傳 `None` 的欄位（官方資料無此項目）：
- `finance_costs`
- `operating_cash_flow`
- `capital_expenditure`
- `operating_cash_flow_year_1~3`
- `eps_year_2~5`

---

### 3. `fetch_valuation_metrics()`（新增）

**資料來源：**
- TWSE `BWIBBU_ALL`：今日收盤後快照
- TPEX `tpex_mainboard_peratio_analysis`：今日收盤後快照

**欄位映射：**

| TWSE 欄位 | TPEX 欄位 | 輸出欄位 | 備註 |
|---|---|---|---|
| `Code` | `SecuritiesCompanyCode` | `stock_id` | |
| `PEratio` | `PriceEarningRatio` | `pe_ratio` | 空字串（虧損）→ `None` |
| `PBratio` | `PriceBookRatio` | `pb_ratio` | |
| `DividendYield` | `YieldRatio` | `dividend_yield` | |

**輸出 DataFrame：**
```
stock_id, pe_ratio, pb_ratio, dividend_yield
```

---

## `valuation.py` 降級調整

| 函式 | 調整 |
|---|---|
| `calculate_normalized_earnings()` | `eps_year_2~5` 全為 `None` 時，直接以 `eps_year_1` 作為 normalized EPS，不報錯、不跳過 |
| `calculate_fcf_yield()` | `operating_cash_flow` 或 `capital_expenditure` 為 `None` → `fcf`、`fcf_yield`、`fcf_is_undervalued` 全回傳 `None` / `False`，不拋例外 |
| `calculate_ncav()` | `current_assets` 為 `None`（金融業）→ `ncav_per_share`、`ncav_is_undervalued` 全回傳 `None` / `False` |

---

## `screener.py` 降級調整

### `risk_control_pass` 改寫

**舊邏輯（依賴 OCF，V1 無此欄位）：**
```python
risk_control_pass = current_ratio_pass AND operating_cash_flow_3y_pass
```

**新邏輯：**
```python
current_ratio_pass  = (current_assets / current_liabilities) >= 1.5
                      # current_assets 或 current_liabilities 為 None → False
debt_to_equity_pass = (total_liabilities / shareholder_equity) <= 2.0
                      # 任一為 None → False
risk_control_pass   = current_ratio_pass AND debt_to_equity_pass
```

### 其他調整

| 欄位 | 調整 |
|---|---|
| `operating_cash_flow_3y_pass` | 保留為輸出欄位，但不加入 `risk_control_pass`；資料缺失時回傳 `None` |
| `interest_coverage_pass` | `finance_costs` 為 `None` 時，跳過此判斷，不視為不合格 |
| 金融業（current_assets = None） | `current_ratio_pass` = `None`，`risk_control_pass` 僅靠 `debt_to_equity_pass` |

---

## 測試要求

至少需要以下測試：

1. `fetch_stock_universe()` 合併後只保留 4 位數普通股代碼
2. `fetch_stock_universe()` 不含 ETF
3. `fetch_financials()` TWSE/TPEX 欄位名稱差異（`負債總額` vs `負債總計`）被正確 normalize
4. EPS 年化邏輯：Q4 直接使用、Q3 乘以 4/3、Q2 乘以 2
5. `calculate_fcf_yield()` 在 `operating_cash_flow=None` 時不拋例外
6. `calculate_ncav()` 在 `current_assets=None` 時不拋例外
7. `screener.py` 在所有 OCF 欄位缺失時，`risk_control_pass` 仍可依 current_ratio + D/E 正常輸出

---

## 已確認不在 V1 範圍的項目

- 現金流量表（官方 API 無此端點）
- 5 年 EPS 歷史（官方 API 只有最新季）
- FCF Yield 作為篩選條件（依賴現金流量）
- 特殊產業完整欄位對應（金融業、保險業 balance sheet 格式不同）
- 歷史財報查詢（官方 API 只回傳最新季）

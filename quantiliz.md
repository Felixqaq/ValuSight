# ValuSight 量化測量方法與系統算法對照

本文件的目的，是把你目前已整理出的量化估值方法，和 ValuSight 專案中已經實作的算法放在同一份方法論文件裡。重點不是只談理論，而是明確區分:

- 哪些方法屬於研究框架
- 哪些方法已經在目前系統落地
- 目前系統的公式、門檻、退化邏輯與資料限制是什麼

---

## 1. 方法論分層

目前可將量化測量方法分成三層:

1. 理論估值層  
   例如 DCF、DDM、RIM、SDF、Monte Carlo、隨機波動率模型。

2. 可大規模篩選的量化代理層  
   例如 NCAV、Normalized Earnings、FCF Yield、P/B、P/E、Altman Z-Score。

3. 實務篩選與風控層  
   例如安全邊際、負債結構、獲利穩定度、逆向訊號、金融股專屬規則。

ValuSight 目前主要落地的是第 2 層與第 3 層，也就是「可全市場執行的量化基本面篩選框架」，而不是完整的多階段 DCF 或隨機貼現因子模型。

---

## 2. 已研究方法與目前落地狀態

| 方法 | 核心用途 | 目前系統狀態 | 備註 |
| --- | --- | --- | --- |
| DCF | 以未來自由現金流折現估算內在價值 | 未直接實作 | 目前以 `FCF Yield` 與 `Normalized Earnings` 作為簡化代理 |
| DDM | 以股息折現評價成熟配息公司 | 未實作 | 可作為未來高股息股模組 |
| RIM | 以帳面價值與剩餘收益估值 | 未實作 | 對金融股與資產密集產業有潛力 |
| SDF / No-Arbitrage | 風險調整定價框架 | 未實作 | 偏研究層與高階資產定價 |
| Monte Carlo / Heston | 複雜資產與波動率模擬 | 未實作 | 目前不在台股基本面篩選主流程 |
| ML 現金流預測 | 提升未來盈餘/現金流預測 | 未實作 | 未來可用於 DCF 或 earnings forecast |
| NLP / 替代資料 | 補充無形資產與敘事訊號 | 未實作 | 目前無文本管線 |
| NCAV | Graham 式淨流動資產低估檢查 | 已實作 | `backend/src/valuation.py` |
| FCF Yield | 現金流估值代理 | 已實作 | 全市場 coverage 仍有限 |
| Normalized Earnings | 常態化盈餘估值 | 已實作 | 目前是核心估值代理之一 |
| Altman Z-Score | 財務風險/違約風險過濾 | 已實作 | 僅適用非金融股 |
| 金融股 P/B + P/E 規則 | 金融股相對估值與風控 | 已實作 | sector `17` 專屬 |

---

## 3. 目前系統的量化測量框架

目前主流程可以概括為:

```text
資料抓取 -> 欄位整理 -> 估值計算 -> 風險控制 -> 品質檢查 -> qualified 輸出
```

核心程式位置:

- `backend/src/data_fetcher.py`
- `backend/src/valuation.py`
- `backend/src/screener.py`
- `backend/src/exporter.py`

### 3.1 資料來源

- 股票 universe: TWSE + TPEX 四位數普通股
- 財務基本欄位: 官方 bulk 財報資料為主
- 價格與市值: `yfinance`
- 金融股缺值補洞與 featured stock 細節: `FinMind`
- 估值快照: `P/E`、`P/B`、`Dividend Yield`

### 3.2 歷史資料的關鍵前提

目前系統的 `EPS` 歷史槽位邏輯如下:

- `eps_year_1`: 最新年度可用 EPS
  - 若最新資料只有 Q1/Q2/Q3，會做年化處理
- `eps_year_2 ~ eps_year_5`: 優先只保留完整年度資料
  - 若舊年度只有部分季度資料，會保留為空值，不混入平均

年化規則:

```python
if season in {1, 2, 3}:
    annualized_eps = eps_raw * (4 / season)
else:
    annualized_eps = eps_raw
```

這代表目前系統雖然有「近 5 年 EPS」欄位設計，但實際品質仍取決於上游資料完整度。

---

## 4. 已落地估值算法

### 4.1 NCAV

NCAV 是葛拉漢淨流動資產價值法的系統化版本，公式為:

```python
ncav_per_share = (current_assets - total_liabilities) / shares_outstanding
```

衍生欄位:

```python
ncav_is_undervalued = close_price < ncav_per_share
ncav_discount = (ncav_per_share - close_price) / ncav_per_share * 100
```

用途:

- 作為深度價值型低估檢查
- 在目前系統中，是一般產業安全邊際判定的其中一條主線

限制:

- 對輕資產、高研發、品牌導向企業容易偏保守
- 高負債但現金流穩定的企業可能被低估

### 4.2 FCF Yield

自由現金流殖利率作為簡化的現金流估值代理:

```python
fcf = operating_cash_flow - capital_expenditure
fcf_yield = fcf / market_cap * 100
fcf_is_undervalued = fcf_yield > 8
```

用途:

- 補充「企業是否有真實現金回收能力」
- 在 UI 與 `risk_tags` 中可作為正向訊號

限制:

- 全市場 bulk 路徑常缺 `operating_cash_flow` 與 `capital_expenditure`
- 因此目前很多標的 `fcf_yield` 仍是空值
- 這個指標目前較像加分訊號，不是最終 `qualified` 的 gating 主因

### 4.3 Normalized Earnings

這是目前系統最接近「簡化內在價值模型」的核心算法。

公式:

```python
normalized_eps = mean(eps_year_*)
normalized_value = normalized_eps * 10
normalized_is_undervalued = close_price < normalized_value
normalized_discount = (normalized_value - close_price) / normalized_value * 100
```

目前採用的防禦性 PE 係數:

- `defensive_pe_ratio = 10`

退化邏輯:

- 若只有 `eps_year_1` 有值，則 `normalized_eps = eps_year_1`
- 若 `eps_year_2~5` 皆缺失，常態化盈餘實務上會退化成最新年度 EPS 的代理

方法意義:

- 可視為 Graham 防禦型估值法與 Earnings Power 概念的簡化版本
- 比單純看 `P/E` 更接近「先估合理價值，再看折價幅度」

限制:

- 仍不是完整 DCF
- 若歷史 EPS 不夠長，容易被最新年度景氣高低點影響

### 4.4 Altman Z-Score

目前系統對非金融股採用 Altman Z-Score 作為財務風險過濾:

```python
z = 1.2 * (working_capital / total_assets) \
  + 1.4 * (retained_earnings / total_assets) \
  + 3.3 * (ebit / total_assets) \
  + 0.6 * (market_cap / total_liabilities) \
  + 1.0 * (revenue / total_assets)
```

區間判定:

- `z > 2.99`: 安全區
- `1.81 <= z <= 2.99`: 灰色區
- `z < 1.81`: 危險區

規則:

- 僅對非 sector `17` 的一般產業計算
- 金融股直接回傳 `null`

原因:

- 金融股資產負債表結構與製造業、一般產業差異太大
- 直接套 Altman Z 會產生誤導

### 4.5 綜合安全邊際

目前系統的 `margin_of_safety` 不是獨立新模型，而是取兩種折價幅度的較大值:

```python
margin_of_safety = max(ncav_discount, normalized_discount)
```

用途:

- 作為一般產業的綜合估值餘裕摘要
- 供 `market_confidence`、排序與前端摘要使用

---

## 5. 已落地篩選算法

### 5.1 一般產業的安全邊際規則

目前一般產業只要符合以下任一條件，即視為 `safety_margin_pass`:

```python
close_price < ncav_per_share * 0.7
or
close_price < normalized_value * 0.7
```

也就是說，目前實際使用的是「至少 30% 折價」原則。

### 5.2 一般產業的風險控制規則

主要條件:

```python
current_ratio >= 150
debt_to_equity_ratio <= 200
```

補充邏輯:

- `current_ratio = current_assets / current_liabilities * 100`
- `debt_to_equity_ratio = total_liabilities / shareholder_equity * 100`
- 若 `current_ratio` 缺失，則 `risk_control_pass` 退化成只看 `debt_to_equity_pass`

這代表目前系統的風控核心偏向:

- 流動性
- 槓桿控制

而不是完整資本成本模型。

### 5.3 盈餘品質檢查

目前已加入多年度獲利穩定度檢查:

```python
eps_history_count = number of non-null eps_year_*
eps_positive_years_5y = count(eps > 0)
eps_negative_years_5y = count(eps <= 0)
```

穩定度規則:

- 至少有 4 年 EPS 歷史才評估
- 若近 5 年至少 4 年 EPS 為正，則 `eps_stability_pass = True`

換成條件表示:

```python
if eps_history_count >= 4:
    eps_stability_pass = eps_positive_years_5y >= 4
else:
    eps_stability_pass = None
```

最終對應:

```python
earnings_quality_pass = eps_stability_pass
```

特別注意:

- `None` 代表歷史資料不足
- 目前系統對 `None` 採 pass-through，不會直接淘汰

### 5.4 一般產業最終合格條件

```python
qualified = safety_margin_pass and risk_control_pass and earnings_quality_ok
```

其中:

```python
earnings_quality_ok = earnings_quality_pass is None or earnings_quality_pass is True
```

也就是說:

- 有足夠歷史且穩定度不佳，會被擋下
- 歷史不足時，暫時不因資料缺口直接剔除

### 5.5 輔助檢查但非 gating 的指標

#### 利息保障倍數

```python
interest_coverage = operating_income / abs(finance_costs)
interest_coverage_pass = interest_coverage > 5
```

目前用途:

- 輸出到 `health_checks`
- 不直接進入最終 `qualified` 條件

#### 近三年營運現金流檢查

若存在 `operating_cash_flow_year_1~3`，則:

```python
operating_cash_flow_3y_pass = all(operating_cash_flow_year_* > 0)
```

目前用途:

- 作為健康檢查顯示
- 因全市場歷史 OCF coverage 不完整，尚未作為硬性 gating

#### 逆向訊號

```python
contrarian_drop_pct = (close_price - week52_high) / week52_high * 100
is_contrarian = contrarian_drop_pct <= -30
```

用途:

- 標記相對 52 週高點已回落超過 30% 的標的
- 目前作為 `risk_tags` 補充訊號

---

## 6. 金融股專屬算法

sector `17` 金融股不沿用一般產業的 `NCAV + current_ratio + debt_to_equity + Altman Z` 架構，而是採用較符合金融業報表特性的專屬規則。

### 6.1 金融股安全邊際

```python
financial_pb_pass = pb_ratio <= 1.5
financial_pe_pass = pe_ratio <= 15
safety_margin_pass = financial_pb_pass and financial_pe_pass
```

意義:

- 用相對估值門檻取代一般產業的內在價值折價法
- 避免對金融股硬套 `NCAV` 與 `Altman Z`

### 6.2 金融股風險控制

```python
equity_to_assets_ratio = shareholder_equity / total_assets * 100
financial_equity_to_assets_pass = equity_to_assets_ratio >= 5
financial_eps_positive_pass = eps_year_1 > 0
risk_control_pass = financial_equity_to_assets_pass and financial_eps_positive_pass
```

意義:

- 以資本適足的簡化代理和獲利為正作為基本風控

### 6.3 金融股目前不使用的規則

以下規則目前不作為金融股 gating:

- `current_ratio`
- `debt_to_equity_ratio`
- `interest_coverage`
- `Altman Z-Score`

原因:

- 金融機構的負債本質、資本結構與一般產業差異很大
- 若沿用製造業/非金融股公式，容易產生假風險或假安全

---

## 7. 輸出層的量化摘要算法

### 7.1 Market Confidence

系統會對通過篩選的標的計算市場摘要:

```python
avg_margin_of_safety = mean(value_buffer of qualified stocks)
deep_value_signal_count = len(qualified stocks)
avg_fcf_yield = mean(fcf_yield of qualified stocks)
```

其中 `value buffer` 的定義:

- 一般產業: 使用 `margin_of_safety`
- 金融股: 使用 `P/B` 與 `P/E` 相對門檻推算的估值餘裕

### 7.2 Alpha Insight

系統會按 `sector` 彙總:

- 通過家數
- 平均估值餘裕

再挑出目前最強的一個板塊輸出摘要文案。這不是預測模型，而是基於當前篩選結果的敘述型量化摘要。

---

## 8. 研究方法與目前系統的對應關係

可以把目前系統理解成以下映射:

- `NCAV`
  - 對應 Graham 式深度價值投資
- `Normalized Earnings`
  - 對應簡化版 Earnings Power / Defensive Valuation
- `FCF Yield`
  - 對應 DCF 的現金流觀點之簡化代理
- `Altman Z-Score`
  - 對應風險過濾而非估值本身
- `P/B + P/E + equity/assets`
  - 對應金融股專屬相對估值與風控框架
- `earnings_quality_pass`
  - 對應量化基本面中的「便宜之外，還要避免劣質獲利」

因此，ValuSight 目前更接近:

> 量化基本面（Quantamental）篩選系統  
> 而不是完整的學術型資產定價引擎

---

## 9. 目前限制

- 尚未實作完整 DCF / DDM / RIM
- 尚未導入 Monte Carlo、SDF、隨機波動率模型
- `FCF Yield` 在全市場 coverage 仍不足
- `Normalized Earnings` 仍可能因歷史不足而退化為單一年 EPS
- 金融股目前採簡化相對估值法，尚非完整金融業專屬估值模型
- `price_history` 目前只用於前端展示，不是估值模型核心輸入

---

## 10. 根據研究報告可新增的量化方式

根據你整理的研究報告，若要在 ValuSight 之上進一步新增量化方式，最適合的做法不是一次把所有學術模型都塞進主流程，而是分成三層:

- A 級: 可立即落地  
  大多能用現有欄位或少量衍生欄位完成。
- B 級: 需補資料後落地  
  方法本身合理，但需要更多財報、總體或文本資料。
- C 級: 研究型高階模型  
  更適合獨立模組、情境分析或機構級資產定價，不建議直接塞進第一版全市場 screener。

### 10.1 A 級: 可立即新增的量化方式

#### A1. 簡化剩餘收益估值法 RIM Proxy

這是最適合從目前系統延伸出的新增方法之一，因為它和 `Normalized Earnings` 相比更接近正式估值模型，且對金融股也有理論基礎。

可用現有欄位先做簡化版:

```python
book_value_per_share = shareholder_equity / shares_outstanding
residual_income_per_share = eps_year_1 - (cost_of_equity * book_value_per_share)
rim_value = book_value_per_share + residual_income_per_share * persistence_factor
```

建議參數:

- `cost_of_equity`: 8% 到 12%
- `persistence_factor`: 3 到 6 年的折現乘數，或均值回歸衰減函數

適用情境:

- 資產密集型產業
- 金融股
- 帳面價值仍具解釋力的企業

新增價值:

- 可以補足目前金融股只靠 `P/B + P/E` 門檻判斷的不足
- 也能讓非金融股多一條不依賴 `NCAV` 的價值估計路徑

#### A2. 股息折現代理模型 DDM Proxy

對穩定配息股，可先建立簡化版 DDM，而不必一開始就做完整多階段股息預測。

```python
dividend_per_share = close_price * dividend_yield / 100
ddm_value = dividend_per_share * (1 + g) / (r - g)
```

建議參數:

- `g`: 1% 到 3% 的保守長期配息成長率
- `r`: 8% 到 12% 的股權成本

適用情境:

- 金融股
- 公用事業
- 高殖利率成熟公司

新增價值:

- 可把現在的 `dividend_yield` 從展示欄位升級成正式估值輸入
- 能補上你研究報告裡 DDM 方法的落地版本

#### A3. 量化基本面綜合分數 Quantamental Composite Score

目前系統的 `qualified` 屬於硬門檻判斷，但還缺一個更細緻的排序分數。可新增一個總分模型，把估值、品質、風險、逆向訊號整合成 ranking score。

```python
composite_score = (
    0.30 * valuation_score
    + 0.25 * quality_score
    + 0.20 * risk_score
    + 0.15 * cashflow_score
    + 0.10 * contrarian_score
)
```

可用目前欄位拆解:

- `valuation_score`: `margin_of_safety`、`normalized_discount`、金融股 `value_buffer`
- `quality_score`: `eps_positive_years_5y`、`earnings_quality_pass`
- `risk_score`: `current_ratio_pass`、`debt_to_equity_pass`、`altman_z_score`
- `cashflow_score`: `fcf_yield`、`operating_cash_flow_3y_pass`
- `contrarian_score`: `contrarian_drop_pct`

新增價值:

- 讓通過篩選的股票不只是二元通過/失敗，而是能做優先級排序
- 非常適合作為前端榜單與 watchlist 排序依據

#### A4. 金融股殘餘價值分數 Financial Residual Score

金融股目前只用門檻法，建議新增一個更連續型的分數，避免僅靠 `pass/fail` 丟失細節。

```python
financial_residual_score = (
    w1 * pb_gap_score
    + w2 * pe_gap_score
    + w3 * equity_to_assets_score
    + w4 * eps_stability_score
)
```

其中:

- `pb_gap_score`: `1 - pb_ratio / 1.5`
- `pe_gap_score`: `1 - pe_ratio / 15`
- `equity_to_assets_score`: `equity_to_assets_ratio / 5`
- `eps_stability_score`: 近 5 年正 EPS 年數比例

新增價值:

- 讓金融股也能像一般產業一樣有連續型的估值/品質排序
- 可作為後續金融股專屬模型的過渡版本

#### A5. 市場風險情境調整係數 Regime Adjustment

研究報告提到 ERP 與風險偏好是動態的。ValuSight 目前已有 `vix`，可以先做簡化版市場 regime 調整。

示意做法:

```python
if vix >= 25:
    required_discount_ratio = 0.60
elif vix >= 18:
    required_discount_ratio = 0.65
else:
    required_discount_ratio = 0.70
```

應用方式:

- 用來動態調整 `safety_margin_pass`
- 或用來調整 `composite_score`

新增價值:

- 讓模型從固定門檻進化為市場情境感知型框架
- 是最簡單能反映 ERP / 風險厭惡變化的方法

### 10.2 B 級: 補資料後可新增的量化方式

#### B1. 多階段 DCF 模型

若後續能補齊較完整的現金流歷史與成長率資料，可導入簡化多階段 DCF:

```python
intrinsic_value = sum(FCF_t / (1 + WACC) ** t) + terminal_value / (1 + WACC) ** n
terminal_value = FCF_n * (1 + g_terminal) / (WACC - g_terminal)
```

建議資料需求:

- 至少 3 到 5 年 FCF 歷史
- 成長率假設
- 無風險利率與 ERP
- WACC 或股權成本

適合定位:

- 作為 detail panel 的進階估值卡
- 不一定要直接成為全市場第一層硬性篩選

#### B2. 動態 ERP / WACC 校準

研究報告強調折現率不應固定。若後續補上總體資料，可加入:

```python
cost_of_equity = risk_free_rate + beta * equity_risk_premium
```

可再衍生:

- 高風險市場時提高折現率
- 不同產業使用不同長期成長率
- 終值成長率加入均值回歸與上限控制

新增價值:

- 可讓 DCF、RIM、DDM 都不再依賴固定常數
- 使估值更接近研究報告中的「動態校準」精神

#### B3. 無形資產密集度分數 Intangible Intensity Score

研究報告提到傳統財報會低估 AI、研發、品牌與資料資產。若能補抓研發費用、行銷費用、資本化政策或文字揭露，可建立:

```python
intangible_score = (
    a1 * r_and_d_ratio
    + a2 * sg_and_a_ratio
    + a3 * patent_or_ip_signal
    + a4 * narrative_ai_signal
)
```

適用情境:

- 科技股
- 平台型公司
- 品牌與資料驅動企業

新增價值:

- 補正傳統 `P/B`、`NCAV` 對輕資產公司的系統性低估

#### B4. NLP 情緒與敘事訊號

若未來加入新聞、法說會逐字稿或公告文本，可新增:

```python
sentiment_score = positive_tone - negative_tone
narrative_quality_score = strategy_clarity + capital_discipline + risk_disclosure
```

可應用於:

- 管理層語氣變化監控
- 財報電話會議情緒偏移
- 市場敘事與基本面偏離偵測

#### B5. 機器學習錯估定價分數 ML Mispricing Signal

研究報告提到 ML 可直接估公平價值或錯估程度。若後續累積夠多歷史特徵，可做:

```python
fair_value_ml = model(features)
mispricing_score = (fair_value_ml - close_price) / fair_value_ml
```

候選模型:

- XGBoost
- Random Forest
- LSTM
- 混合型 DCF + ML growth forecast

新增價值:

- 可作為傳統估值模型的第二意見
- 對高波動與非線性產業特別有用

### 10.3 C 級: 研究型高階量化方式

#### C1. VAR / SDF 總體資產定價框架

這類模型理論強，但更適合:

- 資產配置
- 機構 ALM
- 利率或多資產定價

不建議直接放進現階段台股個股篩選主流程。

#### C2. Monte Carlo 內在價值區間

若未來做 detail page 的進階分析，可把估值從單點改成區間:

```python
intrinsic_value_band = percentile(simulated_values, [10, 50, 90])
```

用途:

- 顯示悲觀 / 基準 / 樂觀情境
- 量化終值成長率與折現率敏感度

#### C3. Heston / SLV / 衍生商品定價模組

這類方法比較適合:

- 選擇權
- 可轉債
- 結構型商品
- 路徑相依資產

目前不屬於 ValuSight 第一階段主軸，但可作為未來研究延伸。

### 10.4 最值得優先新增的 5 種方式

若以「資料成本低、和現有系統相容、能立即提升篩選品質」來排序，建議優先順序如下:

1. `Quantamental Composite Score`
2. `Financial Residual Score`
3. `RIM Proxy`
4. `DDM Proxy`
5. `Regime Adjustment`

原因:

- 都能和現有欄位高度相容
- 不必等完整新資料倉儲建好
- 可先做 ranking / explainability，再決定是否升級成 gating 條件

---

## 11. 建議下一步擴充方向

若要讓本文件對應到未來系統演進，建議按以下順序擴充:

1. 補強 `eps_year_1~5` 全市場完整度  
   先讓常態化盈餘估值真正吃到完整歷史。

2. 補強 `operating_cash_flow_year_1~3`  
   讓現金流品質檢查能變成硬性 gating。

3. 導入 RIM 或多階段 DCF  
   作為比 `normalized_value` 更完整的內在價值模型。

4. 金融股另建專屬估值模組  
   例如 `P/B + ROE + dividend` 或剩餘收益框架。

5. 導入 ML 預測層  
   讓未來盈餘與現金流不只靠歷史平均，而能做動態估計。

---

## 12. 結論

你目前查到的方法可以分成「研究上完整的估值理論」與「系統上可穩定批次執行的量化代理算法」兩大類。ValuSight 現階段已經落地的是後者，也就是:

- NCAV
- FCF Yield
- Normalized Earnings
- Altman Z-Score
- 安全邊際篩選
- 盈餘品質檢查
- 金融股專屬 `P/B + P/E + equity/assets + EPS` 規則

所以這份文件的核心定位，不應再只是「金融量化研究報告」，而應該是:

> 研究方法總覽 + ValuSight 目前已實作量化測量框架

這樣未來你在擴充 DCF、RIM、金融股估值或 ML 模型時，就可以很清楚知道哪些是已上線算法，哪些仍屬下一階段研究方向。

# 社群熱度追蹤（Social Product Radar）

> 目標：找出社群現在在討論／使用什麼產品、什麼正在爆紅，回推產品背後的公司，並判斷該公司目前值不值得買進。

## 設計原則

1. **只看社群，不看新聞。** 資料只來自討論型平台（Hacker News、Reddit、PTT）。
   連到新聞網域的貼文，以及標題長得像媒體報導 / 財經新聞的貼文，都會在計分前被剔除，
   並在 `meta.news_posts_excluded` 中回報被排除的數量。
2. **產品 → 公司 → 股票，三段式對應。** 社群講的是產品名稱，投資標的是公司股票，
   中間靠 `backend/data/product_catalog.json` 這份人工維護的對照表串起來。
3. **結論可解釋。** 買進與否是規則化評分，每一分都會附上中文理由，不用黑箱模型。
4. **失敗降級不中斷。** 任何一個社群來源掛掉，只會少一部分貼文，不會讓整條 pipeline 失敗。

## 資料流

```
Hacker News ─┐
Reddit ──────┤─▶ 社群貼文 ─(排除新聞)─▶ 產品比對 ─▶ 熱度／爆紅分數 ─┐
PTT ─────────┘                            (product_catalog.json)    │
                                                                    ▼
                              yfinance 基本面 ─────▶ 公司買進評分 ─▶ social.json ─▶ /social 頁面
                                                          ▲
                                    data.json（價值篩選結果）┘  ← 標記台股受惠鏈是否已通過篩選
```

## 模組

| 檔案 | 職責 |
| --- | --- |
| `backend/src/social_sources.py` | 抓取 Hacker News / Reddit / PTT 貼文、排除新聞、去重 |
| `backend/data/product_catalog.json` | 產品關鍵字 → 公司 → 股票代號 → 台股受惠鏈的對照表 |
| `backend/src/product_catalog.py` | 載入與驗證對照表、關鍵字比對 |
| `backend/src/social_trends.py` | 聚合討論量／互動量／加速度，算出 0–100 熱度分數與爆紅判定 |
| `backend/src/social_valuation.py` | 抓取公司基本面並給出「值不值得買進」的評分與理由 |
| `backend/src/social_exporter.py` | 產生 `social.json`，並標記台股受惠鏈是否通過價值篩選 |
| `backend/src/social_main.py` | CLI 進入點 |
| `frontend/app/social/page.tsx` | `/social` 頁面（社群熱度與公司評價） |

## 熱度分數怎麼算

以 `now` 為基準切成兩段視窗：

- **爆紅視窗（預設 2 天）**：代表「當下」的討論量。
- **基準視窗（預設 3–7 天）**：代表平常的討論水位。

> 視窗長度刻意壓在 7 天內：Reddit 的 `top?t=week` 與 PTT 的前幾頁索引大約就是一週的覆蓋範圍，
> 若把基準視窗拉到來源根本抓不到的天數，基準會被低估，導致每個產品看起來都在爆紅。
> Reddit 同時抓 `top` 與 `new` 兩種列表，避免最近幾天的貼文因為還沒累積票數而被低估。

分數組成（先算各產品的原始值，再對全體做正規化，最高者為 100）：

| 權重 | 成分 | 說明 |
| --- | --- | --- |
| 0.35 | 近期討論則數 | 現在有多少人在談 |
| 0.30 | 近期互動量 | 分數 + 2×留言數，取 log 避免單篇灌爆 |
| 0.25 | 加速度 momentum | 近期每日討論率 ÷ 基準每日討論率 |
| 0.10 | 社群分散度 | 出現在幾個不同板／社群 |

**爆紅（breakout）** 的定義：`momentum >= 2` 且近期討論則數 `>= 3`——
也就是討論速度至少翻倍，而且不是只有一兩篇在灌。

## 買進評分怎麼算

基本面取自 `yfinance`，逐項加減分（分數與理由一起輸出）：

| 面向 | 加分 | 減分 |
| --- | --- | --- |
| 估值 | 本益比 ≤ 15 倍 +2；≤ 25 倍 +1 | ≥ 40 倍 −2；≥ 60 倍 −3 |
| 現金流 | FCF 收益率 ≥ 5% +2；≥ 3% +1 | < 1% −1 |
| 成長 | 營收年增 ≥ 20% +2；≥ 10% +1 | 負成長 −1 |
| 品質 | 淨利率 ≥ 20% +1；ROE ≥ 15% +1 | 負債權益比 > 200% −1 |
| 位階 | 距 52 週高點回落 ≥ 30% +1 | 距高點 ≤ 5% −1（若同時爆紅，另附追高警告） |

| 總分 | 結論 |
| --- | --- |
| ≥ 4 | 值得買進 |
| 1 ~ 3 | 可分批布局 |
| −1 ~ 0 | 中性觀望 |
| ≤ −2 | 偏貴，不建議追高 |

另外兩種特殊狀態：

- **未上市**（OpenAI、Anthropic、Valve…）→「未上市，無法直接買進」，改看台股受惠鏈。
- **可用指標少於 3 項** →「資料不足，暫不評價」，不硬給結論。

## 執行方式

```bash
cd backend
uv run python -m src.social_main                  # 產生 output/social.json
uv run python -m src.social_main --skip-valuation # 只收集社群熱度，不打基本面 API
uv run python -m src.social_main --hot-window-days 3 --lookback-days 7

cp output/social.json ../frontend/public/social.json
```

`social.json` 是選用檔案：沒有它時 `/social` 頁面會顯示空狀態，前端仍可正常 build。

## 維護對照表

新增一個要追蹤的產品，只要在 `backend/data/product_catalog.json` 加一筆：

```json
{
  "id": "unique-id",
  "product": "產品顯示名稱",
  "category": "分類",
  "company": "公司全名",
  "ticker": "NVDA",
  "exchange": "NASDAQ",
  "keywords": ["distinctive keyword", "另一個關鍵字"],
  "tw_supply_chain": [{ "stock_id": "2330", "name": "台積電", "role": "先進製程代工" }]
}
```

關鍵字比對規則：

- 純 ASCII 關鍵字需要前後有分隔（`arm cortex` 不會誤中 `warm cortex`）。
- 含中日文的關鍵字採子字串比對。
- 關鍵字要挑「夠獨特」的詞：用 `iphone` 而不是 `apple`，避免誤判。
- `ticker` 留 `null` 代表未上市。

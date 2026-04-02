# ValuSight - 台股價值投資自動化分析儀表板 完整規格書

## 1. 專案總覽

### 1.1 產品定位
ValuSight 是一個全自動化台股量化掃描系統，每日自動抓取台股收盤價與財報數據，基於三種價值投資估值模型計算內在價值，篩選出被市場低估的股票，透過現代化儀表板呈現。

### 1.2 技術棧
| 層級 | 技術 | 用途 |
|------|------|------|
| 前端框架 | Next.js 14+ (App Router, SSG) | 靜態生成、極速載入 |
| UI 樣式 | Tailwind CSS 4 | 樣式系統 |
| UI 元件 | shadcn/ui | 表格、按鈕、滑桿等基礎元件 |
| 圖表 | Recharts | 股價走勢對比圖 |
| 後端語言 | Python 3.10+ | 資料管道與估值運算 |
| 套件管理 | uv | Python 環境管理 |
| 資料處理 | Pandas, NumPy | 向量化運算 |
| 資料源 | FinMind API, yfinance | 財報 + 收盤價 |
| 自動化 | GitHub Actions | 每日 18:00 定時執行 |
| 部署 | Vercel | 前端靜態託管 |
| 資料交換 | `data.json` (Git commit) | 前後端解耦資料拋接 |

### 1.3 專案目錄結構
```
ValuSight/
├── frontend/                    # Next.js 前端
│   ├── app/
│   │   ├── layout.tsx           # 根 Layout（Sidebar + TopBar）
│   │   ├── page.tsx             # 篩選器頁（預設首頁）
│   │   ├── overview/
│   │   │   └── page.tsx         # 總覽頁
│   │   └── globals.css
│   ├── components/
│   │   ├── layout/
│   │   │   ├── sidebar.tsx      # 左側導覽列
│   │   │   └── top-bar.tsx      # 頂部狀態列
│   │   ├── screener/
│   │   │   ├── filter-bar.tsx   # 篩選條件列
│   │   │   ├── results-table.tsx # 結果資料表
│   │   │   ├── pagination.tsx   # 分頁元件
│   │   │   ├── market-confidence.tsx # 市場信心指標卡片
│   │   │   └── alpha-insight.tsx # Alpha 洞見卡片
│   │   ├── detail/
│   │   │   ├── slide-over-panel.tsx  # 右側滑出面板
│   │   │   ├── valuation-summary.tsx # 估值摘要卡片群
│   │   │   ├── price-chart.tsx       # 股價 vs 內在價值圖表
│   │   │   ├── health-checklist.tsx   # 機構健康檢查清單
│   │   │   └── detail-footer.tsx     # 底部操作按鈕
│   │   └── ui/                  # shadcn/ui 元件
│   ├── lib/
│   │   ├── types.ts             # TypeScript 型別定義
│   │   ├── utils.ts             # 工具函數
│   │   └── data.ts              # data.json 載入邏輯
│   ├── public/
│   │   └── data.json            # 後端產出的資料檔
│   ├── tailwind.config.ts
│   ├── next.config.ts
│   ├── package.json
│   └── tsconfig.json
├── backend/
│   ├── src/
│   │   ├── __init__.py
│   │   ├── main.py              # 主執行入口
│   │   ├── data_fetcher.py      # API 資料抓取
│   │   ├── valuation.py         # 三種估值模型計算
│   │   ├── screener.py          # 篩選引擎
│   │   └── exporter.py          # JSON 匯出
│   ├── tests/
│   │   ├── test_valuation.py
│   │   └── test_screener.py
│   └── pyproject.toml           # uv 專案設定
├── .github/
│   └── workflows/
│       └── daily-scan.yml       # GitHub Actions 排程
├── SPEC.md
├── TODO.md
└── README.md
```

---

## 2. 後端資料管道規格

### 2.1 資料抓取 (`data_fetcher.py`)

#### 2.1.1 收盤價資料
- **來源**：yfinance
- **頻率**：每日 18:00 (UTC+8)
- **欄位**：股票代碼、最新收盤價、52 週最高價、52 週最低價、總市值、成交量
- **範圍**：台股全上市櫃公司（約 1700 檔）

#### 2.1.2 財務報表資料
- **來源**：FinMind API
- **頻率**：季報更新時抓取（可快取）
- **需要的報表**：
  - 資產負債表：流動資產總額、總負債、流動負債、股東權益、總發行股數
  - 損益表：每股盈餘 (EPS)、營業利益
  - 現金流量表：營業活動現金流量、資本支出
- **歷史範圍**：最近 5 年（供常態化收益計算）

#### 2.1.3 容錯機制
- API 請求失敗時：最多重試 3 次，間隔指數退避 (1s, 2s, 4s)
- 單一股票抓取失敗不影響其他股票
- 失敗時保留前一天的 `data.json`，前端顯示上次更新時間

### 2.2 估值模型運算 (`valuation.py`)

#### 模型 A：Net-Net 清算價值法 (NCAV)
```python
ncav_per_share = (current_assets - total_liabilities) / shares_outstanding
is_undervalued = close_price < ncav_per_share
ncav_discount = (ncav_per_share - close_price) / ncav_per_share * 100  # 安全邊際 %
```

#### 模型 B：自由現金流殖利率法 (FCF Yield)
```python
fcf = operating_cash_flow - capital_expenditure
fcf_yield = fcf / market_cap * 100
is_undervalued = fcf_yield > 8.0  # 可調參數
```

#### 模型 C：常態化收益法 (Normalized Earnings)
```python
normalized_eps = mean(eps_last_5_years)
intrinsic_value = normalized_eps * defensive_pe_ratio  # 預設 PE=10
is_undervalued = close_price < intrinsic_value
```

### 2.3 篩選引擎 (`screener.py`)

三道篩選關卡（同時通過才列入潛力名單）：

| 關卡 | 條件 | 備註 |
|------|------|------|
| **安全邊際** | `收盤價 < 任一估值 × 0.7` | 至少 30% 安全邊際 |
| **風險控制** | `流動比率 > 120%` 且 `近 3 年營業現金流 > 0` | 財務穩健 |
| **逆向指標** | `(收盤價 - 52週高) / 52週高 × 100%` | >30% 標記「絕佳逆向機會」 |

### 2.4 資料匯出格式 (`data.json`)

```jsonc
{
  "meta": {
    "updated_at": "2026-03-30T18:00:00+08:00",
    "total_stocks_scanned": 1700,
    "total_qualified": 1248,
    "taiex_index": 17234.5,
    "vix": 14.2
  },
  "market_confidence": {
    "avg_margin_of_safety": 14.2,
    "deep_value_signal_count": 42,
    "avg_fcf_yield": 5.1
  },
  "alpha_insight": {
    "title": "Alpha 機構洞察",
    "summary": "半導體板塊正顯示出股價與內在現金流價值的顯著背離...",
    "cta_label": "下載完整分析報告",
    "cta_url": "/reports/latest.pdf"
  },
  "stocks": [
    {
      "ticker": "2317.TW",
      "name": "鴻海精密",
      "sector": "電子",
      "exchange": "TWSE",
      "close_price": 104.50,
      "currency": "TWD",
      "market_cap": 1440000000000,
      "market_cap_display": "$46.2B",
      "week52_high": 155.00,
      "week52_low": 88.50,

      "ncav_per_share": 82.10,
      "fcf_yield": 8.4,
      "normalized_value": 165.20,

      "margin_of_safety": 36.7,
      "margin_of_safety_label": "+36.7% 安全邊際",

      "is_contrarian": true,
      "contrarian_drop_pct": -32.6,

      "risk_tags": ["穩定自由現金流", "高流動性"],

      "health_checks": [
        {
          "label": "流動比率 > 120%",
          "passed": true,
          "value": "142.4%"
        },
        {
          "label": "營運現金流連 3 年正值",
          "passed": true,
          "value": "NT$ 1.2T"
        },
        {
          "label": "負債權益比 < 40%",
          "passed": false,
          "value": "42.1%"
        },
        {
          "label": "利息保障倍數 > 5x",
          "passed": true,
          "value": "28.4x"
        }
      ],

      "price_history": [
        { "date": "2021-01", "price": 95.0, "intrinsic_value": 130.0 },
        { "date": "2021-04", "price": 102.0, "intrinsic_value": 135.0 }
        // ... 每季一個資料點，最近 3-5 年
      ]
    }
    // ... 更多股票
  ]
}
```

---

## 3. 前端 UI 規格（基於 Figma 設計）

### 3.1 設計系統

#### 色彩
| 用途 | 色碼 | 說明 |
|------|------|------|
| 背景主色 | `#f7f9fb` | 頁面背景 |
| 側邊欄背景 | `#f1f5f9` | Sidebar 背景 |
| 文字主色 | `#191c1e` | 標題、數據 |
| 文字次色 | `#45464d` | 標籤、說明文字 |
| 文字淡色 | `#64748b` | 輔助資訊 |
| 正向（綠） | `#006e2f` | 正值、通過指標 |
| 負向（紅） | `#ba1a1a` | 負值、警示 |
| 通過背景 | `#6bff8f` | 健康檢查通過圓形圖示背景 |
| 中性標籤背景 | `#e6e8ea` | Tag 背景 |
| 強調背景 | `#131b2e` | 交易所 Badge (TWSE) |
| 邊框 | `rgba(198,198,205,0.1)` | 表格、卡片邊框 |
| 白色卡片 | `#ffffff` | 卡片、表格背景 |

#### 字型
| 用途 | 字型 | 大小 |
|------|------|------|
| 品牌名稱 | Manrope Bold | 20px |
| 頁面標題 | Manrope ExtraBold | 30px |
| 面板標題 | Manrope ExtraBold | 24px |
| 數據大值 | Manrope Bold | 20px |
| 內文 | Inter Regular | 16px / 14px |
| 標籤 | Inter Bold / Medium | 10-12px, uppercase, tracking |
| 中文內文 | Noto Sans TC (系統 fallback) | 同上 |

#### 圓角
| 元件 | 圓角 |
|------|------|
| 卡片 | 12px |
| 按鈕 | 12px |
| 輸入框 | 8px (shadcn 預設) |
| 側邊欄 active 項 | 8px |
| Tag / Badge | 4px |
| 圓形圖示 | 9999px (圓形) |

### 3.2 Layout 結構

```
┌──────────────────────────────────────────────────┐
│ [Top Bar - 64px 高, 固定在頂部]                    │
│  左: 台權值: 17,234.5  恐慌指數: 14.2              │
│  右: 通知圖示 + 暗色模式切換                        │
├──────────┬───────────────────────────────────────┤
│ Sidebar  │  Main Content Area                    │
│ 256px    │  max-width: 1024px                    │
│          │  padding: 32px                        │
│ Logo     │                                       │
│ 概覽     │  [頁面內容依路由切換]                    │
│ 篩選器✓  │                                       │
│ 設定     │                                       │
│ 匯出資料 │                                       │
│          │                                       │
└──────────┴───────────────────────────────────────┘
```

- Sidebar 固定在左側，寬度 256px
- Top Bar 高度 64px，毛玻璃效果 (`backdrop-blur`)，固定在頂部
- Main Content 使用 `pl-[256px]` 避免被 Sidebar 遮擋
- 頁面背景：`#f7f9fb`

### 3.3 元件規格

---

#### 3.3.1 Sidebar (`components/layout/sidebar.tsx`)

**外觀**：
- 寬度：256px，高度：100vh，固定定位
- 背景：`#f1f5f9`
- Padding：16px

**內容**：
- **Logo 區塊**：
  - 主標題：「Value Intel」Manrope Bold 20px `#0f172a`
  - 副標題：「Institutional Terminal」Manrope Medium 12px `#64748b`
  - 底部間距：32px
- **導覽項目**（垂直排列，gap 4px）：
  - 每項：`px-16 py-12`，flex row，gap 12px
  - 圖示：18px × 18px（Lucide icons）
  - 文字：16px 中文
  - **Active 狀態**：白色背景 + `rounded-8` + `shadow-sm`，文字色 `#0f172a`
  - **Inactive 狀態**：無背景，文字色 `#64748b`

| 導覽項目 | 圖示 | 路由 |
|---------|------|------|
| 概覽 | LayoutDashboard | /overview |
| 篩選器 | Filter | / (首頁) |
| 設定 | Settings | /settings |
| 匯出資料 | Download | /export |

---

#### 3.3.2 Top Bar (`components/layout/top-bar.tsx`)

**外觀**：
- 高度 64px，固定在頂部
- 背景：`rgba(255,255,255,0.8)` + `backdrop-blur-sm`
- 底部邊框：`rgba(226,232,240,0.1)`
- 水平 padding：32px

**內容**：
- **左側**：
  - 「加權指數: 17,234.5」Inter SemiBold 12px `#0f172a`
  - 「恐慌指數: 14.2」Inter Regular 12px `#64748b`
  - 兩者之間 gap 16px
- **右側**：
  - 通知鈴鐺圖示 (18×18)
  - 暗色模式切換圖示 (16×20)
  - 兩者 gap 16px

---

#### 3.3.3 Filter Bar (`components/screener/filter-bar.tsx`)

**外觀**：
- 白色卡片背景，圓角 12px
- Padding：24px
- 第一行放搜尋 + 下拉 + 滑桿，第二行放按鈕

**內容**：
- **搜尋輸入框**：
  - 標籤：「搜尋股票代碼」12px
  - Placeholder：「輸入代碼，例如 AAPL 或 2330」
  - 左側搜尋圖示
  - 寬度：352px
- **產業板塊下拉選單**：
  - 標籤：「產業板塊」
  - 預設值：「所有板塊」
  - 寬度：224px
  - 選項：所有板塊、電子、金融、傳產、生技、半導體 等
- **安全邊際滑桿**：
  - 標籤：「安全邊際 (%)」
  - 右側顯示當前值（如 `> 15%`）
  - 範圍：0% ~ 50%，預設 15%
  - 寬度：288px
- **套用篩選 按鈕**：
  - 黑色背景，白色文字
  - 左側有重新整理圖示
  - 文字：「套用篩選」
  - 圓角：8px
  - 寬度：124px，高度：40px

**行為**：
- 所有篩選條件即時套用（客戶端過濾）
- 按鈕點擊後重置分頁到第一頁

---

#### 3.3.4 Results Table (`components/screener/results-table.tsx`)

**表頭欄位**（共 8 欄）：

| 欄位 | 中文名稱 | 寬度比例 | 對齊 | 排序 |
|------|---------|---------|------|------|
| ticker | 股票代碼 | 1.2 | 左 | 可 |
| name | 公司名稱 | 0.8 | 左 | 可 |
| close_price | 當前股價 | 1.1 | 左 | 可 |
| ncav_per_share | NCAV (每股) | 1.0 | 左 | 可 |
| fcf_yield | 自由現金流收益率 | 1.1 | 左 | 可 |
| normalized_value | 常態化價值 | 1.0 | 左 | 可 |
| margin_of_safety | 安全邊際 | 1.2 | 中 | 可 |
| risk_tags | 風險標籤 | 1.5 | 左 | 否 |

**表頭樣式**：
- 文字：11px uppercase，tracking 0.55px，色 `#45464d`
- 底部邊框：`rgba(198,198,205,0.1)`
- 行高：62px

**資料行樣式**：
- 行高：約 52px（`py-16`）
- 底部邊框：同表頭
- Hover：微妙背景變化
- 點擊：開啟右側 Slide-over Panel

**欄位特殊渲染**：
- **股票代碼**：Inter Bold 14px `#191c1e`（如 `2317.TW`）
- **當前股價**：格式 `$580.00`
- **NCAV**：格式 `$82.10`；若 NCAV > 收盤價，文字顯示綠色 `#006e2f`
- **FCF 收益率**：格式 `8.4%`；>8% 顯示綠色
- **安全邊際**：
  - 有安全邊際時：綠色圓形 Badge + 白字（如 `+36.7% 安全邊際`），下方顯示「逆向機會」標籤（橘色背景）
  - 無顯著安全邊際時：普通灰色文字（如 `9.4%`）
- **風險標籤**：多個 Tag 並列
  - 正面標籤：灰底黑字（如「穩定自由現金流」「高流動性」）
  - 警告標籤：紅色/橘色背景（如「週期性風險」）
  - 特殊標籤：「盈域洞察驗證」等

---

#### 3.3.5 Pagination (`components/screener/pagination.tsx`)

**外觀**：
- 左側文字：「顯示 1,248 檔機構篩選中的前 5 檔」
- 右側分頁按鈕：`< 1 2 3 >`
  - 當前頁：黑色背景白字
  - 其他頁：白色背景黑字
  - 按鈕大小：約 32×32px
- 每頁顯示：5 / 10 / 25 筆（預設 5 筆）

---

#### 3.3.6 Market Confidence Card (`components/screener/market-confidence.tsx`)

**外觀**：
- 白色卡片，圓角 12px，padding 24px
- 標題前有 sparkles emoji/icon

**內容**（3 行統計）：

| 指標 | 值 | 格式 |
|------|----|----|
| 篩選結果平均安全邊際 | 14.2% | 百分比 |
| 深度價值信號總數 | 42 | 整數，藍色加粗 |
| 平均自由現金流收益率 | 5.1% | 百分比 |

---

#### 3.3.7 Alpha Insight Card (`components/screener/alpha-insight.tsx`)

**外觀**：
- 深色背景（深灰/黑色漸層）
- 右下角裝飾圖形（半透明星星圖案）
- 圓角 12px

**內容**：
- 標題：「Alpha 機構洞察」白色大字 + sparkles 圖示
- 摘要文字：白色 14px，描述當前市場洞察
- CTA 按鈕：「下載完整分析報告」白色邊框按鈕

---

#### 3.3.8 Slide-over Panel (`components/detail/slide-over-panel.tsx`)

**外觀**：
- 寬度：580px，從右側滑入
- 背景：`#f7f9fb`
- 左邊框：`rgba(198,198,205,0.1)`
- 陰影：`shadow-2xl`
- 全屏 overlay backdrop：`bg-black/20` + `backdrop-blur-sm`

**動畫**：
- 開啟：從右側滑入 (transform translateX)
- 關閉：滑出至右側
- Overlay 漸入漸出

**Header**（105px 高）：
- 左側：
  - 交易所 Badge：黑底白字「TWSE」（`#131b2e`，圓角 4px，10px Bold）
  - 股票標題：「2330.TW - 台積電」Manrope ExtraBold 24px
  - 全名：「台灣積體電路製造股份有限公司」14px `#45464d`
- 右側：關閉按鈕（圓形，14px X icon）
- 底部邊框：`#e6e8ea`

**可滾動內容區** (`overflow-y-auto`)：
- Padding：32px
- 各 Section 之間 gap：40px

---

#### 3.3.9 Valuation Summary (`components/detail/valuation-summary.tsx`)

**Section 標題**：「估值摘要」11px uppercase tracking 0.88px `#45464d`

**三張卡片**（3 欄 grid，gap 16px）：

每張卡片：
- 白色背景，圓角 8px，高度 116px，padding 20px
- 上方標籤：10px uppercase tracking `#45464d`
- 中間數值：Manrope Bold 20px `#191c1e`
- 下方備註：10px SemiBold，綠/紅色

| 卡片 | 標籤 | 值範例 | 備註範例 | 備註色 |
|------|------|--------|---------|--------|
| NCAV | NCAV | NT$ 412 | (-29.0% 價差) | 紅 `#ba1a1a` |
| FCF | 自由現金流收益率 | 6.82% | (+1.2% 機構溢價) | 綠 `#006e2f` |
| 常態化 | 常態化價值 | NT$ 745 | (+28.4% 潛在上漲空間) | 綠 `#006e2f` |

**最佳估值卡片**（第三張）額外有 2px 黑色外框高亮

**卡片下方**：
- 「目前交易價格」+ 「NT$ 580.00」左右排列

---

#### 3.3.10 Price vs Intrinsic Value Chart (`components/detail/price-chart.tsx`)

**Section 標題列**：
- 左：「股價 VS 內在價值」11px uppercase
- 右：圖例
  - 實線 + 「市場價格」
  - 虛線 + 「內在價值」

**圖表區域**：
- 高度：256px
- 背景：`rgba(242,244,246,0.5)`，圓角 12px
- X 軸：時間（季度），隱藏軸線
- Y 軸：價格，隱藏軸線
- **市場價格線**：黑色實線 2px
- **內在價值線**：綠色 `#006e2f` 虛線 2px

**Tooltip**：
- 白色卡片，圓角 4px，shadow-xl
- 顯示：日期、價格、內在價值
- 格式如 Figma 設計所示

**資料**：使用 `price_history` 陣列，Recharts `LineChart` 元件

---

#### 3.3.11 Financial Health Checklist (`components/detail/health-checklist.tsx`)

**Section 標題**：「機構健康檢查清單」

**4 個檢查項**（垂直排列，gap 12px）：

每項：
- 白色背景，圓角 8px，padding 16px
- 左側：圓形圖示 24×24
  - 通過：綠色背景 `#6bff8f` + 白色勾勾
  - 未通過：灰色背景 `#e6e8ea` + 灰色橫線（—）
- 中間：檢查項名稱 14px Medium
- 右側：實際值 12px Bold `#45464d`

| 檢查項 | 通過圖示 |
|--------|---------|
| 流動比率 > 120% | 綠圓勾 |
| 營運現金流連 3 年正值 | 綠圓勾 |
| 負債權益比 < 40% | 灰圓橫線 |
| 利息保障倍數 > 5x | 綠圓勾 |

---

#### 3.3.12 Detail Footer (`components/detail/detail-footer.tsx`)

**主按鈕**：「生成投資信賴報告」
- 黑色背景，白字 14px，tracking 0.35px
- 圓角 12px，py-16，全寬
- shadow-lg
- 右側有小箭頭圖示
- Hover：`opacity-90`

**次要按鈕**：「加入觀察名單」
- 透明背景，灰色文字 12px uppercase tracking 1.2px
- py-12，全寬，居中

---

## 4. 使用者互動流程

### 4.1 主要流程
```
使用者進入首頁 (篩選器頁)
  → 看到預設篩選結果（安全邊際 > 15%）
  → 可調整搜尋、產業、安全邊際滑桿
  → 點擊「套用篩選」重新過濾
  → 瀏覽結果表格，可排序
  → 點擊任一股票列
    → 右側 Slide-over Panel 滑入
    → 查看估值摘要、走勢圖、健康檢查
    → 可點「生成投資信賴報告」或「加入觀察名單」
    → 點 X 或點 overlay 關閉面板
  → 可翻頁查看更多結果
  → 底部查看市場信心指標和 Alpha 洞見
```

### 4.2 資料流
```
GitHub Actions (每日 18:00)
  → 執行 Python 腳本
  → 抓取 yfinance + FinMind 資料
  → 計算三種估值模型
  → 執行篩選引擎
  → 匯出 data.json
  → Git commit & push
  → 觸發 Vercel 重新部署
  → 前端 SSG 重新生成靜態頁面
```

---

## 5. GitHub Actions 排程 (`daily-scan.yml`)

```yaml
name: Daily Stock Scan

on:
  schedule:
    - cron: '0 10 * * 1-5'  # UTC 10:00 = UTC+8 18:00, 週一到週五
  workflow_dispatch:          # 手動觸發

jobs:
  scan:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Install uv
        uses: astral-sh/setup-uv@v4
      - name: Install dependencies
        run: cd backend && uv sync
      - name: Run scanner
        run: cd backend && uv run python src/main.py
        env:
          FINMIND_TOKEN: ${{ secrets.FINMIND_TOKEN }}
      - name: Commit data.json
        run: |
          cp backend/output/data.json frontend/public/data.json
          cd frontend
          git config user.name "ValuSight Bot"
          git config user.email "bot@valusight.dev"
          git add public/data.json
          git diff --cached --quiet || git commit -m "chore: update data.json $(date +%Y-%m-%d)"
          git push
```

---

## 6. 實作順序與開發階段

### Phase 1：專案初始化與後端核心 (Backend MVP)
1. 初始化 uv Python 專案 (`backend/`)
2. 實作 `data_fetcher.py`：yfinance + FinMind API 串接
3. 實作 `valuation.py`：三種估值模型
4. 實作 `screener.py`：三道篩選關卡
5. 實作 `exporter.py`：產出 `data.json`
6. 撰寫單元測試
7. 用少量股票驗證 end-to-end 正確性

### Phase 2：前端基礎建設
1. 初始化 Next.js + Tailwind CSS + shadcn/ui
2. 設定字型（Manrope, Inter, Noto Sans TC）
3. 實作 Layout（Sidebar + Top Bar）
4. 建立 TypeScript 型別定義 (`types.ts`)
5. 建立 data.json 載入邏輯

### Phase 3：篩選器頁面
1. 實作 Filter Bar（搜尋、下拉、滑桿）
2. 實作 Results Table（排序、客戶端過濾）
3. 實作 Pagination
4. 實作 Market Confidence Card
5. 實作 Alpha Insight Card

### Phase 4：個股詳情面板
1. 實作 Slide-over Panel（動畫、overlay）
2. 實作 Valuation Summary Cards
3. 實作 Price vs Intrinsic Value Chart (Recharts)
4. 實作 Health Checklist
5. 實作 Footer Actions

### Phase 5：自動化與部署
1. 設定 GitHub Actions workflow
2. 部署前端至 Vercel
3. 測試完整 daily pipeline
4. 暗色模式支援（Phase 2 可延後）

---

## 7. 驗證清單

- [ ] Python 後端能正確抓取至少 100 檔台股資料
- [ ] 三種估值模型計算結果與手動計算一致
- [ ] data.json 格式符合本文件定義的 schema
- [ ] 前端 SSG 能正確讀取 data.json 並渲染
- [ ] 篩選器即時過濾功能正常
- [ ] 表格排序功能正常
- [ ] 點擊股票列能開啟 Slide-over Panel
- [ ] Recharts 圖表正確顯示走勢對比
- [ ] 分頁功能正常
- [ ] Lighthouse LCP < 1.5 秒
- [ ] 響應式佈局在 mobile 上可用
- [ ] GitHub Actions 能成功執行完整 pipeline

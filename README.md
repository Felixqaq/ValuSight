# ValuSight

> 🔗 **Live Site → <https://felixqaq.github.io/ValuSight/>**

台股價值投資分析儀表板——自動化抓取全市場資料、計算內在價值，幫你找出被低估的台灣股票。

![Next.js](https://img.shields.io/badge/Next.js-16-black?logo=next.js)
![Python](https://img.shields.io/badge/Python-3.11+-blue?logo=python)
![GitHub Actions](https://img.shields.io/badge/CI-GitHub_Actions-2088FF?logo=github-actions)
![License](https://img.shields.io/github/license/Felixqaq/ValuSight)

---

## ✨ Features

- **全市場篩選** — 自動掃描 TWSE + TPEX 全部四位數普通股，排除 ETF 與權證
- **多重估值模型**
  - NCAV（淨流動資產價值）
  - FCF Yield（自由現金流收益率）
  - Normalized Earnings（正常化盈餘）
  - Altman Z-Score（破產風險預警，非金融股）
- **安全邊際篩選** — 依 Graham 原則，股價低於內在價值 70% 才入選
- **金融股專屬規則** — sector 17 金融類股使用獨立的 P/B、P/E、權益比率篩選
- **逆向指標** — 標記 52 週高點回落超過 30% 的股票
- **Featured Stock 詳情** — 完整三表、月營收、價格對照圖
- **社群熱度雷達** — 從 Hacker News / Reddit / PTT（排除新聞）找出社群正在用什麼、什麼正在爆紅，
  對應到產品背後的公司並給出「值不值得買進」的評分，同時標出台股受惠鏈是否已通過價值篩選
  （細節見 [`docs/SOCIAL_TRENDS.md`](docs/SOCIAL_TRENDS.md)）
- **每日自動更新** — GitHub Actions 每晚自動執行 pipeline 並部署至 GitHub Pages

---

## 🏗️ Tech Stack

| Layer | Technology | Purpose |
| --- | --- | --- |
| Frontend | Next.js (App Router), React 19 | 靜態頁面與互動式 detail panel |
| UI | Tailwind CSS, shadcn/ui, Recharts | 排版、元件庫、圖表 |
| Backend | Python 3.11+, Pandas, NumPy | 資料抓取、估值計算、JSON 輸出 |
| Data Sources | TWSE / TPEX OpenAPI, yfinance, FinMind | 股票清單、價格、財務報表 |
| CI/CD | GitHub Actions | 測試、Pipeline 執行、GitHub Pages 部署 |
| Package Mgmt | uv (backend), npm (frontend) | 依賴管理 |

---

## 📂 Project Structure

```
ValuSight/
├── backend/                # Python data pipeline
│   ├── src/
│   │   ├── main.py         # Entry point
│   │   ├── data_fetcher.py # Data collection from APIs
│   │   ├── valuation.py    # Valuation models
│   │   ├── screener.py     # Screening rules
│   │   ├── exporter.py     # JSON output
│   │   ├── social_main.py  # Social trend pipeline entry point
│   │   ├── social_sources.py    # Hacker News / Reddit / PTT collectors (news excluded)
│   │   ├── product_catalog.py   # Product -> company -> ticker mapping
│   │   ├── social_trends.py     # Buzz & breakout scoring
│   │   ├── social_valuation.py  # Buy / hold verdicts for the companies behind products
│   │   └── social_exporter.py   # social.json output
│   ├── data/               # Curated inputs (product catalog, EPS cache)
│   ├── tests/              # Backend tests
│   └── output/             # Generated data snapshots
├── frontend/               # Next.js frontend
│   ├── app/                # App Router pages (incl. /social)
│   ├── components/         # UI components
│   │   ├── screener/       # Screener dashboard
│   │   ├── social/         # Social trend dashboard
│   │   └── detail/         # Stock detail panel
│   ├── lib/                # Data loader & types
│   └── public/             # Static assets, data.json & social.json
├── docs/                   # Specs & notes
└── .github/workflows/      # CI/CD pipelines
```

---

## 🚀 Getting Started

### Prerequisites

- **Python 3.11+** and [uv](https://docs.astral.sh/uv/)
- **Node.js 22+** and npm

### Backend

```bash
cd backend
cp example.env .env          # Configure API tokens (e.g. FINMIND_TOKEN)
uv sync                      # Install dependencies
uv run python -m src.main    # Run the data pipeline
uv run python -m src.social_main  # Run the social trend pipeline (optional)
```

### Frontend

```bash
cd frontend
npm install
npm run dev                  # Start dev server at http://localhost:3000
```

> **Note:** The frontend reads `frontend/public/data.json`. Run the backend pipeline first, then copy the output:
>
> ```bash
> cp backend/output/data.json frontend/public/data.json
> ```
>
> `frontend/public/social.json` powers the `/social` page and is optional — without it the page
> renders an empty state:
>
> ```bash
> cp backend/output/social.json frontend/public/social.json
> ```

---

## 🧪 Testing

### Backend

```bash
cd backend
uv run pytest -q
uv run python -m compileall src tests
```

### Frontend

```bash
cd frontend
npm run lint
npm run build
```

---

## ⚙️ GitHub Actions Workflows

| Workflow | Trigger | Description |
| --- | --- | --- |
| **Nightly Pages Deployment** | Daily schedule (18:07 TST) / Manual | Runs full pipeline + social trend pipeline → builds frontend → deploys to GitHub Pages |
| **Vercel Production Deployment** | Push to `main` (frontend changes) | Deploys frontend to Vercel |
| **Continuous Integration** | Push / PR to `master` | Runs backend tests + frontend lint & build; successful `master` pushes preserve the latest deployed `data.json` and deploy <https://felixqaq.github.io/ValuSight/> |
| **Run Data Pipeline** | Manual | Runs pipeline in selected mode (`full_market`, `full_market_with_detail`, `single_stock_detail`, `social_trends`) and uploads artifact |

---

## 📊 Data Flow

```
TWSE / TPEX OpenAPI ──┐
yfinance ─────────────┤──▶ backend pipeline ──▶ data.json ──▶ frontend (static)
FinMind (fallback) ───┘
```

1. **Fetch** — Universe, prices, financial basics, valuation snapshots from official APIs
2. **Enrich** — FinMind fills missing fields for financial-sector stocks & featured stock detail
3. **Valuate** — NCAV, FCF Yield, Normalized Earnings, Altman Z-Score
4. **Screen** — Safety margin + risk control filters (general industry & financial-sector specific)
5. **Export** — `data.json` with qualified stocks, market confidence, and alpha insights

### Social trend flow

```
Hacker News ─┐
Reddit ──────┤─▶ community posts ─(news excluded)─▶ product match ─▶ buzz & breakout score ─┐
PTT ─────────┘                     (product_catalog.json)                                   │
                                                                                            ▼
                          yfinance fundamentals ─▶ buy / hold verdict ─▶ social.json ─▶ /social
                                                          ▲
                                       data.json ─────────┘  (flags qualified TW supply-chain names)
```

---

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

---

## 📜 License

This project is open source. See the repository for license details.

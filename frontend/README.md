# ValuSight Frontend

Next.js frontend for ValuSight.

## Current role

The frontend reads a static snapshot from `public/data.json` and renders:

- screener results
- featured stock detail panel
- valuation summary
- financial statements
- monthly revenue
- one-year price-vs-intrinsic-value chart

## Data source

- runtime source: `frontend/public/data.json`
- loader: `frontend/lib/data.ts`
- upstream producer: `backend/src/main.py`

## Local development

```bash
npm install
npm run dev
```

Open `http://localhost:3000`.

## Static export

The frontend now supports `next build` static export for GitHub Pages.

- local build: `npm run build`
- GitHub Pages build: set `GITHUB_PAGES=true`
- project-site base path: set `PAGES_BASE_PATH=/<repo-name>`

## Notes

- The repo snapshot is often a featured pilot stock payload rather than a full-market export.
- The detail panel is optimized for records that include `financial_statements` and `monthly_revenue`.

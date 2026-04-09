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

## Notes

- The repo snapshot is often a featured pilot stock payload rather than a full-market export.
- The detail panel is optimized for records that include `financial_statements` and `monthly_revenue`.

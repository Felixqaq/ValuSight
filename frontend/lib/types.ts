export interface ScreenerMeta {
  updated_at: string
  total_stocks_scanned: number
  total_qualified: number
  taiex_index: number
  vix: number
}

export interface MarketConfidence {
  avg_margin_of_safety: number
  deep_value_signal_count: number
  avg_fcf_yield: number
}

export interface AlphaInsight {
  title: string
  summary: string
  cta_label: string
  cta_url: string
}

export interface HealthCheck {
  label: string
  passed: boolean
  value: string
}

export interface PriceHistoryPoint {
  date: string
  price: number
  intrinsic_value: number
}

export interface FinancialStatementRow {
  key: string
  label: string
  values: Array<number | null>
}

export interface FinancialStatementTable {
  title: string
  periods: string[]
  rows: FinancialStatementRow[]
}

export interface FinancialStatements {
  income_statement: FinancialStatementTable | null
  balance_sheet: FinancialStatementTable | null
  cash_flow_statement: FinancialStatementTable | null
}

export interface MonthlyRevenuePoint {
  date: string
  revenue: number | null
  revenue_year: number | null
  revenue_month: number | null
}

export interface CompanyDetails {
  stock_id: string
  full_name: string
  ticker: string
  exchange: string
  sector: string
  report_date: string | null
  shares_outstanding: number | null
  market_cap: number | null
  market_cap_display: string | null
  close_price: number | null
  week52_high: number | null
  week52_low: number | null
  pe_ratio: number | null
  pb_ratio: number | null
  dividend_yield: number | null
}

export interface ValuationDetails {
  normalized_formula: string
  normalized_eps_formula: string
  normalized_eps: number | null
  latest_annualized_eps: number | null
  defensive_pe_ratio: number | null
  normalized_value: number | null
  normalized_discount: number | null
  pe_ratio: number | null
  pb_ratio: number | null
  dividend_yield: number | null
  altman_z_score?: number | null
  altman_zone?: string | null
  ncav_formula: string
  current_assets: number | null
  total_liabilities: number | null
  shares_outstanding: number | null
  ncav_per_share: number | null
  fcf: number | null
  fcf_yield: number | null
}

export interface StockRecord {
  stock_id: string
  ticker: string
  name: string
  sector: string
  exchange: string
  close_price: number
  currency: string
  market_cap: number
  market_cap_display: string
  week52_high: number
  week52_low: number
  ncav_per_share: number
  fcf_yield: number
  normalized_value: number
  margin_of_safety: number
  margin_of_safety_label: string
  altman_z_score?: number | null
  altman_zone?: string | null
  is_contrarian: boolean
  contrarian_drop_pct: number
  risk_tags: string[]
  health_checks: HealthCheck[]
  price_history: PriceHistoryPoint[]
  financial_statements?: FinancialStatements | null
  monthly_revenue?: MonthlyRevenuePoint[]
  company_details: CompanyDetails
  valuation_details: ValuationDetails
}

export interface ScreenerData {
  meta: ScreenerMeta
  market_confidence: MarketConfidence
  alpha_insight: AlphaInsight
  featured_stock?: StockRecord | null
  stocks: StockRecord[]
}

export type SortableStockKey =
  | "ticker"
  | "name"
  | "close_price"
  | "ncav_per_share"
  | "fcf_yield"
  | "normalized_value"
  | "margin_of_safety"

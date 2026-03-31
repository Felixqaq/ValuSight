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

export interface StockRecord {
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
  is_contrarian: boolean
  contrarian_drop_pct: number
  risk_tags: string[]
  health_checks: HealthCheck[]
  price_history: PriceHistoryPoint[]
}

export interface ScreenerData {
  meta: ScreenerMeta
  market_confidence: MarketConfidence
  alpha_insight: AlphaInsight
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

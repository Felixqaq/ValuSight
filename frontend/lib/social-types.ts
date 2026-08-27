export interface SocialMeta {
  generated_at: string
  catalog_version: string
  hot_window_days: number
  lookback_days: number
  sources: string[]
  posts_collected: number
  posts_used: number
  news_posts_excluded: number
  per_source: Record<string, number>
}

export interface SocialSummary {
  headline: string
  tracked_products: number
  breakout_products: number
  companies_evaluated: number
  buy_candidates: number
  top_breakouts: string[]
}

export interface SocialSamplePost {
  source: string
  community: string
  title: string
  url: string | null
  permalink: string
  score: number
  comment_count: number
  created_at: string
}

export interface SupplyChainLink {
  stock_id: string
  name: string
  role: string
  screener_qualified?: boolean
  margin_of_safety?: number | null
  close_price?: number | null
}

export interface ProductTrend {
  product_id: string
  product: string
  category: string
  company: string
  ticker: string | null
  exchange: string | null
  mentions: number
  hot_mentions: number
  baseline_mentions: number
  engagement: number
  hot_engagement: number
  momentum: number
  buzz_score: number
  is_breakout: boolean
  communities: string[]
  sources: string[]
  tw_supply_chain: SupplyChainLink[]
  sample_posts: SocialSamplePost[]
}

export interface CompanyProductSummary {
  product_id: string
  product: string
  category: string
  buzz_score: number
  mentions: number
  momentum: number
  is_breakout: boolean
}

export interface CompanyFundamentals {
  ticker: string
  currency: string | null
  price: number | null
  market_cap: number | null
  trailing_pe: number | null
  forward_pe: number | null
  price_to_book: number | null
  price_to_sales: number | null
  fcf_yield: number | null
  revenue_growth: number | null
  profit_margin: number | null
  return_on_equity: number | null
  debt_to_equity: number | null
  week52_high: number | null
  week52_low: number | null
  pct_from_52w_high: number | null
}

export type VerdictTone =
  | "positive"
  | "accumulate"
  | "neutral"
  | "negative"
  | "unlisted"
  | "unknown"

export interface CompanyVerdict {
  company: string
  ticker: string | null
  exchange: string | null
  buzz_score: number
  mentions: number
  momentum: number
  is_breakout: boolean
  communities: string[]
  products: CompanyProductSummary[]
  tw_supply_chain: SupplyChainLink[]
  verdict: string
  verdict_tone: VerdictTone
  score: number | null
  reasons: string[]
  risks: string[]
  fundamentals: CompanyFundamentals | null
}

export interface SocialData {
  meta: SocialMeta
  summary: SocialSummary
  trends: ProductTrend[]
  companies: CompanyVerdict[]
}

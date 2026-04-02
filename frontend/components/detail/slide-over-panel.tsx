"use client"

import { X } from "lucide-react"

import { CompanyDetails } from "@/components/detail/company-details"
import { DetailFooter } from "@/components/detail/detail-footer"
import { FinancialStatements } from "@/components/detail/financial-statements"
import { HealthChecklist } from "@/components/detail/health-checklist"
import { MonthlyRevenue } from "@/components/detail/monthly-revenue"
import { PriceChart } from "@/components/detail/price-chart"
import { ValuationDetails } from "@/components/detail/valuation-details"
import { ValuationSummary } from "@/components/detail/valuation-summary"
import { Badge } from "@/components/ui/badge"
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetTitle,
} from "@/components/ui/sheet"
import type { StockRecord } from "@/lib/types"
import { getStockDisplayName } from "@/lib/utils"

interface SlideOverPanelProps {
  open: boolean
  stock: StockRecord | null
  averageFcfYield: number
  onOpenChange: (open: boolean) => void
}

function getFallbackCompanyDetails(stock: StockRecord) {
  return stock.company_details ?? {
    stock_id: stock.stock_id,
    full_name: stock.name,
    ticker: stock.ticker,
    exchange: stock.exchange,
    sector: stock.sector,
    report_date: null,
    shares_outstanding: null,
    market_cap: stock.market_cap ?? null,
    market_cap_display: stock.market_cap_display ?? null,
    close_price: stock.close_price ?? null,
    week52_high: stock.week52_high ?? null,
    week52_low: stock.week52_low ?? null,
    pe_ratio: null,
    pb_ratio: null,
    dividend_yield: null,
  }
}

function getFallbackValuationDetails(stock: StockRecord) {
  return stock.valuation_details ?? {
    normalized_formula: "常態化價值 = 常態化 EPS × 防禦性 PE",
    normalized_eps_formula: "常態化 EPS = 歷史 EPS 平均；若 eps_year_2~5 缺值則直接採用 eps_year_1",
    normalized_eps: null,
    latest_annualized_eps: null,
    defensive_pe_ratio: 10,
    normalized_value: stock.normalized_value ?? null,
    normalized_discount: stock.margin_of_safety ?? null,
    pe_ratio: null,
    pb_ratio: null,
    dividend_yield: null,
    ncav_formula: "NCAV 每股 = (流動資產 - 總負債) ÷ 流通在外股數",
    current_assets: null,
    total_liabilities: null,
    shares_outstanding: null,
    ncav_per_share: stock.ncav_per_share ?? null,
    fcf: null,
    fcf_yield: stock.fcf_yield ?? null,
  }
}

export function SlideOverPanel({
  open,
  stock,
  averageFcfYield,
  onOpenChange,
}: SlideOverPanelProps) {
  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent
        side="right"
        showCloseButton={false}
        className="w-full max-w-full overflow-hidden border-l border-black/5 bg-background p-0 sm:w-[580px] sm:max-w-[580px]"
      >
        {stock ? (
          <>
            <div className="flex min-h-[105px] items-start justify-between gap-4 border-b border-[#e6e8ea] px-6 py-6 sm:px-8">
              <div className="space-y-3">
                <Badge className="rounded-[4px] bg-emphasis px-2 py-1 text-[10px] font-bold tracking-[0.12em] text-white uppercase">
                  {stock.exchange}
                </Badge>
                <div className="space-y-1">
                  <SheetTitle className="font-heading text-[24px] font-extrabold tracking-[-0.03em] text-[#191c1e] dark:text-white">
                    {stock.ticker} - {getStockDisplayName(stock.name)}
                  </SheetTitle>
                  <SheetDescription className="text-[14px] text-[#45464d] dark:text-[#a3b2c8]">
                    {stock.name}
                  </SheetDescription>
                </div>
              </div>

              <button
                type="button"
                onClick={() => onOpenChange(false)}
                className="inline-flex size-9 shrink-0 items-center justify-center rounded-full border border-border bg-white text-[#191c1e] transition hover:bg-[#eef2f6] dark:bg-card"
                aria-label="關閉詳情面板"
              >
                <X className="size-4" />
              </button>
            </div>

            <div className="flex-1 space-y-10 overflow-y-auto px-6 py-8 sm:px-8">
              <ValuationSummary
                stock={stock}
                averageFcfYield={averageFcfYield}
              />
              <ValuationDetails
                data={getFallbackValuationDetails(stock)}
                currency={stock.currency}
              />
              <CompanyDetails data={getFallbackCompanyDetails(stock)} />
              <FinancialStatements data={stock.financial_statements} />
              <MonthlyRevenue data={stock.monthly_revenue} />
              <PriceChart history={stock.price_history} currency={stock.currency} />
              <HealthChecklist items={stock.health_checks} />
            </div>

            <div className="border-t border-[#e6e8ea] px-6 py-6 sm:px-8">
              <DetailFooter />
            </div>
          </>
        ) : null}
      </SheetContent>
    </Sheet>
  )
}

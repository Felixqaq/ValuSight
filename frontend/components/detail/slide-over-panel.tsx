"use client"

import {
  BarChart3,
  Building2,
  FileText,
  ShieldCheck,
  TrendingUp,
  Wallet,
  X,
} from "lucide-react"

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
import { formatPercent, formatPrice, getStockDisplayName } from "@/lib/utils"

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
  function handleSectionJump(sectionId: string) {
    document.getElementById(sectionId)?.scrollIntoView({
      behavior: "smooth",
      block: "start",
    })
  }

  if (!stock) {
    return (
      <Sheet open={open} onOpenChange={onOpenChange}>
        <SheetContent
          side="right"
          showCloseButton={false}
          className="w-full max-w-full overflow-hidden border-l border-black/5 bg-background p-0 sm:w-[620px] sm:max-w-[620px]"
        />
      </Sheet>
    )
  }

  const heroStats = [
    {
      label: "收盤價",
      value: formatPrice(stock.close_price, stock.currency),
    },
    {
      label: "安全邊際",
      value: formatPercent(stock.margin_of_safety, 1),
    },
    {
      label: "FCF Yield",
      value: formatPercent(stock.fcf_yield, 2),
    },
    {
      label: "市值",
      value: stock.market_cap_display,
    },
  ]

  const detailSections = [
    {
      id: "valuation-summary",
      label: "估值摘要",
      icon: Wallet,
      content: (
        <ValuationSummary stock={stock} averageFcfYield={averageFcfYield} />
      ),
    },
    {
      id: "valuation-details",
      label: "估值推導",
      icon: TrendingUp,
      content: (
        <ValuationDetails
          data={getFallbackValuationDetails(stock)}
          currency={stock.currency}
        />
      ),
    },
    {
      id: "company-details",
      label: "公司資料",
      icon: Building2,
      content: <CompanyDetails data={getFallbackCompanyDetails(stock)} />,
    },
    {
      id: "financial-statements",
      label: "財務報表",
      icon: FileText,
      content: <FinancialStatements data={stock.financial_statements} />,
    },
    {
      id: "monthly-revenue",
      label: "月營收",
      icon: BarChart3,
      content: <MonthlyRevenue data={stock.monthly_revenue} />,
    },
    {
      id: "price-chart",
      label: "價格對照",
      icon: TrendingUp,
      content: (
        <PriceChart history={stock.price_history} currency={stock.currency} />
      ),
    },
    {
      id: "health-checklist",
      label: "健康檢查",
      icon: ShieldCheck,
      content: <HealthChecklist items={stock.health_checks} />,
    },
  ].filter((section) => section.content !== null)

  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent
        side="right"
        showCloseButton={false}
        className="w-full max-w-full overflow-hidden border-l border-black/5 bg-[#f7f8fa] p-0 sm:w-[620px] sm:max-w-[620px]"
      >
        <>
          <div className="border-b border-[#e6e8ea] bg-background px-6 py-6 shadow-[0_1px_0_rgba(15,23,42,0.04)] sm:px-8">
            <div className="flex items-start justify-between gap-4">
              <div className="space-y-3">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge className="rounded-[4px] bg-emphasis px-2 py-1 text-[10px] font-bold tracking-[0.12em] text-white uppercase">
                    {stock.exchange}
                  </Badge>
                  <Badge className="rounded-[4px] border border-black/5 bg-white px-2 py-1 text-[10px] font-bold tracking-[0.12em] text-[#45464d] uppercase shadow-none">
                    Featured pilot
                  </Badge>
                </div>
                <div className="space-y-1">
                  <SheetTitle className="font-heading text-[24px] font-extrabold tracking-[-0.03em] text-[#191c1e] dark:text-white">
                    {stock.ticker} - {getStockDisplayName(stock.name)}
                  </SheetTitle>
                  <SheetDescription className="text-[14px] text-[#45464d] dark:text-[#a3b2c8]">
                    以投資備忘錄式版面整合估值、三表與月營收，方便快速完成 featured stock 驗證。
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
          </div>

          <div className="flex-1 overflow-y-auto px-6 py-8 sm:px-8">
            <div className="sticky top-0 z-20 -mx-6 -mt-8 mb-8 space-y-4 border-b border-[#e6e8ea] bg-[#f7f8fa]/95 px-6 py-4 backdrop-blur sm:-mx-8 sm:px-8">
              <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
                {heroStats.map((stat) => (
                  <div
                    key={stat.label}
                    className="rounded-2xl border border-black/5 bg-white/95 px-4 py-3 shadow-sm"
                  >
                    <div className="text-[10px] font-semibold tracking-[0.16em] text-muted-foreground uppercase">
                      {stat.label}
                    </div>
                    <div className="mt-2 font-heading text-[18px] font-bold text-[#191c1e] dark:text-white">
                      {stat.value}
                    </div>
                  </div>
                ))}
              </div>

              <div className="flex gap-2 overflow-x-auto pb-1">
                {detailSections.map((section) => {
                  const Icon = section.icon

                  return (
                    <button
                      key={section.id}
                      type="button"
                      onClick={() => handleSectionJump(section.id)}
                      className="inline-flex shrink-0 items-center gap-2 rounded-full border border-black/5 bg-white px-3 py-2 text-[12px] font-semibold text-[#191c1e] shadow-sm transition hover:border-[#191c1e]/15 hover:bg-white"
                    >
                      <Icon className="size-3.5 text-muted-foreground" />
                      <span>{section.label}</span>
                    </button>
                  )
                })}
              </div>
            </div>

            <div className="space-y-5">
              {detailSections.map((section) => (
                <div
                  key={section.id}
                  id={section.id}
                  className="scroll-mt-28 rounded-[28px] border border-black/5 bg-white p-5 shadow-sm sm:p-6"
                >
                  {section.content}
                </div>
              ))}
            </div>
          </div>

          <div className="border-t border-[#e6e8ea] bg-background px-6 py-6 sm:px-8">
            <DetailFooter />
          </div>
        </>
      </SheetContent>
    </Sheet>
  )
}

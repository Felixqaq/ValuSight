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
  Dialog,
  DialogContent,
  DialogDescription,
  DialogTitle,
} from "@/components/ui/dialog"
import type { StockRecord } from "@/lib/types"
import {
  formatPercent,
  formatPrice,
  getStockDisplayName,
  hasFeaturedDetailData,
  hasFinancialStatementData,
  hasMonthlyRevenueData,
} from "@/lib/utils"

interface SlideOverPanelProps {
  open: boolean
  stock: StockRecord | null
  averageFcfYield: number
  onOpenChange: (open: boolean) => void
}

const DETAIL_WINDOW_CLASS =
  "h-[calc(100vh-1rem)] w-[calc(100vw-1rem)] max-w-none gap-0 overflow-hidden rounded-[28px] border border-black/10 bg-[#f7f8fa] p-0 shadow-[0_24px_80px_rgba(15,23,42,0.24)] dark:border-white/10 dark:bg-[#0d1218] sm:h-[calc(100vh-2rem)] sm:w-[calc(100vw-2rem)] lg:h-[calc(100vh-3rem)] lg:w-[calc(100vw-3rem)] lg:max-w-[1180px] 2xl:max-w-[1280px]"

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
      <Dialog open={open} onOpenChange={onOpenChange}>
        <DialogContent
          showCloseButton={false}
          className={`${DETAIL_WINDOW_CLASS} bg-background`}
        />
      </Dialog>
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

  const hasFeaturedDetail = hasFeaturedDetailData(stock)
  const hasFinancialStatements = hasFinancialStatementData(stock.financial_statements)
  const hasMonthlyRevenue = hasMonthlyRevenueData(stock.monthly_revenue)
  const hasPriceHistory = stock.price_history.length > 0
  const hasHealthChecks = stock.health_checks.length > 0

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
      content: hasFinancialStatements ? (
        <FinancialStatements data={stock.financial_statements} />
      ) : null,
    },
    {
      id: "monthly-revenue",
      label: "月營收",
      icon: BarChart3,
      content: hasMonthlyRevenue ? (
        <MonthlyRevenue data={stock.monthly_revenue} />
      ) : null,
    },
    {
      id: "price-chart",
      label: "價格對照",
      icon: TrendingUp,
      content: hasPriceHistory ? (
        <PriceChart history={stock.price_history} currency={stock.currency} />
      ) : null,
    },
    {
      id: "health-checklist",
      label: "健康檢查",
      icon: ShieldCheck,
      content: hasHealthChecks ? (
        <HealthChecklist items={stock.health_checks} />
      ) : null,
    },
  ].filter((section) => section.content !== null)

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent
        showCloseButton={false}
        className={DETAIL_WINDOW_CLASS}
      >
        <>
          <div className="border-b border-[#e6e8ea] bg-background px-6 py-5 shadow-[0_1px_0_rgba(15,23,42,0.04)] dark:border-white/10 dark:bg-[#101720] sm:px-8 xl:px-10">
            <div className="flex items-start justify-between gap-4">
              <div className="space-y-3">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge className="rounded-[4px] bg-emphasis px-2 py-1 text-[10px] font-bold tracking-[0.12em] text-white uppercase dark:bg-white dark:text-[#10161f]">
                    {stock.exchange}
                  </Badge>
                  {hasFeaturedDetail ? (
                    <Badge className="rounded-[4px] border border-black/5 bg-white px-2 py-1 text-[10px] font-bold tracking-[0.12em] text-[#45464d] uppercase shadow-none dark:border-white/10 dark:bg-white/10 dark:text-slate-200">
                      Featured pilot
                    </Badge>
                  ) : null}
                </div>
                <div className="space-y-1">
                  <DialogTitle className="font-heading text-[24px] font-extrabold tracking-[-0.03em] text-[#191c1e] xl:text-[28px] dark:text-white">
                    {stock.ticker} - {getStockDisplayName(stock.name)}
                  </DialogTitle>
                  <DialogDescription className="text-[14px] text-[#45464d] dark:text-[#a3b2c8]">
                    以投資備忘錄式版面整合估值、三表與月營收，方便快速完成 featured stock 驗證。
                  </DialogDescription>
                </div>
              </div>

              <button
                type="button"
                onClick={() => onOpenChange(false)}
                className="inline-flex size-9 shrink-0 items-center justify-center rounded-full border border-border bg-white text-[#191c1e] transition hover:bg-[#eef2f6] dark:border-white/10 dark:bg-[#151b23] dark:text-white dark:hover:bg-[#1b2430]"
                aria-label="關閉詳情面板"
              >
                <X className="size-4" />
              </button>
            </div>

            <div className="mt-4 space-y-3 border-t border-[#e6e8ea] pt-4 dark:border-white/10">
              <div className="flex flex-wrap gap-2">
                {heroStats.map((stat) => (
                  <div
                    key={stat.label}
                    className="min-w-[132px] rounded-2xl border border-black/5 bg-[#f4f6f8] px-3 py-2 dark:border-white/10 dark:bg-[#151b23]"
                  >
                    <div className="text-[10px] font-semibold tracking-[0.14em] text-muted-foreground uppercase">
                      {stat.label}
                    </div>
                    <div className="mt-1 font-heading text-[16px] font-bold text-[#191c1e] dark:text-white">
                      {stat.value}
                    </div>
                  </div>
                ))}
              </div>

              <div className="flex flex-wrap gap-2">
                {detailSections.map((section) => {
                  const Icon = section.icon

                  return (
                    <button
                      key={section.id}
                      type="button"
                      onClick={() => handleSectionJump(section.id)}
                      className="inline-flex items-center gap-1.5 rounded-full border border-black/5 bg-white px-3 py-1.5 text-[11px] font-semibold text-[#191c1e] transition hover:border-[#191c1e]/15 hover:bg-[#f8fafc] dark:border-white/10 dark:bg-[#151b23] dark:text-white dark:hover:border-white/20 dark:hover:bg-[#1b2430]"
                    >
                      <Icon className="size-3.5 text-muted-foreground" />
                      <span>{section.label}</span>
                    </button>
                  )
                })}
              </div>
            </div>
          </div>

          <div className="flex-1 overflow-y-auto px-6 py-6 sm:px-8 xl:px-10">
            <div className="space-y-4 2xl:space-y-5">
              {detailSections.map((section) => (
                <div
                  key={section.id}
                  id={section.id}
                  className="scroll-mt-6 rounded-[28px] border border-black/5 bg-white p-5 shadow-sm dark:border-white/10 dark:bg-[#111820] sm:p-6 xl:p-7"
                >
                  {section.content}
                </div>
              ))}
            </div>
          </div>

          <div className="border-t border-[#e6e8ea] bg-background px-6 py-6 dark:border-white/10 dark:bg-[#101720] sm:px-8 xl:px-10">
            <DetailFooter stock={stock} />
          </div>
        </>
      </DialogContent>
    </Dialog>
  )
}

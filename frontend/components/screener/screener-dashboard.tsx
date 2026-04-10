"use client"

import { useDeferredValue, useState, useTransition } from "react"

import { SlideOverPanel } from "@/components/detail/slide-over-panel"
import { AlphaInsight } from "@/components/screener/alpha-insight"
import { FilterBar } from "@/components/screener/filter-bar"
import { MarketConfidence } from "@/components/screener/market-confidence"
import { Pagination } from "@/components/screener/pagination"
import { ResultsTable } from "@/components/screener/results-table"
import type { ScreenerData, SortableStockKey, StockRecord } from "@/lib/types"
import {
  formatCompactNumber,
  formatInteger,
  formatUpdatedAt,
  getStockDisplayName,
  hasFeaturedDetailData,
} from "@/lib/utils"

interface ScreenerDashboardProps {
  data: ScreenerData
}

function sortStocks(
  stocks: StockRecord[],
  sortKey: SortableStockKey,
  sortDirection: "asc" | "desc"
) {
  const direction = sortDirection === "asc" ? 1 : -1

  return [...stocks].sort((left, right) => {
    const leftValue = left[sortKey]
    const rightValue = right[sortKey]

    if (typeof leftValue === "number" && typeof rightValue === "number") {
      return (leftValue - rightValue) * direction
    }

    return String(leftValue).localeCompare(String(rightValue), "zh-Hant") * direction
  })
}

export function ScreenerDashboard({ data }: ScreenerDashboardProps) {
  const [searchTerm, setSearchTerm] = useState("")
  const [selectedSector, setSelectedSector] = useState("所有板塊")
  const [minimumMarginOfSafety, setMinimumMarginOfSafety] = useState(15)
  const [sortKey, setSortKey] = useState<SortableStockKey>("margin_of_safety")
  const [sortDirection, setSortDirection] = useState<"asc" | "desc">("desc")
  const [currentPage, setCurrentPage] = useState(1)
  const [pageSize, setPageSize] = useState(5)
  const [selectedStock, setSelectedStock] = useState<StockRecord | null>(null)
  const [isApplying, startTransition] = useTransition()
  const deferredSearchTerm = useDeferredValue(searchTerm)
  const featuredStock = hasFeaturedDetailData(data.featured_stock ?? null)
    ? data.featured_stock ?? null
    : null

  const sectors = [
    "所有板塊",
    ...Array.from(new Set(data.stocks.map((stock) => stock.sector))).sort((left, right) =>
      left.localeCompare(right, "zh-Hant")
    ),
  ]

  const filteredStocks = data.stocks.filter((stock) => {
    const normalizedSearch = deferredSearchTerm.trim().toLowerCase()
    const matchesSearch =
      normalizedSearch.length === 0 ||
      stock.ticker.toLowerCase().includes(normalizedSearch) ||
      stock.name.toLowerCase().includes(normalizedSearch) ||
      getStockDisplayName(stock.name).toLowerCase().includes(normalizedSearch)

    const matchesSector =
      selectedSector === "所有板塊" || stock.sector === selectedSector

    const matchesMargin = stock.margin_of_safety >= minimumMarginOfSafety

    return matchesSearch && matchesSector && matchesMargin
  })

  const sortedStocks = sortStocks(filteredStocks, sortKey, sortDirection)
  const totalPages = Math.max(1, Math.ceil(sortedStocks.length / pageSize))
  const currentPageSafe = Math.min(currentPage, totalPages)
  const startOffset = (currentPageSafe - 1) * pageSize
  const paginatedStocks = sortedStocks.slice(startOffset, startOffset + pageSize)
  const startIndex = sortedStocks.length === 0 ? 0 : startOffset + 1
  const endIndex = Math.min(startOffset + pageSize, sortedStocks.length)

  function handleSortChange(key: SortableStockKey) {
    if (key === sortKey) {
      setSortDirection((current) => (current === "asc" ? "desc" : "asc"))
      return
    }

    setSortKey(key)
    setSortDirection(key === "ticker" || key === "name" ? "asc" : "desc")
  }

  function handleApply() {
    startTransition(() => {
      setCurrentPage(1)
    })
  }

  return (
    <>
      <section className="space-y-8">
        {featuredStock ? (
          <div className="rounded-xl border border-amber-200/70 bg-amber-50/70 p-5 shadow-sm dark:border-amber-500/20 dark:bg-amber-950/20">
            <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
              <div className="space-y-2">
                <div className="text-[12px] font-semibold tracking-[0.16em] text-amber-700 uppercase dark:text-amber-300">
                  Pilot 驗證樣本
                </div>
                <div className="font-heading text-[24px] font-extrabold tracking-[-0.03em] text-foreground">
                  {featuredStock.ticker} - {getStockDisplayName(featuredStock.name)}
                </div>
                <p className="max-w-2xl text-[14px] leading-7 text-muted-foreground">
                  這張卡片會固定保留 pilot 樣本的入口，即使它尚未進入 qualified 清單，也能直接打開檢查完整財報與月營收。
                </p>
              </div>
              <button
                type="button"
                onClick={() => setSelectedStock(featuredStock)}
                className="inline-flex items-center justify-center rounded-full bg-[#191c1e] px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-[#2b2f34] dark:bg-white dark:text-[#10161f] dark:hover:bg-white/90"
              >
                查看 {featuredStock.stock_id} 財報明細
              </button>
            </div>
          </div>
        ) : null}

        <div className="flex flex-col gap-4 rounded-xl border border-white/70 bg-white/70 p-6 shadow-sm backdrop-blur-sm dark:border-white/10 dark:bg-card/75">
          <div className="grid gap-6 xl:grid-cols-[minmax(0,1.08fr)_minmax(360px,0.92fr)]">
            <div className="space-y-6">
              <div className="space-y-2">
                <div className="text-[12px] font-semibold tracking-[0.16em] text-muted-foreground uppercase">
                  Institutional Screener
                </div>
                <h1 className="font-heading text-[30px] font-extrabold tracking-[-0.04em] text-[#191c1e] dark:text-white">
                  機構級價值篩選器
                </h1>
                <p className="max-w-2xl text-[14px] leading-7 text-muted-foreground">
                  概覽與篩選現在整合在同一個工作區，先看市場掃描摘要，再直接調整條件篩出高安全邊際標的。
                </p>
              </div>

              <div className="flex flex-col gap-3 text-sm text-muted-foreground sm:flex-row sm:items-center sm:justify-between">
                <div>
                  最新快照更新於 {formatUpdatedAt(data.meta.updated_at)}
                </div>
                <div className="flex flex-wrap items-center gap-3">
                  <span className="rounded-full bg-white px-3 py-1 text-[#191c1e] shadow-sm ring-1 ring-black/5 dark:bg-card dark:text-foreground dark:ring-white/10">
                    掃描 {formatCompactNumber(data.meta.total_stocks_scanned)} 檔
                  </span>
                  <span className="rounded-full bg-white px-3 py-1 text-[#191c1e] shadow-sm ring-1 ring-black/5 dark:bg-card dark:text-foreground dark:ring-white/10">
                    合格 {formatInteger(data.meta.total_qualified)} 檔
                  </span>
                </div>
              </div>

              <div className="grid gap-3 sm:grid-cols-3">
                <div className="rounded-2xl border border-black/5 bg-white px-4 py-4 shadow-xs dark:border-white/10 dark:bg-card">
                  <div className="text-[11px] font-semibold tracking-[0.14em] text-muted-foreground uppercase">
                    掃描總量
                  </div>
                  <div className="mt-3 font-heading text-[28px] font-extrabold tracking-[-0.03em] text-foreground">
                    {formatCompactNumber(data.meta.total_stocks_scanned)}
                  </div>
                </div>
                <div className="rounded-2xl border border-black/5 bg-white px-4 py-4 shadow-xs dark:border-white/10 dark:bg-card">
                  <div className="text-[11px] font-semibold tracking-[0.14em] text-muted-foreground uppercase">
                    合格標的
                  </div>
                  <div className="mt-3 font-heading text-[28px] font-extrabold tracking-[-0.03em] text-foreground">
                    {formatInteger(data.meta.total_qualified)}
                  </div>
                </div>
                <div className="rounded-2xl border border-black/5 bg-white px-4 py-4 shadow-xs dark:border-white/10 dark:bg-card">
                  <div className="text-[11px] font-semibold tracking-[0.14em] text-muted-foreground uppercase">
                    平均安全邊際
                  </div>
                  <div className="mt-3 font-heading text-[28px] font-extrabold tracking-[-0.03em] text-positive">
                    {data.market_confidence.avg_margin_of_safety.toFixed(2)}%
                  </div>
                </div>
              </div>
            </div>

            <FilterBar
              className="h-full border border-black/5 bg-[#f6f1e8]/90 shadow-none dark:border-white/10 dark:bg-[#141b24]"
              searchTerm={searchTerm}
              sectors={sectors}
              selectedSector={selectedSector}
              marginOfSafety={minimumMarginOfSafety}
              isApplying={isApplying}
              onSearchTermChange={setSearchTerm}
              onSectorChange={setSelectedSector}
              onMarginChange={setMinimumMarginOfSafety}
              onApply={handleApply}
            />
          </div>
        </div>

        <ResultsTable
          stocks={paginatedStocks}
          sortKey={sortKey}
          sortDirection={sortDirection}
          featuredStock={featuredStock}
          selectedTicker={selectedStock?.ticker}
          onSortChange={handleSortChange}
          onOpenFeaturedStock={() => {
            if (featuredStock) {
              setSelectedStock(featuredStock)
            }
          }}
          onSelectStock={setSelectedStock}
        />

        <Pagination
          currentPage={currentPageSafe}
          totalPages={totalPages}
          pageSize={pageSize}
          filteredCount={sortedStocks.length}
          startIndex={startIndex}
          endIndex={endIndex}
          onPageChange={setCurrentPage}
          onPageSizeChange={(value) => {
            setPageSize(value)
            setCurrentPage(1)
          }}
        />

        <div className="grid gap-4 lg:grid-cols-[minmax(0,0.92fr)_minmax(0,1.08fr)]">
          <MarketConfidence data={data.market_confidence} />
          <AlphaInsight data={data.alpha_insight} />
        </div>
      </section>

      <SlideOverPanel
        open={selectedStock !== null}
        stock={selectedStock}
        averageFcfYield={data.market_confidence.avg_fcf_yield}
        onOpenChange={(open) => {
          if (!open) {
            setSelectedStock(null)
          }
        }}
      />
    </>
  )
}

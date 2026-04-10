"use client"

import { ArrowDown, ArrowUp, ArrowUpDown } from "lucide-react"

import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import type { SortableStockKey, StockRecord } from "@/lib/types"
import {
  cn,
  formatPercent,
  formatTablePrice,
  getRiskTagTone,
  getStockDisplayName,
} from "@/lib/utils"

interface ResultsTableProps {
  stocks: StockRecord[]
  sortKey: SortableStockKey
  sortDirection: "asc" | "desc"
  featuredStock?: StockRecord | null
  selectedTicker?: string
  onSortChange: (key: SortableStockKey) => void
  onOpenFeaturedStock?: () => void
  onSelectStock: (stock: StockRecord) => void
}

const columns: Array<{
  key: SortableStockKey | "risk_tags"
  label: string
  align?: "left" | "center"
  sortable: boolean
  width: string
}> = [
  { key: "ticker", label: "股票代碼", sortable: true, width: "14%" },
  { key: "name", label: "公司名稱", sortable: true, width: "14%" },
  { key: "close_price", label: "當前股價", sortable: true, width: "12%" },
  { key: "ncav_per_share", label: "NCAV (每股)", sortable: true, width: "12%" },
  { key: "fcf_yield", label: "自由現金流收益率", sortable: true, width: "13%" },
  { key: "normalized_value", label: "常態化價值", sortable: true, width: "12%" },
  { key: "margin_of_safety", label: "安全邊際", sortable: true, width: "14%", align: "center" },
  { key: "risk_tags", label: "風險標籤", sortable: false, width: "19%" },
]

export function ResultsTable({
  stocks,
  sortKey,
  sortDirection,
  featuredStock,
  selectedTicker,
  onSortChange,
  onOpenFeaturedStock,
  onSelectStock,
}: ResultsTableProps) {
  function renderSortIcon(key: SortableStockKey) {
    if (sortKey !== key) {
      return <ArrowUpDown className="size-3.5 text-muted-foreground" />
    }

    return sortDirection === "asc" ? (
      <ArrowUp className="size-3.5 text-foreground" />
    ) : (
      <ArrowDown className="size-3.5 text-foreground" />
    )
  }

  return (
    <div className="overflow-hidden rounded-xl bg-card shadow-sm ring-1 ring-black/5 dark:ring-white/10">
      <Table>
        <colgroup>
          {columns.map((column) => (
            <col key={column.key} style={{ width: column.width }} />
          ))}
        </colgroup>
        <TableHeader>
          <TableRow className="h-[62px] border-b border-black/5 bg-white hover:bg-white dark:border-white/10 dark:bg-card dark:hover:bg-card">
            {columns.map((column) => (
              <TableHead
                key={column.key}
                className={cn(
                  "px-4 text-[11px] font-semibold tracking-[0.14em] text-[#45464d] uppercase dark:text-muted-foreground",
                  column.align === "center" && "text-center"
                )}
              >
                {column.sortable ? (
                  <button
                    type="button"
                    onClick={() => onSortChange(column.key as SortableStockKey)}
                    className={cn(
                      "inline-flex items-center gap-1.5 transition hover:text-foreground",
                      column.align === "center" && "justify-center"
                    )}
                  >
                    <span>{column.label}</span>
                    {renderSortIcon(column.key as SortableStockKey)}
                  </button>
                ) : (
                  column.label
                )}
              </TableHead>
            ))}
          </TableRow>
        </TableHeader>
        <TableBody>
          {stocks.length === 0 ? (
            <TableRow className="hover:bg-transparent">
              <TableCell colSpan={8} className="px-4 py-10">
                <div className="flex flex-col items-center gap-3 text-center">
                  <div className="text-sm text-muted-foreground">
                    沒有符合目前篩選條件的股票。
                  </div>
                  {featuredStock && onOpenFeaturedStock ? (
                    <>
                      <div className="max-w-md text-sm text-muted-foreground">
                        目前仍可直接開啟 featured pilot，檢查完整財務報表、月營收與估值明細。
                      </div>
                      <Button
                        type="button"
                        onClick={onOpenFeaturedStock}
                        className="bg-[#191c1e] text-white hover:bg-[#2b3134] dark:bg-white dark:text-[#10161f] dark:hover:bg-white/90"
                      >
                        查看 {featuredStock.stock_id} 財報明細
                      </Button>
                    </>
                  ) : null}
                </div>
              </TableCell>
            </TableRow>
          ) : (
            stocks.map((stock) => (
              <TableRow
                key={stock.ticker}
                onClick={() => onSelectStock(stock)}
                className={cn(
                  "cursor-pointer border-b border-black/5 bg-white transition hover:bg-[#f8fbfd] dark:border-white/10 dark:bg-card/70 dark:hover:bg-card",
                  selectedTicker === stock.ticker && "bg-[#f5f8fc] dark:bg-card"
                )}
              >
                <TableCell className="px-4 py-4 font-semibold text-foreground">
                  {stock.ticker}
                </TableCell>
                <TableCell className="px-4 py-4 text-[14px] text-foreground">
                  {getStockDisplayName(stock.name)}
                </TableCell>
                <TableCell className="px-4 py-4 text-[14px] text-foreground">
                  {formatTablePrice(stock.close_price)}
                </TableCell>
                <TableCell
                  className={cn(
                    "px-4 py-4 text-[14px]",
                    stock.ncav_per_share > stock.close_price
                      ? "text-positive"
                      : "text-foreground"
                  )}
                >
                  {formatTablePrice(stock.ncav_per_share)}
                </TableCell>
                <TableCell
                  className={cn(
                    "px-4 py-4 text-[14px]",
                    stock.fcf_yield >= 8 ? "text-positive" : "text-foreground"
                  )}
                >
                  {formatPercent(stock.fcf_yield)}
                </TableCell>
                <TableCell className="px-4 py-4 text-[14px] text-foreground">
                  {formatTablePrice(stock.normalized_value)}
                </TableCell>
                <TableCell className="px-4 py-4 text-center">
                  {stock.margin_of_safety >= 15 ? (
                    <div className="flex flex-col items-center gap-1">
                      <span className="inline-flex rounded-full bg-positive px-3 py-1 text-[12px] font-semibold text-white">
                        {stock.margin_of_safety_label}
                      </span>
                      {stock.is_contrarian ? (
                        <span className="rounded-md bg-[#ffe0b2] px-2 py-0.5 text-[10px] font-semibold tracking-[0.12em] text-[#8a3f00] uppercase">
                          逆向機會
                        </span>
                      ) : null}
                    </div>
                  ) : (
                    <span className="text-[14px] text-muted-foreground">
                      {formatPercent(stock.margin_of_safety)}
                    </span>
                  )}
                </TableCell>
                <TableCell className="px-4 py-4 whitespace-normal">
                  <div className="flex flex-wrap gap-1.5">
                    {stock.risk_tags.map((tag) => {
                      const tone = getRiskTagTone(tag)
                      return (
                        <Badge
                          key={`${stock.ticker}-${tag}`}
                          className={cn(
                            "rounded-[4px] border-0 px-2 py-1 text-[11px] font-medium",
                            tone === "neutral" && "bg-neutral-tag text-[#191c1e] dark:text-foreground",
                            tone === "warning" &&
                              "bg-[var(--color-warning-tag)] text-[var(--color-warning-foreground)]",
                            tone === "verified" && "bg-emphasis text-white dark:text-[#10161f]"
                          )}
                        >
                          {tag}
                        </Badge>
                      )
                    })}
                  </div>
                </TableCell>
              </TableRow>
            ))
          )}
        </TableBody>
      </Table>
    </div>
  )
}

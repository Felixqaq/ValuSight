"use client"

import { X } from "lucide-react"

import { DetailFooter } from "@/components/detail/detail-footer"
import { HealthChecklist } from "@/components/detail/health-checklist"
import { PriceChart } from "@/components/detail/price-chart"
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

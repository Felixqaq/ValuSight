import type { StockRecord } from "@/lib/types"
import { cn, formatPercent, formatPrice } from "@/lib/utils"

interface ValuationSummaryProps {
  stock: StockRecord
  averageFcfYield: number
}

export function ValuationSummary({
  stock,
  averageFcfYield,
}: ValuationSummaryProps) {
  const ncavGap = ((stock.ncav_per_share - stock.close_price) / stock.close_price) * 100
  const normalizedUpside =
    ((stock.normalized_value - stock.close_price) / stock.close_price) * 100
  const fcfDelta = stock.fcf_yield - averageFcfYield

  const cards = [
    {
      label: "NCAV",
      value: formatPrice(stock.ncav_per_share, stock.currency, 0),
      note: `(${formatPercent(ncavGap, 1, { signed: true })} 價差)`,
      tone: ncavGap >= 0 ? "positive" : "negative",
      highlighted: false,
    },
    {
      label: "自由現金流收益率",
      value: formatPercent(stock.fcf_yield, 2),
      note: `(${formatPercent(fcfDelta, 1, { signed: true })} 機構${fcfDelta >= 0 ? "溢價" : "折價"})`,
      tone: fcfDelta >= 0 ? "positive" : "negative",
      highlighted: false,
    },
    {
      label: "常態化價值",
      value: formatPrice(stock.normalized_value, stock.currency, 0),
      note: `(${formatPercent(normalizedUpside, 1, { signed: true })} 潛在上漲空間)`,
      tone: normalizedUpside >= 0 ? "positive" : "negative",
      highlighted: true,
    },
  ] as const

  return (
    <section className="space-y-4">
      <div className="text-[11px] font-semibold tracking-[0.18em] text-[#45464d] uppercase dark:text-slate-300">
        估值摘要
      </div>

      <div className="grid gap-4 md:grid-cols-3">
        {cards.map((card) => (
          <div
            key={card.label}
            className={cn(
              "rounded-lg bg-card p-5 shadow-sm ring-1 ring-black/5 dark:ring-white/10",
              card.highlighted && "ring-2 ring-[#191c1e] dark:ring-white"
            )}
          >
            <div className="text-[10px] font-semibold tracking-[0.16em] text-[#45464d] uppercase dark:text-slate-400">
              {card.label}
            </div>
            <div className="mt-4 font-heading text-[20px] font-bold text-[#191c1e] dark:text-white">
              {card.value}
            </div>
            <div
              className={cn(
                "mt-4 text-[10px] font-semibold",
                card.tone === "positive" ? "text-positive" : "text-negative"
              )}
            >
              {card.note}
            </div>
          </div>
        ))}
      </div>

      <div className="flex items-center justify-between rounded-lg border border-black/5 bg-white/70 px-4 py-3 text-sm dark:border-white/10 dark:bg-card/60">
        <span className="text-muted-foreground">目前交易價格</span>
        <span className="font-heading text-[20px] font-bold text-[#191c1e] dark:text-white">
          {formatPrice(stock.close_price, stock.currency)}
        </span>
      </div>
    </section>
  )
}

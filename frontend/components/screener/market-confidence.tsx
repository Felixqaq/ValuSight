import { Sparkles } from "lucide-react"

import type { MarketConfidence as MarketConfidenceData } from "@/lib/types"
import { formatInteger, formatPercent } from "@/lib/utils"

interface MarketConfidenceProps {
  data: MarketConfidenceData
}

export function MarketConfidence({ data }: MarketConfidenceProps) {
  return (
    <section className="rounded-xl bg-card p-6 shadow-sm ring-1 ring-black/5 dark:ring-white/10">
      <div className="mb-6 flex items-center gap-2">
        <Sparkles className="size-4 text-[#1d4ed8] dark:text-[#7fb0ff]" />
        <h2 className="font-heading text-[20px] font-bold tracking-[-0.02em]">
          市場信心指標
        </h2>
      </div>

      <div className="space-y-4">
        <div className="flex items-center justify-between border-b border-black/5 pb-4">
          <span className="text-sm text-muted-foreground">篩選結果平均估值餘裕</span>
          <span className="font-heading text-[20px] font-bold text-positive">
            {formatPercent(data.avg_margin_of_safety)}
          </span>
        </div>
        <div className="flex items-center justify-between border-b border-black/5 pb-4">
          <span className="text-sm text-muted-foreground">深度價值信號總數</span>
          <span className="font-heading text-[20px] font-bold text-[#1d4ed8] dark:text-[#7fb0ff]">
            {formatInteger(data.deep_value_signal_count)}
          </span>
        </div>
        <div className="flex items-center justify-between">
          <span className="text-sm text-muted-foreground">平均自由現金流收益率</span>
          <span className="font-heading text-[20px] font-bold text-foreground">
            {formatPercent(data.avg_fcf_yield)}
          </span>
        </div>
      </div>
    </section>
  )
}

import { getScreenerData } from "@/lib/data"
import {
  formatCompactNumber,
  formatPercent,
  formatUpdatedAt,
} from "@/lib/utils"

export const dynamic = "force-static"

export default async function OverviewPage() {
  const data = await getScreenerData()

  return (
    <section className="space-y-6">
      <div className="space-y-2">
        <h1 className="font-heading text-3xl font-extrabold tracking-[-0.03em]">
          市場概覽
        </h1>
        <p className="max-w-2xl text-sm text-muted-foreground">
          最新掃描時間 {formatUpdatedAt(data.meta.updated_at)}，目前儀表板使用
          `data.json` 靜態快照作為前端資料來源。
        </p>
      </div>

      <div className="grid gap-4 md:grid-cols-3">
        <div className="rounded-xl bg-card p-6 shadow-sm ring-1 ring-black/5">
          <div className="text-xs font-semibold tracking-[0.16em] text-muted-foreground uppercase">
            掃描總量
          </div>
          <div className="mt-4 font-heading text-[30px] font-extrabold tracking-[-0.03em]">
            {formatCompactNumber(data.meta.total_stocks_scanned)}
          </div>
        </div>
        <div className="rounded-xl bg-card p-6 shadow-sm ring-1 ring-black/5">
          <div className="text-xs font-semibold tracking-[0.16em] text-muted-foreground uppercase">
            合格標的
          </div>
          <div className="mt-4 font-heading text-[30px] font-extrabold tracking-[-0.03em]">
            {data.meta.total_qualified}
          </div>
        </div>
        <div className="rounded-xl bg-card p-6 shadow-sm ring-1 ring-black/5">
          <div className="text-xs font-semibold tracking-[0.16em] text-muted-foreground uppercase">
            平均安全邊際
          </div>
          <div className="mt-4 font-heading text-[30px] font-extrabold tracking-[-0.03em] text-positive">
            {formatPercent(data.market_confidence.avg_margin_of_safety)}
          </div>
        </div>
      </div>
    </section>
  )
}

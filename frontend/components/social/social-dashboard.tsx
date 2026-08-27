import { Flame, Radio } from "lucide-react"

import { CompanyVerdictCard } from "@/components/social/company-verdict-card"
import { ProductTrendList } from "@/components/social/product-trend-list"
import type { SocialData } from "@/lib/social-types"
import { getSourceLabel } from "@/lib/social-utils"
import { formatInteger, formatUpdatedAt } from "@/lib/utils"

interface SocialDashboardProps {
  data: SocialData | null
}

function StatCard({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-2xl border border-black/5 bg-white px-4 py-4 shadow-xs dark:border-white/10 dark:bg-card">
      <div className="text-[11px] font-semibold tracking-[0.14em] text-muted-foreground uppercase">
        {label}
      </div>
      <div className="mt-3 font-heading text-[28px] font-extrabold tracking-[-0.03em] text-foreground">
        {value}
      </div>
    </div>
  )
}

function EmptyState() {
  return (
    <section className="space-y-6">
      <div className="space-y-2">
        <h1 className="font-heading text-3xl font-extrabold tracking-[-0.03em]">社群熱度</h1>
        <p className="max-w-2xl text-sm text-muted-foreground">
          追蹤社群正在討論與使用哪些產品，找出當下爆紅的品項，再回推背後公司是否值得買進。
        </p>
      </div>

      <div className="rounded-xl bg-card p-6 shadow-sm ring-1 ring-black/5 dark:ring-white/10">
        <div className="text-sm leading-7 text-muted-foreground">
          尚未產生社群快照。請先在 backend 執行{" "}
          <code className="rounded bg-muted px-1.5 py-0.5 font-mono text-[13px]">
            uv run python -m src.social_main
          </code>
          ，再把 <code className="rounded bg-muted px-1.5 py-0.5 font-mono text-[13px]">
            output/social.json
          </code>{" "}
          複製到 <code className="rounded bg-muted px-1.5 py-0.5 font-mono text-[13px]">
            frontend/public/social.json
          </code>
          。
        </div>
      </div>
    </section>
  )
}

export function SocialDashboard({ data }: SocialDashboardProps) {
  if (!data || data.trends.length === 0) {
    return <EmptyState />
  }

  const { meta, summary, trends, companies } = data

  return (
    <section className="space-y-8">
      <div className="flex flex-col gap-6 rounded-xl border border-white/70 bg-white/70 p-6 shadow-sm backdrop-blur-sm dark:border-white/10 dark:bg-card/75">
        <div className="space-y-2">
          <div className="flex items-center gap-2 text-[12px] font-semibold tracking-[0.16em] text-muted-foreground uppercase">
            <Radio className="size-4" strokeWidth={1.9} />
            Community Product Radar
          </div>
          <h1 className="font-heading text-[30px] font-extrabold tracking-[-0.04em] text-[#191c1e] dark:text-white">
            社群熱度與公司評價
          </h1>
          <p className="max-w-3xl text-[14px] leading-7 text-muted-foreground">
            資料只取自社群討論（Hacker News、Reddit、PTT），新聞連結與媒體標題一律排除。先看社群在用什麼、什麼正在爆紅，再看背後公司當下的估值結論。
          </p>
        </div>

        <p className="max-w-3xl rounded-xl bg-muted/60 px-4 py-3 text-[14px] leading-7 text-foreground">
          {summary.headline}
        </p>

        <div className="flex flex-col gap-3 text-sm text-muted-foreground sm:flex-row sm:items-center sm:justify-between">
          <div>快照更新於 {formatUpdatedAt(meta.generated_at)}</div>
          <div className="flex flex-wrap items-center gap-3">
            <span className="rounded-full bg-white px-3 py-1 text-[#191c1e] shadow-sm ring-1 ring-black/5 dark:bg-card dark:text-foreground dark:ring-white/10">
              近 {meta.hot_window_days} 天為爆紅視窗
            </span>
            <span className="rounded-full bg-white px-3 py-1 text-[#191c1e] shadow-sm ring-1 ring-black/5 dark:bg-card dark:text-foreground dark:ring-white/10">
              已排除 {formatInteger(meta.news_posts_excluded)} 則新聞
            </span>
          </div>
        </div>

        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <StatCard label="社群貼文" value={formatInteger(meta.posts_used)} />
          <StatCard label="追蹤產品" value={formatInteger(summary.tracked_products)} />
          <StatCard label="爆紅產品" value={formatInteger(summary.breakout_products)} />
          <StatCard label="可布局公司" value={formatInteger(summary.buy_candidates)} />
        </div>

        <div className="text-[13px] text-muted-foreground">
          資料來源：
          {meta.sources
            .map((source) => `${getSourceLabel(source)}（${formatInteger(meta.per_source[source] ?? 0)} 則）`)
            .join("、")}
        </div>
      </div>

      <div className="space-y-3">
        <div className="flex items-center gap-2">
          <Flame className="size-4 text-[#1d4ed8] dark:text-[#7fb0ff]" strokeWidth={1.9} />
          <h2 className="font-heading text-[20px] font-bold tracking-[-0.02em]">
            社群產品熱度排行
          </h2>
        </div>
        <ProductTrendList trends={trends} />
      </div>

      {companies.length > 0 ? (
        <div className="space-y-3">
          <div className="flex items-center gap-2">
            <Flame className="size-4 text-[#1d4ed8] dark:text-[#7fb0ff]" strokeWidth={1.9} />
            <h2 className="font-heading text-[20px] font-bold tracking-[-0.02em]">
              背後公司值不值得買進
            </h2>
          </div>
          <p className="text-[13px] leading-6 text-muted-foreground">
            評分依據估值（本益比、自由現金流收益率）、成長性、獲利品質與股價位階；分數 ≥ 4 為「值得買進」，1~3 為「可分批布局」，≤ -2 為「偏貴」。此為規則化參考，不構成投資建議。
          </p>
          <div className="space-y-3">
            {companies.map((company) => (
              <CompanyVerdictCard key={`${company.company}-${company.ticker ?? "private"}`} company={company} />
            ))}
          </div>
        </div>
      ) : null}
    </section>
  )
}

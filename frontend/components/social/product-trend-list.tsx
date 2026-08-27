import { ExternalLink, Flame, MessageSquare, TrendingUp } from "lucide-react"

import type { ProductTrend } from "@/lib/social-types"
import { formatMomentum, formatTickerLabel, getSourceLabel } from "@/lib/social-utils"
import { formatInteger } from "@/lib/utils"

interface ProductTrendListProps {
  trends: ProductTrend[]
}

function BuzzMeter({ score }: { score: number }) {
  return (
    <div className="min-w-[120px] space-y-1">
      <div className="flex items-baseline justify-between gap-2">
        <span className="text-[11px] font-semibold tracking-[0.14em] text-muted-foreground uppercase">
          Buzz
        </span>
        <span className="font-heading text-[20px] font-bold tracking-[-0.02em] text-foreground">
          {score.toFixed(1)}
        </span>
      </div>
      <div className="h-1.5 w-full overflow-hidden rounded-full bg-muted">
        <div
          className="h-full rounded-full bg-[#1d4ed8] dark:bg-[#7fb0ff]"
          style={{ width: `${Math.max(2, Math.min(100, score))}%` }}
        />
      </div>
    </div>
  )
}

export function ProductTrendList({ trends }: ProductTrendListProps) {
  return (
    <ol className="space-y-3">
      {trends.map((trend, index) => (
        <li
          key={trend.product_id}
          className="rounded-xl bg-card p-5 shadow-sm ring-1 ring-black/5 dark:ring-white/10"
        >
          <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
            <div className="min-w-0 space-y-2">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-heading text-[13px] font-bold text-muted-foreground">
                  #{index + 1}
                </span>
                <h3 className="font-heading text-[18px] font-bold tracking-[-0.02em] text-foreground">
                  {trend.product}
                </h3>
                {trend.is_breakout ? (
                  <span className="inline-flex items-center gap-1 rounded-full bg-rose-50 px-2 py-0.5 text-[11px] font-semibold text-rose-700 ring-1 ring-rose-600/20 dark:bg-rose-500/10 dark:text-rose-300 dark:ring-rose-400/20">
                    <Flame className="size-3" strokeWidth={2} />
                    爆紅中
                  </span>
                ) : null}
              </div>

              <div className="text-sm text-muted-foreground">
                {trend.category} · {trend.company}（{formatTickerLabel(trend.ticker, trend.exchange)}）
              </div>

              <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-[13px] text-muted-foreground">
                <span className="inline-flex items-center gap-1">
                  <MessageSquare className="size-3.5" strokeWidth={1.9} />
                  {formatInteger(trend.mentions)} 則討論（近期 {formatInteger(trend.hot_mentions)}）
                </span>
                <span className="inline-flex items-center gap-1">
                  <TrendingUp className="size-3.5" strokeWidth={1.9} />
                  討論加速 {formatMomentum(trend.momentum)}
                </span>
                <span>{trend.sources.map(getSourceLabel).join(" / ")}</span>
              </div>

              <div className="flex flex-wrap gap-1.5">
                {trend.communities.slice(0, 6).map((community) => (
                  <span
                    key={community}
                    className="rounded-full bg-muted px-2 py-0.5 text-[11px] text-muted-foreground"
                  >
                    {community}
                  </span>
                ))}
              </div>

              {trend.sample_posts.length > 0 ? (
                <ul className="space-y-1 pt-1">
                  {trend.sample_posts.map((post) => (
                    <li key={post.permalink} className="text-[13px] leading-6">
                      <a
                        href={post.permalink}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-start gap-1 text-muted-foreground underline-offset-4 hover:text-foreground hover:underline"
                      >
                        <ExternalLink className="mt-1 size-3 shrink-0" strokeWidth={1.9} />
                        <span className="line-clamp-1">
                          {post.community}｜{post.title}
                        </span>
                      </a>
                    </li>
                  ))}
                </ul>
              ) : null}

              {trend.tw_supply_chain.length > 0 ? (
                <div className="pt-1 text-[13px] text-muted-foreground">
                  台股受惠鏈：
                  {trend.tw_supply_chain.map((link, linkIndex) => (
                    <span key={link.stock_id}>
                      {linkIndex > 0 ? "、" : " "}
                      {link.stock_id} {link.name}
                      {link.role ? `（${link.role}）` : ""}
                    </span>
                  ))}
                </div>
              ) : null}
            </div>

            <BuzzMeter score={trend.buzz_score} />
          </div>
        </li>
      ))}
    </ol>
  )
}

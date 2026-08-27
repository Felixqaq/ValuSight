import { CircleCheck, Factory, ShieldAlert } from "lucide-react"

import type { CompanyVerdict } from "@/lib/social-types"
import { formatMetric, formatTickerLabel, getVerdictToneClass } from "@/lib/social-utils"
import { formatInteger } from "@/lib/utils"

interface CompanyVerdictCardProps {
  company: CompanyVerdict
}

function MetricCell({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg bg-muted/60 px-3 py-2">
      <div className="text-[11px] font-semibold tracking-[0.12em] text-muted-foreground uppercase">
        {label}
      </div>
      <div className="mt-1 font-heading text-[15px] font-bold text-foreground">{value}</div>
    </div>
  )
}

export function CompanyVerdictCard({ company }: CompanyVerdictCardProps) {
  const fundamentals = company.fundamentals

  return (
    <article className="rounded-xl bg-card p-5 shadow-sm ring-1 ring-black/5 dark:ring-white/10">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0 space-y-1">
          <h3 className="font-heading text-[18px] font-bold tracking-[-0.02em] text-foreground">
            {company.company}
          </h3>
          <div className="text-sm text-muted-foreground">
            {formatTickerLabel(company.ticker, company.exchange)} · 熱度{" "}
            {company.buzz_score.toFixed(1)} · {formatInteger(company.mentions)} 則討論
          </div>
          <div className="text-[13px] text-muted-foreground">
            熱門產品：{company.products.map((product) => product.product).join("、")}
          </div>
        </div>

        <div className="flex shrink-0 flex-col items-start gap-1 sm:items-end">
          <span
            className={`inline-flex items-center rounded-full px-3 py-1 text-[13px] font-semibold ring-1 ${getVerdictToneClass(
              company.verdict_tone
            )}`}
          >
            {company.verdict}
          </span>
          {company.score !== null ? (
            <span className="text-[12px] text-muted-foreground">評分 {company.score}</span>
          ) : null}
        </div>
      </div>

      {fundamentals ? (
        <div className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-5">
          <MetricCell
            label="本益比"
            value={formatMetric(fundamentals.forward_pe ?? fundamentals.trailing_pe, "x")}
          />
          <MetricCell label="FCF 收益率" value={formatMetric(fundamentals.fcf_yield, "%")} />
          <MetricCell label="營收年增" value={formatMetric(fundamentals.revenue_growth, "%")} />
          <MetricCell label="淨利率" value={formatMetric(fundamentals.profit_margin, "%")} />
          <MetricCell
            label="距 52 週高"
            value={formatMetric(fundamentals.pct_from_52w_high, "%")}
          />
        </div>
      ) : null}

      {company.reasons.length > 0 ? (
        <ul className="mt-4 space-y-1.5">
          {company.reasons.map((reason) => (
            <li key={reason} className="flex items-start gap-2 text-[13px] leading-6 text-foreground">
              <CircleCheck className="mt-1 size-3.5 shrink-0 text-emerald-600 dark:text-emerald-400" strokeWidth={1.9} />
              <span>{reason}</span>
            </li>
          ))}
        </ul>
      ) : null}

      {company.risks.length > 0 ? (
        <ul className="mt-2 space-y-1.5">
          {company.risks.map((risk) => (
            <li key={risk} className="flex items-start gap-2 text-[13px] leading-6 text-muted-foreground">
              <ShieldAlert className="mt-1 size-3.5 shrink-0 text-rose-600 dark:text-rose-400" strokeWidth={1.9} />
              <span>{risk}</span>
            </li>
          ))}
        </ul>
      ) : null}

      {company.tw_supply_chain.length > 0 ? (
        <div className="mt-4 border-t border-black/5 pt-3 dark:border-white/10">
          <div className="flex items-center gap-1.5 text-[11px] font-semibold tracking-[0.12em] text-muted-foreground uppercase">
            <Factory className="size-3.5" strokeWidth={1.9} />
            台股受惠鏈
          </div>
          <div className="mt-2 flex flex-wrap gap-1.5">
            {company.tw_supply_chain.map((link) => (
              <span
                key={link.stock_id}
                className={`rounded-full px-2.5 py-1 text-[12px] ring-1 ${
                  link.screener_qualified
                    ? "bg-emerald-50 text-emerald-700 ring-emerald-600/20 dark:bg-emerald-500/10 dark:text-emerald-300 dark:ring-emerald-400/20"
                    : "bg-muted text-muted-foreground ring-black/5 dark:ring-white/10"
                }`}
              >
                {link.stock_id} {link.name}
                {link.role ? `｜${link.role}` : ""}
                {link.screener_qualified
                  ? `｜篩選通過${
                      link.margin_of_safety !== null && link.margin_of_safety !== undefined
                        ? ` 安全邊際 ${link.margin_of_safety.toFixed(1)}%`
                        : ""
                    }`
                  : ""}
              </span>
            ))}
          </div>
        </div>
      ) : null}
    </article>
  )
}

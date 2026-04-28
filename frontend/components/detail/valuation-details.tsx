import type { ValuationDetails as ValuationDetailsData } from "@/lib/types"
import { formatNumber, formatPrice } from "@/lib/utils"

interface ValuationDetailsProps {
  data: ValuationDetailsData
  currency: string
}

function formatMaybeNumber(value: number | null, digits = 2) {
  if (value === null) {
    return "N/A"
  }

  return formatNumber(value, digits)
}

function formatMaybePercent(value: number | null, digits = 2) {
  if (value === null) {
    return "N/A"
  }

  const prefix = value > 0 ? "+" : ""
  return `${prefix}${formatNumber(value, digits)}%`
}

function formatMaybePrice(value: number | null, currency: string, digits = 2) {
  if (value === null) {
    return "N/A"
  }

  return formatPrice(value, currency, digits)
}

export function ValuationDetails({
  data,
  currency,
}: ValuationDetailsProps) {
  const normalizedRows = [
    {
      label: "最近年化 EPS",
      value: formatMaybeNumber(data.latest_annualized_eps),
      note: "資料源可用的最新 EPS（eps_year_1）",
    },
    {
      label: "常態化 EPS",
      value: formatMaybeNumber(data.normalized_eps),
      note: "若歷史 EPS 缺值，直接退回採用 eps_year_1",
    },
    {
      label: "防禦性 PE",
      value: data.defensive_pe_ratio === null ? "N/A" : `${formatNumber(data.defensive_pe_ratio, 1)}x`,
      note: "目前模型固定使用 10x",
    },
    {
      label: "常態化價值",
      value: formatMaybePrice(data.normalized_value, currency, 0),
      note: formatMaybePercent(data.normalized_discount, 1),
    },
  ]

  const ncavRows = [
    {
      label: "流動資產",
      value: formatMaybeNumber(data.current_assets, 0),
    },
    {
      label: "總負債",
      value: formatMaybeNumber(data.total_liabilities, 0),
    },
    {
      label: "流通在外股數",
      value: formatMaybeNumber(data.shares_outstanding, 0),
    },
    {
      label: "NCAV 每股",
      value: formatMaybePrice(data.ncav_per_share, currency, 2),
    },
  ]

  return (
    <section className="space-y-5">
      <div className="space-y-2">
        <h2 className="font-heading text-[24px] font-extrabold tracking-[-0.03em]">
          估值計算明細
        </h2>
        <p className="text-[14px] leading-7 text-muted-foreground">
          常態化價值目前依照 backend 模型計算：
          <span className="font-semibold text-[#191c1e] dark:text-white"> {data.normalized_formula}</span>
          。若官方資料只有最新年化 EPS，常態化 EPS 會直接採用 `eps_year_1`。
        </p>
      </div>

      <div className="rounded-xl bg-card p-5 shadow-sm ring-1 ring-black/5 dark:ring-white/10">
        <div className="text-[11px] font-semibold tracking-[0.18em] text-muted-foreground uppercase">
          常態化價值公式
        </div>
        <div className="mt-3 rounded-lg border border-black/5 bg-white/70 px-4 py-3 text-[14px] font-semibold text-[#191c1e] dark:border-white/10 dark:bg-card/60 dark:text-white">
          {data.normalized_eps_formula}
        </div>

        <div className="mt-4 grid gap-3 md:grid-cols-2">
          {normalizedRows.map((row) => (
            <div
              key={row.label}
              className="rounded-lg border border-black/5 bg-white px-4 py-4 dark:border-white/10 dark:bg-card/60"
            >
              <div className="text-[11px] font-semibold tracking-[0.16em] text-muted-foreground uppercase">
                {row.label}
              </div>
              <div className="mt-2 font-heading text-[22px] font-bold text-[#191c1e] dark:text-white">
                {row.value}
              </div>
              <div className="mt-2 text-[12px] text-muted-foreground">{row.note}</div>
            </div>
          ))}
        </div>
      </div>

      <div className="rounded-xl bg-card p-5 shadow-sm ring-1 ring-black/5 dark:ring-white/10">
        <div className="text-[11px] font-semibold tracking-[0.18em] text-muted-foreground uppercase">
          NCAV 計算式
        </div>
        <div className="mt-3 rounded-lg border border-black/5 bg-white/70 px-4 py-3 text-[14px] font-semibold text-[#191c1e] dark:border-white/10 dark:bg-card/60 dark:text-white">
          {data.ncav_formula}
        </div>

        <div className="mt-4 grid gap-3 md:grid-cols-2">
          {ncavRows.map((row) => (
            <div
              key={row.label}
              className="rounded-lg border border-black/5 bg-white px-4 py-4 dark:border-white/10 dark:bg-card/60"
            >
              <div className="text-[11px] font-semibold tracking-[0.16em] text-muted-foreground uppercase">
                {row.label}
              </div>
              <div className="mt-2 font-heading text-[20px] font-bold text-[#191c1e] dark:text-white">
                {row.value}
              </div>
            </div>
          ))}
        </div>
      </div>
    </section>
  )
}

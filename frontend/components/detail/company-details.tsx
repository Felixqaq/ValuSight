import type { CompanyDetails as CompanyDetailsData } from "@/lib/types"
import { formatCompactNumber, formatNumber, formatPrice } from "@/lib/utils"

interface CompanyDetailsProps {
  data: CompanyDetailsData
}

function formatMaybeText(value: string | null) {
  return value ?? "N/A"
}

function formatMaybeNumber(value: number | null, digits = 2) {
  if (value === null) {
    return "N/A"
  }

  return formatNumber(value, digits)
}

function formatMaybePrice(value: number | null) {
  if (value === null) {
    return "N/A"
  }

  return formatPrice(value)
}

function formatMaybePercent(value: number | null) {
  if (value === null) {
    return "N/A"
  }

  return `${formatNumber(value, 2)}%`
}

function formatMaybeDate(value: string | null) {
  if (!value) {
    return "N/A"
  }

  return new Intl.DateTimeFormat("zh-TW", {
    dateStyle: "medium",
  }).format(new Date(value))
}

function formatMaybeShares(value: number | null) {
  if (value === null) {
    return "N/A"
  }

  return `${formatCompactNumber(value)} 股`
}

export function CompanyDetails({ data }: CompanyDetailsProps) {
  const rows = [
    { label: "公司代號", value: data.stock_id },
    { label: "交易代碼", value: data.ticker },
    { label: "完整名稱", value: data.full_name },
    { label: "交易所", value: data.exchange },
    { label: "產業別", value: data.sector },
    { label: "最新財報日", value: formatMaybeDate(data.report_date) },
    { label: "流通在外股數", value: formatMaybeShares(data.shares_outstanding) },
    { label: "市值", value: data.market_cap_display ?? "N/A" },
    { label: "收盤價", value: formatMaybePrice(data.close_price) },
    { label: "52 週高點", value: formatMaybePrice(data.week52_high) },
    { label: "52 週低點", value: formatMaybePrice(data.week52_low) },
    { label: "本益比", value: formatMaybeNumber(data.pe_ratio) },
    { label: "股價淨值比", value: formatMaybeNumber(data.pb_ratio) },
    { label: "殖利率", value: formatMaybePercent(data.dividend_yield) },
  ]

  return (
    <section className="space-y-4">
      <h2 className="font-heading text-[24px] font-extrabold tracking-[-0.03em]">
        公司資料
      </h2>

      <div className="grid gap-3 md:grid-cols-2">
        {rows.map((row) => (
          <div
            key={row.label}
            className="rounded-lg bg-card p-4 shadow-sm ring-1 ring-black/5 dark:ring-white/10"
          >
            <div className="text-[11px] font-semibold tracking-[0.16em] text-muted-foreground uppercase">
              {row.label}
            </div>
            <div className="mt-2 text-[15px] font-semibold text-[#191c1e] dark:text-white">
              {formatMaybeText(row.value)}
            </div>
          </div>
        ))}
      </div>
    </section>
  )
}

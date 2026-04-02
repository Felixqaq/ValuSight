"use client"

import type { MonthlyRevenuePoint } from "@/lib/types"
import { formatNumber } from "@/lib/utils"

interface MonthlyRevenueProps {
  data?: MonthlyRevenuePoint[]
}

function formatRevenue(value: number | null) {
  if (value === null) {
    return "—"
  }

  return formatNumber(value, 0)
}

function formatMonth(point: MonthlyRevenuePoint) {
  if (point.revenue_year === null || point.revenue_month === null) {
    return point.date
  }

  return `${point.revenue_year}/${String(point.revenue_month).padStart(2, "0")}`
}

export function MonthlyRevenue({ data }: MonthlyRevenueProps) {
  const rows = data ?? []
  if (rows.length === 0) {
    return null
  }

  return (
    <section className="space-y-5">
      <div className="space-y-2">
        <h2 className="font-heading text-[24px] font-extrabold tracking-[-0.03em]">
          月營收
        </h2>
        <p className="text-[14px] leading-7 text-muted-foreground">
          顯示 pilot 樣本近一年的月營收資料，方便快速交叉比對。
        </p>
      </div>

      <div className="overflow-x-auto rounded-xl border border-black/5 bg-card shadow-sm">
        <table className="min-w-full border-collapse text-sm">
          <thead className="bg-muted/50">
            <tr>
              <th className="px-4 py-3 text-left font-semibold text-muted-foreground">
                月份
              </th>
              <th className="px-4 py-3 text-right font-semibold text-muted-foreground">
                營收
              </th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.date} className="border-t border-black/5">
                <td className="px-4 py-3 font-medium text-[#191c1e] dark:text-white">
                  {formatMonth(row)}
                </td>
                <td className="px-4 py-3 text-right text-muted-foreground">
                  {formatRevenue(row.revenue)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}

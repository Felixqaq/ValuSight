"use client"

import { useMemo } from "react"

import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
} from "recharts"

import type { MonthlyRevenuePoint } from "@/lib/types"
import { cn, formatNumber } from "@/lib/utils"

interface MonthlyRevenueProps {
  data?: MonthlyRevenuePoint[]
}

interface RevenueTooltipProps {
  active?: boolean
  payload?: Array<{
    value: number
    payload: ChartRow
  }>
}

interface ChartRow {
  date: string
  label: string
  revenue: number
  momChange: number | null
}

function formatRevenueValue(value: number | null) {
  if (value === null) {
    return "—"
  }

  const prefix = value < 0 ? "-" : ""
  const absoluteValue = Math.abs(value)

  if (absoluteValue >= 100_000_000) {
    return `${prefix}${formatNumber(absoluteValue / 100_000_000, 1)} 億`
  }

  return `${prefix}${formatNumber(absoluteValue, 0)}`
}

function formatMonth(point: MonthlyRevenuePoint) {
  if (point.revenue_year === null || point.revenue_month === null) {
    return point.date
  }

  return `${point.revenue_year}/${String(point.revenue_month).padStart(2, "0")}`
}

function formatPercentChange(value: number | null) {
  if (value === null) {
    return "—"
  }

  const prefix = value > 0 ? "+" : ""
  return `${prefix}${formatNumber(value, 1)}%`
}

function RevenueTooltip({ active, payload }: RevenueTooltipProps) {
  if (!active || !payload?.length) {
    return null
  }

  const point = payload[0]?.payload
  if (!point) {
    return null
  }

  return (
    <div className="rounded-2xl border border-black/5 bg-white px-3 py-3 text-xs shadow-xl dark:border-white/10 dark:bg-[#111820]">
      <div className="font-semibold text-[#191c1e] dark:text-white">{point.label}</div>
      <div className="mt-1 text-muted-foreground">
        月營收 {formatRevenueValue(point.revenue)}
      </div>
      <div className="mt-1 text-muted-foreground">
        MoM {formatPercentChange(point.momChange)}
      </div>
    </div>
  )
}

export function MonthlyRevenue({ data }: MonthlyRevenueProps) {
  const rows = useMemo(() => data ?? [], [data])

  const chartRows = useMemo<ChartRow[]>(
    () =>
      rows
        .filter((row): row is MonthlyRevenuePoint & { revenue: number } => row.revenue !== null)
        .map((row, index, source) => {
          const previous = source[index - 1]?.revenue ?? null
          const momChange =
            previous && previous !== 0
              ? ((row.revenue - previous) / previous) * 100
              : null

          return {
            date: row.date,
            label: formatMonth(row),
            revenue: row.revenue,
            momChange,
          }
        }),
    [rows]
  )

  const latestPoint = chartRows.at(-1) ?? null
  const previousPoint = chartRows.at(-2) ?? null
  const latestThreeAverage =
    chartRows.length >= 3
      ? chartRows.slice(-3).reduce((total, row) => total + row.revenue, 0) / 3
      : null
  const peakPoint = chartRows.reduce<ChartRow | null>(
    (best, row) => (best === null || row.revenue > best.revenue ? row : best),
    null
  )
  const tableRows = [...chartRows].reverse()

  if (rows.length === 0) {
    return null
  }

  return (
    <section className="space-y-5">
      <div className="space-y-2">
        <h2 className="font-heading text-[24px] font-extrabold tracking-[-0.03em]">
          月營收
        </h2>
        <p className="max-w-2xl text-[14px] leading-7 text-muted-foreground">
          先看最近營收節奏，再往下核對逐月數字，快速判斷 featured stock 的需求動能是否延續。
        </p>
      </div>

      <div className="grid gap-3 md:grid-cols-4">
        <div className="rounded-2xl border border-black/5 bg-white px-4 py-4 shadow-sm dark:border-white/10 dark:bg-card md:col-span-2">
          <div className="text-[10px] font-semibold tracking-[0.16em] text-muted-foreground uppercase">
            最新月營收
          </div>
          <div className="mt-2 font-heading text-[24px] font-bold text-[#191c1e] dark:text-white">
            {formatRevenueValue(latestPoint?.revenue ?? null)}
          </div>
          <div className="mt-2 text-[12px] text-muted-foreground">
            {latestPoint?.label ?? "—"}
          </div>
        </div>

        <div className="rounded-2xl border border-black/5 bg-white px-4 py-4 shadow-sm dark:border-white/10 dark:bg-card">
          <div className="text-[10px] font-semibold tracking-[0.16em] text-muted-foreground uppercase">
            MoM
          </div>
          <div
            className={cn(
              "mt-2 font-heading text-[24px] font-bold",
              (latestPoint?.momChange ?? 0) >= 0 ? "text-positive" : "text-negative"
            )}
          >
            {formatPercentChange(latestPoint?.momChange ?? null)}
          </div>
          <div className="mt-2 text-[12px] text-muted-foreground">
            對比 {previousPoint?.label ?? "上月"}
          </div>
        </div>

        <div className="rounded-2xl border border-black/5 bg-white px-4 py-4 shadow-sm dark:border-white/10 dark:bg-card">
          <div className="text-[10px] font-semibold tracking-[0.16em] text-muted-foreground uppercase">
            近 3 月均值
          </div>
          <div className="mt-2 font-heading text-[24px] font-bold text-[#191c1e] dark:text-white">
            {formatRevenueValue(latestThreeAverage)}
          </div>
          <div className="mt-2 text-[12px] text-muted-foreground">
            樣本 {chartRows.length} 個月份
          </div>
        </div>
      </div>

      <div className="grid gap-4 xl:grid-cols-[minmax(0,1.2fr)_minmax(280px,0.8fr)]">
        <div className="overflow-hidden rounded-[24px] border border-black/5 bg-card shadow-sm dark:border-white/10">
          <div className="border-b border-black/5 bg-[linear-gradient(135deg,rgba(249,250,251,1),rgba(243,244,246,0.85))] px-5 py-4 dark:border-white/10 dark:bg-[#1a222d] dark:bg-none">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <div className="font-heading text-[18px] font-bold tracking-[-0.02em] text-[#191c1e] dark:text-white">
                  近 15 個月營收走勢
                </div>
                <div className="mt-1 text-[13px] text-muted-foreground">
                  用區域圖先看趨勢，再搭配下方表格做數值核對。
                </div>
              </div>
              <div className="rounded-full border border-black/5 bg-white px-3 py-1 text-[11px] font-semibold tracking-[0.14em] text-muted-foreground uppercase shadow-sm dark:border-white/10 dark:bg-white/10">
                峰值 {peakPoint?.label ?? "—"}
              </div>
            </div>
          </div>

          <div className="h-72 px-3 py-4">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={chartRows} margin={{ top: 12, right: 12, bottom: 0, left: 0 }}>
                <defs>
                  <linearGradient id="monthlyRevenueFill" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="var(--chart-price)" stopOpacity={0.22} />
                    <stop offset="95%" stopColor="var(--chart-price)" stopOpacity={0.04} />
                  </linearGradient>
                </defs>
                <CartesianGrid vertical={false} stroke="rgba(148,163,184,0.18)" />
                <XAxis
                  dataKey="label"
                  axisLine={false}
                  tickLine={false}
                  minTickGap={18}
                  tick={{ fontSize: 11, fill: "#64748b" }}
                  tickFormatter={(value: string) => {
                    const [, month = value] = value.split("/")
                    return `${month} 月`
                  }}
                />
                <Tooltip
                  cursor={{ stroke: "rgba(15, 23, 42, 0.08)", strokeWidth: 24 }}
                  content={<RevenueTooltip />}
                />
                <Area
                  type="monotone"
                  dataKey="revenue"
                  stroke="var(--chart-price)"
                  strokeWidth={2}
                  fill="url(#monthlyRevenueFill)"
                  activeDot={{ r: 4, fill: "var(--chart-price)" }}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-[24px] border border-black/5 bg-card p-5 shadow-sm dark:border-white/10">
          <div className="text-[11px] font-semibold tracking-[0.18em] text-muted-foreground uppercase">
            快速讀法
          </div>
          <div className="mt-4 space-y-3 text-[14px] leading-7 text-muted-foreground">
            <p>
              最新月份落在 <span className="font-semibold text-[#191c1e] dark:text-white">{latestPoint?.label ?? "—"}</span>，
              單月營收 <span className="font-semibold text-[#191c1e] dark:text-white">{formatRevenueValue(latestPoint?.revenue ?? null)}</span>。
            </p>
            <p>
              與上月相比 <span className="font-semibold text-[#191c1e] dark:text-white">{formatPercentChange(latestPoint?.momChange ?? null)}</span>，
              最近三個月平均則為 <span className="font-semibold text-[#191c1e] dark:text-white">{formatRevenueValue(latestThreeAverage)}</span>。
            </p>
            <p>
              目前樣本中的最高月營收出現在 <span className="font-semibold text-[#191c1e] dark:text-white">{peakPoint?.label ?? "—"}</span>，
              可用來交叉對照最新一季損益與現金流是否同步改善。
            </p>
          </div>
        </div>
      </div>

      <div className="overflow-hidden rounded-[24px] border border-black/5 bg-card shadow-sm dark:border-white/10">
        <div className="border-b border-black/5 bg-muted/30 px-5 py-4 dark:border-white/10">
          <div className="font-heading text-[18px] font-bold tracking-[-0.02em] text-[#191c1e] dark:text-white">
            月營收明細
          </div>
          <div className="mt-1 text-[13px] text-muted-foreground">
            依時間倒序排列，方便直接核對最新月份。
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="min-w-full border-collapse text-sm">
            <thead className="bg-muted/40">
              <tr>
                <th className="px-4 py-3 text-left font-semibold text-muted-foreground">
                  月份
                </th>
                <th className="px-4 py-3 text-right font-semibold text-muted-foreground">
                  營收
                </th>
                <th className="px-4 py-3 text-right font-semibold text-muted-foreground">
                  MoM
                </th>
              </tr>
            </thead>
            <tbody>
              {tableRows.map((row, index) => (
                <tr
                  key={row.date}
                  className={cn(
                    "border-t border-black/5 transition hover:bg-muted/20 dark:border-white/10",
                    index === 0 && "bg-[#fcfcfd] dark:bg-[#1b2430]"
                  )}
                >
                  <td className="px-4 py-3 font-medium text-[#191c1e] dark:text-white">
                    {row.label}
                  </td>
                  <td className="px-4 py-3 text-right text-muted-foreground">
                    {formatRevenueValue(row.revenue)}
                  </td>
                  <td
                    className={cn(
                      "px-4 py-3 text-right font-semibold",
                      row.momChange === null
                        ? "text-muted-foreground"
                        : row.momChange >= 0
                          ? "text-positive"
                          : "text-negative"
                    )}
                  >
                    {formatPercentChange(row.momChange)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </section>
  )
}

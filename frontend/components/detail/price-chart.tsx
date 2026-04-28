"use client"

import {
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts"

import type { PriceHistoryPoint } from "@/lib/types"
import { formatPrice } from "@/lib/utils"

interface PriceChartProps {
  history: PriceHistoryPoint[]
  currency: string
}

interface ChartTooltipProps {
  active?: boolean
  label?: string
  payload?: Array<{
    value: number
    dataKey: string
  }>
  currency: string
}

function ChartTooltip({ active, label, payload, currency }: ChartTooltipProps) {
  if (!active || !payload?.length) {
    return null
  }

  const price = payload.find((entry) => entry.dataKey === "price")?.value
  const intrinsicValue = payload.find(
    (entry) => entry.dataKey === "intrinsic_value"
  )?.value

  return (
    <div className="rounded-[4px] bg-white px-3 py-2 text-xs shadow-xl ring-1 ring-black/5 dark:bg-[#111820] dark:ring-white/10">
      <div className="mb-1 font-semibold text-[#191c1e] dark:text-white">{label}</div>
      <div className="text-muted-foreground">
        市場價格: {typeof price === "number" ? formatPrice(price, currency) : "--"}
      </div>
      <div className="text-positive">
        內在價值:{" "}
        {typeof intrinsicValue === "number"
          ? formatPrice(intrinsicValue, currency)
          : "--"}
      </div>
    </div>
  )
}

export function PriceChart({ history, currency }: PriceChartProps) {
  return (
    <section className="space-y-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="text-[11px] font-semibold tracking-[0.18em] text-[#45464d] uppercase dark:text-slate-300">
          股價 VS 內在價值
        </div>
        <div className="flex items-center gap-4 text-[11px] font-semibold tracking-[0.12em] text-muted-foreground uppercase">
          <div className="flex items-center gap-2">
            <span className="h-px w-6 bg-chart-price" />
            <span>市場價格</span>
          </div>
          <div className="flex items-center gap-2">
            <span className="h-px w-6 border-t-2 border-dashed border-positive" />
            <span>內在價值</span>
          </div>
        </div>
      </div>

      <div className="h-64 rounded-xl bg-[rgba(242,244,246,0.5)] p-4 dark:bg-[#151b23]">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={history} margin={{ top: 12, right: 12, bottom: 0, left: 0 }}>
            <XAxis
              dataKey="date"
              axisLine={false}
              tickLine={false}
              tick={{ fontSize: 11, fill: "#64748b" }}
            />
            <YAxis hide />
            <Tooltip
              cursor={{ stroke: "rgba(15, 23, 42, 0.08)", strokeWidth: 24 }}
              content={<ChartTooltip currency={currency} />}
            />
            <Line
              type="monotone"
              dataKey="price"
              stroke="var(--chart-price)"
              strokeWidth={2}
              dot={false}
              activeDot={{ r: 4, fill: "var(--chart-price)" }}
            />
            <Line
              type="monotone"
              dataKey="intrinsic_value"
              stroke="#006e2f"
              strokeWidth={2}
              dot={false}
              strokeDasharray="6 4"
              activeDot={{ r: 4, fill: "#006e2f" }}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </section>
  )
}

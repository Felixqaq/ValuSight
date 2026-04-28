"use client"

import { useMemo, useState } from "react"

import type {
  FinancialStatementRow,
  FinancialStatementTable,
  FinancialStatements as FinancialStatementsData,
} from "@/lib/types"
import { cn, formatNumber } from "@/lib/utils"

interface FinancialStatementsProps {
  data?: FinancialStatementsData | null
}

type StatementKey =
  | "income_statement"
  | "balance_sheet"
  | "cash_flow_statement"

interface StatementDefinition {
  key: StatementKey
  label: string
  chip: string
  description: string
  table: FinancialStatementTable
}

interface MetricDefinition {
  label: string
  keys: string[]
  digits?: number
  compact?: boolean
}

const statementMetricMap: Record<StatementKey, MetricDefinition[]> = {
  income_statement: [
    { label: "營業收入", keys: ["Revenue"], compact: true },
    { label: "營業利益", keys: ["OperatingIncome"], compact: true },
    { label: "EPS", keys: ["EPS"], digits: 2, compact: false },
  ],
  balance_sheet: [
    { label: "資產總額", keys: ["TotalAssets"], compact: true },
    { label: "負債總額", keys: ["Liabilities"], compact: true },
    { label: "現金及約當現金", keys: ["CashAndCashEquivalents"], compact: true },
  ],
  cash_flow_statement: [
    {
      label: "營業活動現金流",
      keys: ["CashFlowsFromOperatingActivities", "NetCashInflowFromOperatingActivities"],
      compact: true,
    },
    {
      label: "投資活動現金流",
      keys: ["CashProvidedByInvestingActivities"],
      compact: true,
    },
    {
      label: "期末現金",
      keys: ["CashBalancesEndOfPeriod"],
      compact: true,
    },
  ],
}

function formatMaybeNumber(value: number | null, digits = 0) {
  if (value === null) {
    return "—"
  }

  return formatNumber(value, digits)
}

function formatMetricDelta(
  current: number | null,
  previous: number | null,
  digits = 0
) {
  if (current === null || previous === null) {
    return null
  }

  const delta = current - previous
  const prefix = delta > 0 ? "+" : ""

  return `${prefix}${formatNumber(delta, digits)}`
}

function formatCompactMoney(value: number | null) {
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

function formatCompactMoneyDelta(current: number | null, previous: number | null) {
  if (current === null || previous === null) {
    return null
  }

  const delta = current - previous
  const prefix = delta > 0 ? "+" : ""

  return `${prefix}${formatCompactMoney(delta)}`
}

function findRow(table: FinancialStatementTable, keys: string[]) {
  return table.rows.find((row) => keys.includes(row.key)) ?? null
}

function MetricCard({
  label,
  value,
  change,
  latestPeriod,
}: {
  label: string
  value: string
  change: string | null
  latestPeriod: string
}) {
  return (
    <div className="rounded-2xl border border-black/5 bg-white px-4 py-4 shadow-sm dark:border-white/10 dark:bg-card">
      <div className="text-[10px] font-semibold tracking-[0.16em] text-muted-foreground uppercase">
        {label}
      </div>
      <div className="mt-2 font-heading text-[20px] font-bold text-[#191c1e] dark:text-white">
        {value}
      </div>
      <div className="mt-2 flex items-center justify-between gap-2 text-[12px]">
        <span className="text-muted-foreground">最新期 {latestPeriod}</span>
        {change ? (
          <span
            className={cn(
              "font-semibold",
              change.startsWith("-") ? "text-negative" : "text-positive"
            )}
          >
            QoQ {change}
          </span>
        ) : (
          <span className="text-muted-foreground">QoQ —</span>
        )}
      </div>
    </div>
  )
}

function StatementTable({
  definition,
  latestColumnIndex,
}: {
  definition: StatementDefinition
  latestColumnIndex: number
}) {
  return (
    <div className="overflow-hidden rounded-[24px] border border-black/5 bg-card shadow-sm dark:border-white/10">
      <div className="flex items-center justify-between border-b border-black/5 bg-[linear-gradient(135deg,rgba(249,250,251,1),rgba(243,244,246,0.85))] px-5 py-4 dark:border-white/10 dark:bg-[#1a222d] dark:bg-none">
        <div>
          <h3 className="font-heading text-[18px] font-bold tracking-[-0.02em] text-[#191c1e] dark:text-white">
            {definition.table.title}
          </h3>
          <p className="mt-1 text-[13px] text-muted-foreground">
            {definition.description}
          </p>
        </div>
        <div className="rounded-full border border-black/5 bg-white px-3 py-1 text-[11px] font-semibold tracking-[0.14em] text-muted-foreground uppercase shadow-sm dark:border-white/10 dark:bg-white/10">
          {definition.chip}
        </div>
      </div>

      <div className="overflow-x-auto">
        <table className="min-w-full border-collapse text-sm">
          <thead className="bg-muted/40">
            <tr>
              <th className="sticky left-0 z-20 min-w-[220px] border-r border-black/5 bg-muted/70 px-4 py-3 text-left font-semibold text-muted-foreground backdrop-blur dark:border-white/10">
                項目
              </th>
              {definition.table.periods.map((period, index) => (
                <th
                  key={period}
                  className={cn(
                    "min-w-[128px] px-4 py-3 text-right font-semibold text-muted-foreground",
                    index === latestColumnIndex &&
                      "bg-[#f8fafc] text-[#191c1e] dark:bg-[#1b2430] dark:text-white"
                  )}
                >
                  {period}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {definition.table.rows.map((row: FinancialStatementRow) => (
              <tr key={row.key} className="border-t border-black/5 align-top transition hover:bg-muted/20 dark:border-white/10">
                <td className="sticky left-0 z-10 border-r border-black/5 bg-card px-4 py-3 font-medium text-[#191c1e] dark:border-white/10 dark:text-white">
                  {row.label}
                </td>
                {row.values.map((value, index) => (
                  <td
                    key={`${row.key}-${definition.table.periods[index]}`}
                    className={cn(
                      "px-4 py-3 text-right text-muted-foreground",
                      value !== null && value < 0 && "text-negative",
                      index === latestColumnIndex &&
                        "bg-[#fcfcfd] font-semibold text-[#191c1e] dark:bg-[#1b2430] dark:text-white"
                    )}
                  >
                    {formatMaybeNumber(value, row.key === "EPS" ? 2 : 0)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}

export function FinancialStatements({ data }: FinancialStatementsProps) {
  const statements = useMemo<StatementDefinition[]>(() => {
    const definitions: Array<Omit<StatementDefinition, "table"> & { table: FinancialStatementTable | null | undefined }> = [
      {
        key: "income_statement",
        label: "損益表",
        chip: "Income",
        description: "先看收入、營業利益與 EPS，快速確認最新一季轉折是否延續。",
        table: data?.income_statement,
      },
      {
        key: "balance_sheet",
        label: "資產負債表",
        chip: "Balance Sheet",
        description: "聚焦資產、負債與現金部位，判斷資本結構是否支撐估值假設。",
        table: data?.balance_sheet,
      },
      {
        key: "cash_flow_statement",
        label: "現金流量表",
        chip: "Cash Flow",
        description: "確認營運現金流、投資支出與期末現金，避免只看帳面獲利。",
        table: data?.cash_flow_statement,
      },
    ]

    return definitions.filter(
      (statement): statement is StatementDefinition =>
        statement.table !== null && statement.table !== undefined
    )
  }, [data])

  const [selectedStatement, setSelectedStatement] = useState<StatementKey | null>(
    statements[0]?.key ?? null
  )

  if (!statements.length) {
    return null
  }

  const currentStatement =
    statements.find((statement) => statement.key === selectedStatement) ?? statements[0]
  const latestColumnIndex = currentStatement.table.periods.length - 1
  const previousColumnIndex = Math.max(0, latestColumnIndex - 1)
  const metricDefinitions = statementMetricMap[currentStatement.key]
  const metrics = metricDefinitions.map((metric) => {
    const row = findRow(currentStatement.table, metric.keys)
    const rawValue = row?.values[latestColumnIndex] ?? null
    const previousValue = row?.values[previousColumnIndex] ?? null

    return {
      label: metric.label,
      value: metric.compact === false
        ? formatMaybeNumber(rawValue, metric.digits ?? 0)
        : formatCompactMoney(rawValue),
      change:
        metric.compact === false
          ? formatMetricDelta(rawValue, previousValue, metric.digits ?? 0)
          : formatCompactMoneyDelta(rawValue, previousValue),
    }
  })

  return (
    <section className="space-y-5">
      <div className="space-y-3">
        <div className="flex flex-col gap-3 md:flex-row md:items-end md:justify-between">
          <div className="space-y-2">
            <h2 className="font-heading text-[24px] font-extrabold tracking-[-0.03em]">
              完整財務報表
            </h2>
            <p className="max-w-2xl text-[14px] leading-7 text-muted-foreground">
              把三表整理成可切換的決策視圖，先讀關鍵指標，再往下核對每個科目與最近四季變化。
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2 text-[11px] font-semibold tracking-[0.16em] uppercase">
            <span className="rounded-full border border-black/5 bg-white px-3 py-1 text-muted-foreground shadow-sm dark:border-white/10 dark:bg-white/10">
              最新期 {currentStatement.table.periods[latestColumnIndex]}
            </span>
            <span className="rounded-full border border-black/5 bg-white px-3 py-1 text-muted-foreground shadow-sm dark:border-white/10 dark:bg-white/10">
              共 {currentStatement.table.periods.length} 個季度
            </span>
          </div>
        </div>

        <div className="flex gap-2 overflow-x-auto pb-1">
          {statements.map((statement) => (
            <button
              key={statement.key}
              type="button"
              onClick={() => setSelectedStatement(statement.key)}
              className={cn(
                "inline-flex shrink-0 items-center gap-2 rounded-full border px-4 py-2 text-[12px] font-semibold transition",
                statement.key === currentStatement.key
                  ? "border-[#191c1e] bg-[#191c1e] text-white shadow-sm dark:border-white dark:bg-white dark:text-[#10161f]"
                  : "border-black/5 bg-white text-[#191c1e] hover:border-[#191c1e]/15 dark:border-white/10 dark:bg-[#151b23] dark:text-white dark:hover:border-white/20"
              )}
            >
              <span>{statement.label}</span>
              <span
                className={cn(
                  "rounded-full px-2 py-0.5 text-[10px] tracking-[0.12em] uppercase",
                  statement.key === currentStatement.key
                    ? "bg-white/15 text-white dark:bg-[#10161f]/10 dark:text-[#10161f]"
                    : "bg-muted text-muted-foreground"
                )}
              >
                {statement.chip}
              </span>
            </button>
          ))}
        </div>
      </div>

      <div className="grid gap-3 md:grid-cols-3">
        {metrics.map((metric) => (
          <MetricCard
            key={metric.label}
            label={metric.label}
            value={metric.value}
            change={metric.change}
            latestPeriod={currentStatement.table.periods[latestColumnIndex]}
          />
        ))}
      </div>

      <StatementTable
        definition={currentStatement}
        latestColumnIndex={latestColumnIndex}
      />
    </section>
  )
}

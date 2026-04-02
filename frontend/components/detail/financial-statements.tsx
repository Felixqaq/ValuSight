"use client"

import type { FinancialStatementTable, FinancialStatements as FinancialStatementsData } from "@/lib/types"
import { formatNumber } from "@/lib/utils"

interface FinancialStatementsProps {
  data?: FinancialStatementsData | null
}

function formatMaybeNumber(value: number | null) {
  if (value === null) {
    return "—"
  }

  return formatNumber(value, 0)
}

function StatementTable({ table }: { table: FinancialStatementTable }) {
  return (
    <div className="space-y-3">
      <h3 className="font-heading text-[18px] font-bold tracking-[-0.02em] text-[#191c1e] dark:text-white">
        {table.title}
      </h3>
      <div className="overflow-x-auto rounded-xl border border-black/5 bg-card shadow-sm">
        <table className="min-w-full border-collapse text-sm">
          <thead className="bg-muted/50">
            <tr>
              <th className="min-w-[220px] px-4 py-3 text-left font-semibold text-muted-foreground">
                項目
              </th>
              {table.periods.map((period) => (
                <th
                  key={period}
                  className="min-w-[120px] px-4 py-3 text-right font-semibold text-muted-foreground"
                >
                  {period}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {table.rows.map((row) => (
              <tr key={row.key} className="border-t border-black/5">
                <td className="px-4 py-3 font-medium text-[#191c1e] dark:text-white">
                  {row.label}
                </td>
                {row.values.map((value, index) => (
                  <td
                    key={`${row.key}-${table.periods[index]}`}
                    className="px-4 py-3 text-right text-muted-foreground"
                  >
                    {formatMaybeNumber(value)}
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
  const sections = [
    data?.income_statement,
    data?.balance_sheet,
    data?.cash_flow_statement,
  ].filter((section): section is FinancialStatementTable => section !== null && section !== undefined)

  if (sections.length === 0) {
    return null
  }

  return (
    <section className="space-y-5">
      <div className="space-y-2">
        <h2 className="font-heading text-[24px] font-extrabold tracking-[-0.03em]">
          完整財務報表
        </h2>
        <p className="text-[14px] leading-7 text-muted-foreground">
          顯示 pilot 樣本近一年的三表明細，用於驗證資料源與前端呈現是否打通。
        </p>
      </div>

      <div className="space-y-6">
        {sections.map((section) => (
          <StatementTable key={section.title} table={section} />
        ))}
      </div>
    </section>
  )
}

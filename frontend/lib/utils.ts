import { clsx, type ClassValue } from "clsx"
import { twMerge } from "tailwind-merge"

import type { FinancialStatements, MonthlyRevenuePoint, StockRecord } from "@/lib/types"

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}

export function formatNumber(value: number, digits = 1) {
  return new Intl.NumberFormat("en-US", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(value)
}

export function formatInteger(value: number) {
  return new Intl.NumberFormat("en-US", {
    maximumFractionDigits: 0,
  }).format(value)
}

export function formatCompactNumber(value: number) {
  return new Intl.NumberFormat("en-US", {
    notation: "compact",
    compactDisplay: "short",
    maximumFractionDigits: 1,
  }).format(value)
}

export function formatPrice(value: number, currency = "TWD", digits = 2) {
  const prefix = currency === "TWD" ? "NT$ " : "$"
  return `${prefix}${formatNumber(value, digits)}`
}

export function formatTablePrice(value: number, digits = 2) {
  return `$${formatNumber(value, digits)}`
}

export function formatPercent(
  value: number,
  digits = 1,
  options?: { signed?: boolean }
) {
  const prefix = options?.signed && value > 0 ? "+" : ""
  return `${prefix}${formatNumber(value, digits)}%`
}

export function formatUpdatedAt(value: string) {
  return new Intl.DateTimeFormat("zh-TW", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(value))
}

export function getStockDisplayName(name: string) {
  return name
    .replace(/股份有限公司$/u, "")
    .replace(/控股股份有限公司$/u, "控股")
    .replace(/台灣積體電路製造/u, "台積電")
    .replace(/鴻海精密工業/u, "鴻海")
    .replace(/國泰金融控股/u, "國泰金")
    .replace(/南亞塑膠工業/u, "南亞")
    .replace(/保瑞藥業/u, "保瑞")
    .trim()
}

export function getRiskTagTone(tag: string) {
  if (tag.includes("洞察") || tag.includes("驗證")) {
    return "verified" as const
  }

  if (
    tag.includes("風險") ||
    tag.includes("警示") ||
    tag.includes("波動") ||
    tag.includes("槓桿")
  ) {
    return "warning" as const
  }

  return "neutral" as const
}

export function hasFinancialStatementData(
  data?: FinancialStatements | null
) {
  if (!data) {
    return false
  }

  return Object.values(data).some(
    (table) => table !== null && table.periods.length > 0 && table.rows.length > 0
  )
}

export function hasMonthlyRevenueData(
  data?: MonthlyRevenuePoint[] | null
) {
  return Array.isArray(data) && data.some((row) => row.revenue !== null)
}

export function hasFeaturedDetailData(stock?: StockRecord | null) {
  if (!stock) {
    return false
  }

  return (
    hasFinancialStatementData(stock.financial_statements) ||
    hasMonthlyRevenueData(stock.monthly_revenue)
  )
}

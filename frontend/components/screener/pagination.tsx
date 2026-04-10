"use client"

import { ChevronLeft, ChevronRight } from "lucide-react"

import { cn, formatInteger } from "@/lib/utils"

interface PaginationProps {
  currentPage: number
  totalPages: number
  pageSize: number
  filteredCount: number
  startIndex: number
  endIndex: number
  onPageChange: (page: number) => void
  onPageSizeChange: (pageSize: number) => void
}

function getVisiblePages(currentPage: number, totalPages: number) {
  const start = Math.max(1, currentPage - 1)
  const end = Math.min(totalPages, start + 2)
  const adjustedStart = Math.max(1, end - 2)

  return Array.from({ length: end - adjustedStart + 1 }, (_, index) => adjustedStart + index)
}

export function Pagination({
  currentPage,
  totalPages,
  pageSize,
  filteredCount,
  startIndex,
  endIndex,
  onPageChange,
  onPageSizeChange,
}: PaginationProps) {
  const pages = getVisiblePages(currentPage, totalPages)

  return (
    <div className="flex flex-col gap-4 rounded-xl bg-card p-4 shadow-sm ring-1 ring-black/5 dark:ring-white/10 sm:flex-row sm:items-center sm:justify-between">
      <div className="text-sm text-muted-foreground">
        {filteredCount === 0
          ? "沒有符合條件的結果。"
          : `顯示 ${formatInteger(filteredCount)} 檔機構篩選中的第 ${formatInteger(startIndex)}-${formatInteger(endIndex)} 檔`}
      </div>

      <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <div className="flex items-center gap-2 text-sm text-muted-foreground">
          <span>每頁顯示</span>
          {[5, 10, 25].map((size) => (
            <button
              key={size}
              type="button"
              onClick={() => onPageSizeChange(size)}
              className={cn(
                "rounded-lg px-2 py-1 text-sm transition",
                pageSize === size
                  ? "bg-[#191c1e] text-white dark:bg-white dark:text-[#10161f]"
                  : "bg-white text-[#191c1e] hover:bg-[#eef2f6] dark:bg-card dark:text-foreground dark:hover:bg-muted"
              )}
            >
              {size}
            </button>
          ))}
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => onPageChange(Math.max(1, currentPage - 1))}
            disabled={currentPage === 1}
            className="inline-flex size-8 items-center justify-center rounded-lg border border-border bg-white text-[#191c1e] transition hover:bg-[#eef2f6] disabled:opacity-50 dark:border-white/10 dark:bg-card dark:text-foreground dark:hover:bg-muted"
            aria-label="上一頁"
          >
            <ChevronLeft className="size-4" />
          </button>

          {pages.map((page) => (
            <button
              key={page}
              type="button"
              onClick={() => onPageChange(page)}
              className={cn(
                "inline-flex size-8 items-center justify-center rounded-lg border text-sm font-medium transition",
                currentPage === page
                  ? "border-[#191c1e] bg-[#191c1e] text-white dark:border-white dark:bg-white dark:text-[#10161f]"
                  : "border-border bg-white text-[#191c1e] hover:bg-[#eef2f6] dark:border-white/10 dark:bg-card dark:text-foreground dark:hover:bg-muted"
              )}
            >
              {page}
            </button>
          ))}

          <button
            type="button"
            onClick={() => onPageChange(Math.min(totalPages, currentPage + 1))}
            disabled={currentPage === totalPages}
            className="inline-flex size-8 items-center justify-center rounded-lg border border-border bg-white text-[#191c1e] transition hover:bg-[#eef2f6] disabled:opacity-50 dark:border-white/10 dark:bg-card dark:text-foreground dark:hover:bg-muted"
            aria-label="下一頁"
          >
            <ChevronRight className="size-4" />
          </button>
        </div>
      </div>
    </div>
  )
}

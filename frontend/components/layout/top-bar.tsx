import { Bell } from "lucide-react"

import { ThemeToggle } from "@/components/layout/theme-toggle"
import type { ScreenerMeta } from "@/lib/types"
import { formatNumber } from "@/lib/utils"

interface TopBarProps {
  meta: ScreenerMeta
}

export function TopBar({ meta }: TopBarProps) {
  return (
    <header className="fixed top-0 right-0 left-0 z-30 h-16 border-b border-white/50 bg-white/80 backdrop-blur-md lg:left-64">
      <div className="mx-auto flex h-full max-w-[calc(1024px+4rem)] items-center justify-between px-4 sm:px-6 lg:px-8">
        <div className="flex flex-col gap-1 sm:flex-row sm:items-center sm:gap-4">
          <span className="text-[12px] font-semibold text-[#0f172a]">
            加權指數: {formatNumber(meta.taiex_index, 1)}
          </span>
          <span className="text-[12px] text-muted-foreground">
            恐慌指數: {formatNumber(meta.vix, 1)}
          </span>
        </div>

        <div className="flex items-center gap-4">
          <button
            type="button"
            className="inline-flex size-9 items-center justify-center rounded-full border border-border bg-white/70 text-foreground transition hover:bg-white dark:bg-card/80 dark:hover:bg-card"
            aria-label="查看通知"
          >
            <Bell className="size-[18px]" strokeWidth={1.9} />
          </button>
          <ThemeToggle />
        </div>
      </div>
    </header>
  )
}

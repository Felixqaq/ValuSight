import { ThemeToggle } from "@/components/layout/theme-toggle"
import { WatchlistButton } from "@/components/layout/watchlist-button"
import type { ScreenerMeta } from "@/lib/types"
import { formatNumber } from "@/lib/utils"

interface TopBarProps {
  meta: ScreenerMeta
}

export function TopBar({ meta }: TopBarProps) {
  return (
    <header className="fixed top-0 right-0 left-0 z-30 h-16 border-b border-border/80 bg-background/85 backdrop-blur-md lg:left-64">
      <div className="mx-auto flex h-full max-w-[calc(1024px+4rem)] items-center justify-between px-4 sm:px-6 lg:px-8">
        <div className="flex flex-col gap-1 sm:flex-row sm:items-center sm:gap-4">
          <span className="text-[12px] font-semibold text-foreground">
            加權指數: {formatNumber(meta.taiex_index, 1)}
          </span>
          <span className="text-[12px] text-muted-foreground">
            恐慌指數: {formatNumber(meta.vix, 1)}
          </span>
        </div>

        <div className="flex items-center gap-4">
          <WatchlistButton />
          <ThemeToggle />
        </div>
      </div>
    </header>
  )
}

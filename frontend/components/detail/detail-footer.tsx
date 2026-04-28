"use client"

import { Bookmark, BookmarkCheck } from "lucide-react"
import { useSyncExternalStore } from "react"

import { Button } from "@/components/ui/button"
import type { StockRecord } from "@/lib/types"
import {
  getServerWatchlistSnapshot,
  getWatchlistSnapshot,
  removeWatchlistEntry,
  subscribeWatchlist,
  upsertWatchlistEntry,
} from "@/lib/watchlist"

interface DetailFooterProps {
  stock: StockRecord
}

export function DetailFooter({ stock }: DetailFooterProps) {
  const watchlist = useSyncExternalStore(
    subscribeWatchlist,
    getWatchlistSnapshot,
    getServerWatchlistSnapshot
  )
  const isInWatchlist = watchlist.some((entry) => entry.stock_id === stock.stock_id)

  function handleWatchlistToggle() {
    if (isInWatchlist) {
      removeWatchlistEntry(stock.stock_id)
      return
    }

    upsertWatchlistEntry(stock)
  }

  return (
    <div className="space-y-2">
      <Button
        type="button"
        onClick={handleWatchlistToggle}
        className="h-12 w-full rounded-xl bg-[#191c1e] text-[14px] font-semibold tracking-[0.02em] text-white shadow-lg hover:opacity-90 dark:bg-white dark:text-[#10161f] dark:hover:bg-white/90"
      >
        {isInWatchlist ? (
          <>
            <BookmarkCheck className="mr-2 size-4" />
            已加入觀察名單
          </>
        ) : (
          <>
            <Bookmark className="mr-2 size-4" />
            加入觀察名單
          </>
        )}
      </Button>

      <div className="text-center text-[12px] text-muted-foreground">
        觀察名單暫存在目前瀏覽器，不會同步到後端。
      </div>
    </div>
  )
}

"use client"

import { Bookmark, BookmarkX, X } from "lucide-react"
import { useState, useSyncExternalStore } from "react"

import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogTitle,
} from "@/components/ui/dialog"
import {
  clearWatchlist,
  getServerWatchlistSnapshot,
  getWatchlistSnapshot,
  removeWatchlistEntry,
  subscribeWatchlist,
} from "@/lib/watchlist"
import { formatUpdatedAt, getStockDisplayName } from "@/lib/utils"

export function WatchlistButton() {
  const [open, setOpen] = useState(false)
  const watchlist = useSyncExternalStore(
    subscribeWatchlist,
    getWatchlistSnapshot,
    getServerWatchlistSnapshot
  )

  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        className="relative inline-flex size-9 items-center justify-center rounded-full border border-border bg-card/70 text-foreground transition hover:bg-card dark:border-white/10 dark:bg-card/80 dark:hover:bg-card"
        aria-label="查看觀察名單"
      >
        <Bookmark className="size-[18px]" strokeWidth={1.9} />
        {watchlist.length > 0 ? (
          <span className="absolute -top-1 -right-1 inline-flex min-w-5 items-center justify-center rounded-full bg-[#191c1e] px-1.5 py-0.5 text-[10px] font-bold text-white dark:bg-white dark:text-[#10161f]">
            {watchlist.length}
          </span>
        ) : null}
      </button>

      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="max-w-[calc(100%-1.5rem)] gap-0 rounded-[24px] border border-black/10 bg-background p-0 sm:max-w-[560px] dark:border-white/10">
          <div className="border-b border-border px-6 py-5">
            <div className="flex items-start justify-between gap-4">
              <div className="space-y-1">
                <DialogTitle className="font-heading text-[24px] font-extrabold tracking-[-0.03em] text-foreground">
                  觀察名單
                </DialogTitle>
                <DialogDescription className="text-[14px] text-muted-foreground">
                  目前暫存在這個瀏覽器，可從股票詳細視窗快速加入或移除。
                </DialogDescription>
              </div>

              {watchlist.length > 0 ? (
                <Button
                  type="button"
                  variant="ghost"
                  onClick={() => clearWatchlist()}
                  className="rounded-full text-[12px] font-semibold text-muted-foreground hover:text-foreground"
                >
                  全部清空
                </Button>
              ) : null}
            </div>
          </div>

          <div className="max-h-[60vh] overflow-y-auto px-6 py-5">
            {watchlist.length === 0 ? (
              <div className="rounded-2xl border border-dashed border-border bg-card/60 px-5 py-10 text-center">
                <div className="font-heading text-[20px] font-bold text-foreground">
                  尚未加入任何股票
                </div>
                <div className="mt-2 text-[14px] text-muted-foreground">
                  從詳細資訊視窗點「加入觀察名單」後，這裡就會出現。
                </div>
              </div>
            ) : (
              <div className="space-y-3">
                {watchlist.map((entry) => (
                  <div
                    key={entry.stock_id}
                    className="flex items-center justify-between gap-3 rounded-2xl border border-border bg-card/70 px-4 py-4"
                  >
                    <div className="min-w-0">
                      <div className="font-heading text-[18px] font-bold text-foreground">
                        {entry.ticker}
                      </div>
                      <div className="mt-1 truncate text-[14px] text-muted-foreground">
                        {getStockDisplayName(entry.name)}
                      </div>
                      <div className="mt-2 text-[12px] text-muted-foreground">
                        {entry.exchange} · 加入於 {formatUpdatedAt(entry.added_at)}
                      </div>
                    </div>

                    <button
                      type="button"
                      onClick={() => removeWatchlistEntry(entry.stock_id)}
                      className="inline-flex size-9 shrink-0 items-center justify-center rounded-full border border-border bg-background text-muted-foreground transition hover:text-foreground dark:border-white/10"
                      aria-label={`從觀察名單移除 ${entry.ticker}`}
                    >
                      <X className="size-4" />
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="border-t border-border px-6 py-4 text-[12px] text-muted-foreground">
            觀察名單只存在本機瀏覽器，不會同步到 GitHub Pages 或後端資料。
          </div>
        </DialogContent>
      </Dialog>
    </>
  )
}

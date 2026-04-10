import type { StockRecord } from "@/lib/types"

export const watchlistStorageKey = "value-intel-watchlist"
export const watchlistChangeEvent = "value-intel-watchlist-change"
const emptyWatchlist: WatchlistEntry[] = []

let watchlistCache: WatchlistEntry[] = emptyWatchlist
let watchlistRawCache: string | null = null

export interface WatchlistEntry {
  stock_id: string
  ticker: string
  name: string
  exchange: string
  added_at: string
}

export function readWatchlist(): WatchlistEntry[] {
  if (typeof window === "undefined") {
    return emptyWatchlist
  }

  try {
    const raw = window.localStorage.getItem(watchlistStorageKey)

    if (raw === watchlistRawCache) {
      return watchlistCache
    }

    if (!raw) {
      watchlistRawCache = null
      watchlistCache = emptyWatchlist
      return watchlistCache
    }

    const parsed = JSON.parse(raw)
    watchlistRawCache = raw
    watchlistCache = Array.isArray(parsed) ? parsed : emptyWatchlist
    return watchlistCache
  } catch {
    watchlistRawCache = null
    watchlistCache = emptyWatchlist
    return watchlistCache
  }
}

function emitWatchlistChange() {
  if (typeof window !== "undefined") {
    window.dispatchEvent(new Event(watchlistChangeEvent))
  }
}

export function writeWatchlist(entries: WatchlistEntry[]) {
  if (typeof window === "undefined") {
    return
  }

  const nextEntries = entries.length > 0 ? [...entries] : emptyWatchlist
  const raw = JSON.stringify(nextEntries)
  watchlistCache = nextEntries
  watchlistRawCache = nextEntries.length > 0 ? raw : null
  window.localStorage.setItem(watchlistStorageKey, raw)
  emitWatchlistChange()
}

export function subscribeWatchlist(onStoreChange: () => void) {
  if (typeof window === "undefined") {
    return () => undefined
  }

  const handleChange = () => onStoreChange()
  window.addEventListener("storage", handleChange)
  window.addEventListener(watchlistChangeEvent, handleChange)

  return () => {
    window.removeEventListener("storage", handleChange)
    window.removeEventListener(watchlistChangeEvent, handleChange)
  }
}

export function getWatchlistSnapshot() {
  return readWatchlist()
}

export function getServerWatchlistSnapshot(): WatchlistEntry[] {
  return emptyWatchlist
}

export function upsertWatchlistEntry(stock: StockRecord) {
  const nextWatchlist = [
    {
      stock_id: stock.stock_id,
      ticker: stock.ticker,
      name: stock.name,
      exchange: stock.exchange,
      added_at: new Date().toISOString(),
    },
    ...readWatchlist().filter((entry) => entry.stock_id !== stock.stock_id),
  ]

  writeWatchlist(nextWatchlist)
}

export function removeWatchlistEntry(stockId: string) {
  writeWatchlist(readWatchlist().filter((entry) => entry.stock_id !== stockId))
}

export function clearWatchlist() {
  writeWatchlist([])
}

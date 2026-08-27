import type { VerdictTone } from "@/lib/social-types"

const SOURCE_LABELS: Record<string, string> = {
  hackernews: "Hacker News",
  reddit: "Reddit",
  ptt: "PTT",
}

const VERDICT_TONE_CLASSES: Record<VerdictTone, string> = {
  positive:
    "bg-emerald-50 text-emerald-700 ring-emerald-600/20 dark:bg-emerald-500/10 dark:text-emerald-300 dark:ring-emerald-400/20",
  accumulate:
    "bg-blue-50 text-blue-700 ring-blue-600/20 dark:bg-blue-500/10 dark:text-blue-300 dark:ring-blue-400/20",
  neutral:
    "bg-slate-100 text-slate-700 ring-slate-500/20 dark:bg-slate-500/10 dark:text-slate-300 dark:ring-slate-400/20",
  negative:
    "bg-rose-50 text-rose-700 ring-rose-600/20 dark:bg-rose-500/10 dark:text-rose-300 dark:ring-rose-400/20",
  unlisted:
    "bg-amber-50 text-amber-700 ring-amber-600/20 dark:bg-amber-500/10 dark:text-amber-300 dark:ring-amber-400/20",
  unknown:
    "bg-muted text-muted-foreground ring-black/5 dark:ring-white/10",
}

export function getSourceLabel(source: string) {
  return SOURCE_LABELS[source] ?? source
}

export function getVerdictToneClass(tone: VerdictTone) {
  return VERDICT_TONE_CLASSES[tone] ?? VERDICT_TONE_CLASSES.unknown
}

export function formatMomentum(momentum: number) {
  return `${momentum.toFixed(1)}x`
}

export function formatMetric(value: number | null | undefined, suffix = "", digits = 1) {
  if (value === null || value === undefined) {
    return "—"
  }
  return `${value.toFixed(digits)}${suffix}`
}

export function formatTickerLabel(ticker: string | null, exchange: string | null) {
  if (!ticker) {
    return "未上市"
  }
  return exchange ? `${ticker} · ${exchange}` : ticker
}

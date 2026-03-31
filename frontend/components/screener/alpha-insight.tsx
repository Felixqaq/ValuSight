import Link from "next/link"
import { Sparkles } from "lucide-react"

import { Button } from "@/components/ui/button"
import type { AlphaInsight as AlphaInsightData } from "@/lib/types"

interface AlphaInsightProps {
  data: AlphaInsightData
}

export function AlphaInsight({ data }: AlphaInsightProps) {
  return (
    <section className="relative overflow-hidden rounded-xl bg-linear-to-br from-[#0f172a] via-[#111827] to-[#1e293b] p-6 text-white shadow-sm">
      <div className="absolute right-0 bottom-0 translate-x-8 translate-y-8 opacity-20">
        <Sparkles className="size-28" strokeWidth={1.2} />
      </div>
      <div className="absolute top-6 right-8 h-16 w-16 rounded-full bg-white/8 blur-2xl" />

      <div className="relative flex h-full flex-col gap-5">
        <div className="flex items-center gap-2 text-white/90">
          <Sparkles className="size-4" />
          <span className="text-sm font-semibold tracking-[0.14em] uppercase">
            Alpha Insight
          </span>
        </div>

        <div className="space-y-3">
          <h2 className="font-heading text-[24px] font-extrabold tracking-[-0.03em]">
            {data.title}
          </h2>
          <p className="max-w-xl text-[14px] leading-7 text-white/78">
            {data.summary}
          </p>
        </div>

        <div className="pt-2">
          <Button
            asChild
            variant="outline"
            className="h-11 rounded-xl border-white/30 bg-transparent px-5 text-sm font-semibold text-white hover:bg-white/10 hover:text-white"
          >
            <Link href={data.cta_url}>{data.cta_label}</Link>
          </Button>
        </div>
      </div>
    </section>
  )
}

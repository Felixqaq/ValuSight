import { Check, Minus } from "lucide-react"

import type { HealthCheck as HealthCheckItem } from "@/lib/types"

interface HealthChecklistProps {
  items: HealthCheckItem[]
}

export function HealthChecklist({ items }: HealthChecklistProps) {
  return (
    <section className="space-y-4">
      <h2 className="font-heading text-[24px] font-extrabold tracking-[-0.03em]">
        機構健康檢查清單
      </h2>

      <div className="space-y-3">
        {items.map((item) => (
          <div
            key={item.label}
            className="flex items-center gap-3 rounded-lg bg-card p-4 shadow-sm ring-1 ring-black/5 dark:ring-white/10"
          >
            <div
              className={`flex size-6 shrink-0 items-center justify-center rounded-full ${
                item.passed ? "bg-pass text-white" : "bg-neutral-tag text-muted-foreground"
              }`}
            >
              {item.passed ? (
                <Check className="size-4" strokeWidth={2.4} />
              ) : (
                <Minus className="size-4" strokeWidth={2.4} />
              )}
            </div>
            <div className="min-w-0 flex-1 text-[14px] font-medium text-[#191c1e] dark:text-white">
              {item.label}
            </div>
            <div className="text-[12px] font-bold text-[#45464d] dark:text-[#cbd5e1]">
              {item.value}
            </div>
          </div>
        ))}
      </div>
    </section>
  )
}

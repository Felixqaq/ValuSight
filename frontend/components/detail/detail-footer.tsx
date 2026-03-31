"use client"

import { ArrowRight } from "lucide-react"

import { Button } from "@/components/ui/button"

export function DetailFooter() {
  return (
    <div className="space-y-3">
      <Button className="h-12 w-full rounded-xl bg-[#191c1e] text-[14px] font-semibold tracking-[0.02em] text-white shadow-lg hover:opacity-90">
        生成投資信賴報告
        <ArrowRight className="ml-1 size-4" />
      </Button>

      <Button
        variant="ghost"
        className="h-10 w-full rounded-xl bg-transparent text-[12px] font-semibold tracking-[0.12em] text-muted-foreground uppercase hover:bg-transparent hover:text-[#191c1e] dark:hover:text-white"
      >
        加入觀察名單
      </Button>
    </div>
  )
}

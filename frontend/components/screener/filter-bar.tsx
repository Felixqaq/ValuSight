"use client"

import { RefreshCcw, Search } from "lucide-react"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { Slider } from "@/components/ui/slider"
import { cn } from "@/lib/utils"

interface FilterBarProps {
  className?: string
  searchTerm: string
  sectors: string[]
  selectedSector: string
  marginOfSafety: number
  isApplying: boolean
  onSearchTermChange: (value: string) => void
  onSectorChange: (value: string) => void
  onMarginChange: (value: number) => void
  onApply: () => void
}

export function FilterBar({
  className,
  searchTerm,
  sectors,
  selectedSector,
  marginOfSafety,
  isApplying,
  onSearchTermChange,
  onSectorChange,
  onMarginChange,
  onApply,
}: FilterBarProps) {
  return (
    <section
      className={cn(
        "rounded-xl bg-card p-6 shadow-sm ring-1 ring-black/5 dark:ring-white/10",
        className
      )}
    >
      <div className="flex flex-col gap-5">
        <div className="flex flex-col gap-4 xl:flex-row xl:items-end">
          <div className="w-full xl:w-[352px]">
            <label className="mb-2 block text-[12px] font-semibold tracking-[0.12em] text-muted-foreground uppercase">
              搜尋股票代碼
            </label>
            <div className="relative">
              <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
              <Input
                value={searchTerm}
                onChange={(event) => onSearchTermChange(event.target.value)}
                placeholder="輸入代碼，例如 AAPL 或 2330"
                className="h-11 rounded-lg border-input bg-white pl-9 text-[14px] shadow-xs dark:border-white/10 dark:bg-[#141b24] dark:text-foreground"
              />
            </div>
          </div>

          <div className="w-full xl:w-[224px]">
            <label className="mb-2 block text-[12px] font-semibold tracking-[0.12em] text-muted-foreground uppercase">
              產業板塊
            </label>
            <Select value={selectedSector} onValueChange={onSectorChange}>
              <SelectTrigger className="h-11 w-full rounded-lg bg-white shadow-xs dark:border-white/10 dark:bg-[#141b24] dark:text-foreground">
                <SelectValue placeholder="所有板塊" />
              </SelectTrigger>
              <SelectContent>
                {sectors.map((sector) => (
                  <SelectItem key={sector} value={sector}>
                    {sector}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          <div className="w-full xl:w-[288px]">
            <div className="mb-3 flex items-center justify-between">
              <label className="text-[12px] font-semibold tracking-[0.12em] text-muted-foreground uppercase">
                安全邊際 (%)
              </label>
              <span className="text-[12px] font-semibold text-foreground">
                &gt; {marginOfSafety}%
              </span>
            </div>
            <Slider
              value={[marginOfSafety]}
              min={0}
              max={50}
              step={1}
              onValueChange={(values) => onMarginChange(values[0] ?? 0)}
              className="pt-2"
            />
          </div>
        </div>

        <div>
          <Button
            type="button"
            onClick={onApply}
            disabled={isApplying}
            className="h-10 w-full rounded-lg bg-[#191c1e] text-sm font-semibold text-white hover:bg-[#2b3134] sm:w-[124px]"
          >
            <RefreshCcw className="mr-1 size-4" />
            套用篩選
          </Button>
        </div>
      </div>
    </section>
  )
}

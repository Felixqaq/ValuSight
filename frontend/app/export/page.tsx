import Link from "next/link"

import { Button } from "@/components/ui/button"
import { getScreenerData } from "@/lib/data"
import { formatUpdatedAt } from "@/lib/utils"

export const dynamic = "force-static"

export default async function ExportPage() {
  const data = await getScreenerData()

  return (
    <section className="space-y-6">
      <div className="space-y-2">
        <h1 className="font-heading text-3xl font-extrabold tracking-[-0.03em]">
          匯出資料
        </h1>
        <p className="max-w-2xl text-sm text-muted-foreground">
          提供最新 `data.json` 快照下載入口。最近更新時間為{" "}
          {formatUpdatedAt(data.meta.updated_at)}。
        </p>
      </div>

      <div className="rounded-xl bg-card p-6 shadow-sm ring-1 ring-black/5">
        <div className="mb-4 text-sm text-muted-foreground">
          目前前端直接從 `public/data.json` 讀取資料，便於與後端輸出解耦。
        </div>
        <Button
          asChild
          className="h-11 rounded-xl bg-[#191c1e] px-5 text-sm font-semibold text-white hover:bg-[#2b3134]"
        >
          <Link href="/data.json">下載 data.json</Link>
        </Button>
      </div>
    </section>
  )
}

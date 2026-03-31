export const dynamic = "force-static"

export default function SettingsPage() {
  return (
    <section className="space-y-6">
      <div className="space-y-2">
        <h1 className="font-heading text-3xl font-extrabold tracking-[-0.03em]">
          設定
        </h1>
        <p className="max-w-2xl text-sm text-muted-foreground">
          目前保留為後續擴充設定頁，包含通知門檻、預設篩選條件與匯出偏好。
        </p>
      </div>

      <div className="rounded-xl bg-card p-6 shadow-sm ring-1 ring-black/5">
        <div className="text-sm leading-7 text-muted-foreground">
          此頁已建立路由與版型骨架，避免側欄導覽導向 404。後續可直接擴充實際設定表單。
        </div>
      </div>
    </section>
  )
}

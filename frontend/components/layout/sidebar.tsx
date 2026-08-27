"use client"

import Link from "next/link"
import { usePathname } from "next/navigation"
import {
  Download,
  Flame,
  LayoutDashboard,
  Settings,
} from "lucide-react"

import { cn } from "@/lib/utils"

const primaryNavigationItems = [
  {
    href: "/",
    label: "市場總覽",
    icon: LayoutDashboard,
  },
  {
    href: "/social",
    label: "社群熱度",
    icon: Flame,
  },
]

const utilityNavigationItems = [
  {
    href: "/settings",
    label: "條件設定",
    icon: Settings,
  },
  {
    href: "/export",
    label: "資料匯出",
    icon: Download,
  },
]

function SidebarLink({
  href,
  label,
  pathname,
  icon: Icon,
}: {
  href: string
  label: string
  pathname: string
  icon: typeof LayoutDashboard
}) {
  const isActive = pathname === href

  return (
    <Link
      href={href}
      className={cn(
        "group relative flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-all",
        isActive
          ? "bg-card text-foreground shadow-sm ring-1 ring-black/5 dark:ring-white/10"
          : "text-muted-foreground hover:bg-card/70 hover:text-foreground"
      )}
    >
      <span
        className={cn(
          "absolute top-1/2 left-0 h-5 w-0.5 -translate-y-1/2 rounded-full transition-opacity",
          isActive ? "bg-foreground opacity-100" : "opacity-0 group-hover:opacity-40"
        )}
      />
      <Icon className="size-[17px]" strokeWidth={1.9} />
      <span>{label}</span>
    </Link>
  )
}

export function Sidebar() {
  const pathname = usePathname()

  return (
    <aside className="fixed inset-y-0 left-0 z-40 hidden w-64 border-r border-sidebar-border bg-sidebar px-4 py-4 lg:flex lg:flex-col">
      <div className="mb-6 rounded-2xl border border-border bg-card/75 p-3 shadow-sm ring-1 ring-black/5 dark:ring-white/10">
        <div className="flex items-center gap-3">
          <div className="flex size-10 items-center justify-center rounded-xl bg-[#191c1e] text-[12px] font-bold tracking-[0.16em] text-white dark:bg-white dark:text-[#10161f]">
            VI
          </div>
          <div className="min-w-0">
            <div className="font-heading text-[18px] font-bold tracking-[-0.03em] text-foreground">
              Value Intel
            </div>
            <div className="mt-0.5 text-[11px] font-medium tracking-[0.12em] text-muted-foreground uppercase">
              Taiwan Deep Value
            </div>
          </div>
        </div>
      </div>

      <div className="px-2 text-[11px] font-semibold tracking-[0.14em] text-muted-foreground uppercase">
        Navigation
      </div>
      <nav className="mt-2 flex flex-col gap-1">
        {primaryNavigationItems.map((item) => (
          <SidebarLink
            key={item.href}
            href={item.href}
            label={item.label}
            pathname={pathname}
            icon={item.icon}
          />
        ))}
      </nav>

      <div className="mt-auto">
        <div className="mb-2 px-2 text-[11px] font-semibold tracking-[0.14em] text-muted-foreground uppercase">
          Tools
        </div>
        <nav className="flex flex-col gap-1">
          {utilityNavigationItems.map((item) => (
            <SidebarLink
              key={item.href}
              href={item.href}
              label={item.label}
              pathname={pathname}
              icon={item.icon}
            />
          ))}
        </nav>
      </div>
    </aside>
  )
}

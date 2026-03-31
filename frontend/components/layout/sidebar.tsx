"use client"

import Link from "next/link"
import { usePathname } from "next/navigation"
import {
  Download,
  Filter,
  LayoutDashboard,
  Settings,
} from "lucide-react"

import { cn } from "@/lib/utils"

const navigationItems = [
  {
    href: "/overview",
    label: "概覽",
    icon: LayoutDashboard,
  },
  {
    href: "/",
    label: "篩選器",
    icon: Filter,
  },
  {
    href: "/settings",
    label: "設定",
    icon: Settings,
  },
  {
    href: "/export",
    label: "匯出資料",
    icon: Download,
  },
]

export function Sidebar() {
  const pathname = usePathname()

  return (
    <aside className="fixed inset-y-0 left-0 z-40 hidden w-64 border-r border-sidebar-border bg-sidebar px-4 py-4 lg:flex lg:flex-col">
      <div className="mb-8 border-b border-white/60 pb-6">
        <div className="font-heading text-[20px] font-bold tracking-[-0.02em] text-[#0f172a]">
          Value Intel
        </div>
        <div className="mt-1 text-[12px] font-medium tracking-[0.08em] text-muted-foreground uppercase">
          Institutional Terminal
        </div>
      </div>

      <nav className="flex flex-col gap-1">
        {navigationItems.map((item) => {
          const Icon = item.icon
          const isActive = pathname === item.href

          return (
            <Link
              key={item.href}
              href={item.href}
              className={cn(
                "flex items-center gap-3 rounded-lg px-4 py-3 text-[16px] transition-colors",
                isActive
                  ? "bg-white text-[#0f172a] shadow-sm"
                  : "text-muted-foreground hover:bg-white/60 hover:text-[#0f172a]"
              )}
            >
              <Icon className="size-[18px]" strokeWidth={1.9} />
              <span>{item.label}</span>
            </Link>
          )
        })}
      </nav>
    </aside>
  )
}

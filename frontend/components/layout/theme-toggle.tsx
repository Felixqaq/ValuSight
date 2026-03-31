"use client"

import { useEffect, useState } from "react"
import { MoonStar, SunMedium } from "lucide-react"

const themeStorageKey = "value-intel-theme"

function getInitialTheme() {
  if (typeof window === "undefined") {
    return false
  }

  const stored = window.localStorage.getItem(themeStorageKey)
  const prefersDark = window.matchMedia("(prefers-color-scheme: dark)").matches

  return stored ? stored === "dark" : prefersDark
}

export function ThemeToggle() {
  const [isDark, setIsDark] = useState(getInitialTheme)

  useEffect(() => {
    document.documentElement.classList.toggle("dark", isDark)
    window.localStorage.setItem(themeStorageKey, isDark ? "dark" : "light")
  }, [isDark])

  function handleToggle() {
    const nextIsDark = !isDark
    setIsDark(nextIsDark)
  }

  return (
    <button
      type="button"
      onClick={handleToggle}
      className="inline-flex size-9 items-center justify-center rounded-full border border-border bg-white/70 text-foreground transition hover:bg-white dark:bg-card/80 dark:hover:bg-card"
      aria-label={isDark ? "切換為淺色模式" : "切換為暗色模式"}
    >
      {isDark ? (
        <SunMedium className="size-[18px]" strokeWidth={1.9} />
      ) : (
        <MoonStar className="size-[18px]" strokeWidth={1.9} />
      )}
    </button>
  )
}

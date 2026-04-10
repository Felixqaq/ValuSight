"use client"

import { useEffect, useSyncExternalStore } from "react"
import { Contrast, MoonStar, SunMedium } from "lucide-react"

const themeStorageKey = "value-intel-theme"
const darkModeQuery = "(prefers-color-scheme: dark)"
const themeChangeEvent = "value-intel-theme-change"

type ThemeMode = "dark" | "light"

function getPreferredTheme() {
  const stored = window.localStorage.getItem(themeStorageKey)
  const prefersDark = window.matchMedia(darkModeQuery).matches

  return stored ? stored === "dark" : prefersDark
}

function getThemeSnapshot(): ThemeMode {
  return getPreferredTheme() ? "dark" : "light"
}

function getServerThemeSnapshot(): ThemeMode | null {
  return null
}

function subscribe(onStoreChange: () => void) {
  if (typeof window === "undefined") {
    return () => undefined
  }

  const mediaQuery = window.matchMedia(darkModeQuery)
  const handleChange = () => onStoreChange()

  window.addEventListener("storage", handleChange)
  window.addEventListener(themeChangeEvent, handleChange)
  mediaQuery.addEventListener("change", handleChange)

  return () => {
    window.removeEventListener("storage", handleChange)
    window.removeEventListener(themeChangeEvent, handleChange)
    mediaQuery.removeEventListener("change", handleChange)
  }
}

export function ThemeToggle() {
  const theme = useSyncExternalStore(subscribe, getThemeSnapshot, getServerThemeSnapshot)
  const mounted = theme !== null
  const isDark = theme === "dark"

  useEffect(() => {
    if (!mounted) {
      return
    }

    document.documentElement.classList.toggle("dark", isDark)
  }, [isDark, mounted])

  function handleToggle() {
    if (!mounted) {
      return
    }

    const nextIsDark = !isDark
    window.localStorage.setItem(themeStorageKey, nextIsDark ? "dark" : "light")
    document.documentElement.classList.toggle("dark", nextIsDark)
    window.dispatchEvent(new Event(themeChangeEvent))
  }

  return (
    <button
      type="button"
      onClick={handleToggle}
      className="inline-flex size-9 items-center justify-center rounded-full border border-border bg-card/70 text-foreground transition hover:bg-card dark:border-white/10 dark:bg-card/80 dark:hover:bg-card"
      aria-label={mounted ? (isDark ? "切換為淺色模式" : "切換為暗色模式") : "切換主題"}
    >
      {!mounted ? (
        <Contrast className="size-[18px]" strokeWidth={1.9} />
      ) : isDark ? (
        <SunMedium className="size-[18px]" strokeWidth={1.9} />
      ) : (
        <MoonStar className="size-[18px]" strokeWidth={1.9} />
      )}
    </button>
  )
}

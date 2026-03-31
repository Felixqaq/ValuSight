import "server-only"

import { readFile } from "node:fs/promises"
import path from "node:path"
import { cache } from "react"

import type { ScreenerData } from "@/lib/types"

const dataFilePath = path.join(process.cwd(), "public", "data.json")

export const getScreenerData = cache(async (): Promise<ScreenerData> => {
  const raw = await readFile(dataFilePath, "utf8")
  return JSON.parse(raw) as ScreenerData
})

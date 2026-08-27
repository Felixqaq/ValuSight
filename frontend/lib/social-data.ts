import "server-only"

import { readFile } from "node:fs/promises"
import path from "node:path"

import type { SocialData } from "@/lib/social-types"

const socialFilePath = path.join(process.cwd(), "public", "social.json")

function isMissingFileError(error: unknown): boolean {
  return (
    typeof error === "object" &&
    error !== null &&
    (error as NodeJS.ErrnoException).code === "ENOENT"
  )
}

/**
 * Reads the social snapshot produced by `python -m src.social_main`.
 *
 * The snapshot is optional: builds that only ran the screener pipeline still
 * need to succeed, so a missing file resolves to `null` and the page renders
 * its empty state.
 */
export async function getSocialData(): Promise<SocialData | null> {
  try {
    const raw = await readFile(socialFilePath, "utf8")
    return JSON.parse(raw) as SocialData
  } catch (error) {
    if (isMissingFileError(error)) {
      return null
    }
    throw error
  }
}

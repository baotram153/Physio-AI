"use client"

import { useMemo, useSyncExternalStore } from "react"

import {
  browserStorage,
  DRAFTS_CHANGED_EVENT,
  pendingDrafts,
} from "@/lib/feedback-drafts"

function subscribe(onChange: () => void): () => void {
  window.addEventListener(DRAFTS_CHANGED_EVENT, onChange)
  // Another tab of the app queued or sent a log.
  window.addEventListener("storage", onChange)
  return () => {
    window.removeEventListener(DRAFTS_CHANGED_EVENT, onChange)
    window.removeEventListener("storage", onChange)
  }
}

/**
 * Plan items with a log saved on this device and waiting to be sent today
 * (plan §5: an explicit offline/pending state, so a queued log never looks
 * like an unlogged exercise).
 */
export function usePendingDraftIds(today: string | undefined): ReadonlySet<string> {
  const snapshot = useSyncExternalStore(
    subscribe,
    () => {
      const storage = browserStorage()
      if (!storage || !today) return ""
      return pendingDrafts(storage, today)
        .map((draft) => draft.planItemId)
        .sort()
        .join(",")
    },
    () => "",
  )
  return useMemo(() => new Set(snapshot ? snapshot.split(",") : []), [snapshot])
}

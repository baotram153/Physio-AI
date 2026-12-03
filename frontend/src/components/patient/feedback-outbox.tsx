"use client"

import { useQueryClient } from "@tanstack/react-query"
import { useEffect, useRef } from "react"
import { toast } from "sonner"

import { apiPut } from "@/lib/api-client/client"
import { copy } from "@/lib/copy"
import {
  browserStorage,
  clearDraft,
  expirePendingDrafts,
  hasPendingDrafts,
  outboxAction,
  pendingDrafts,
} from "@/lib/feedback-drafts"
import { fetchToday, patientKeys } from "@/lib/patient-queries"

const RETRY_INTERVAL_MS = 60_000

/**
 * Re-sends feedback logs that were saved while offline (plan §5 "Offline
 * patient"): on mount, whenever the browser comes back online or the app
 * returns to the foreground, and once a minute while a log is queued.
 *
 * The patient-local day is always re-read from the server first — never a
 * cached one — and each log is replayed with the day it was saved on as
 * `expected_date`, so a log can never be recorded on a different day.
 * Queued logs from earlier days, and logs the server definitively refuses,
 * are dropped with a notice; transient failures keep the queue intact.
 */
export function FeedbackOutbox() {
  const queryClient = useQueryClient()
  const flushing = useRef(false)

  useEffect(() => {
    const storage = browserStorage()
    if (!storage) return

    const flush = async () => {
      if (flushing.current) return
      flushing.current = true
      let sent = 0
      let lost = 0
      try {
        const { date: today } = await queryClient.fetchQuery({
          queryKey: patientKeys.today,
          queryFn: fetchToday,
          staleTime: 0,
        })
        lost += expirePendingDrafts(storage, today)
        for (const draft of pendingDrafts(storage, today)) {
          try {
            await apiPut<"/api/v1/patients/me/feedback/{plan_item_id}">(
              `/api/v1/patients/me/feedback/${draft.planItemId}`,
              { ...draft.body, expected_date: draft.date },
            )
            clearDraft(storage, draft.planItemId)
            sent += 1
          } catch (error) {
            // Offline again, session expired, API restarting…: keep the
            // queue for the next attempt (online, foreground, timer, load).
            if (outboxAction(error, navigator.onLine) === "keep") break
            clearDraft(storage, draft.planItemId)
            lost += 1
          }
        }
      } catch {
        // The server's day could not be read (still offline / API down):
        // leave everything queued for the next attempt.
      } finally {
        flushing.current = false
        if (sent > 0) toast.success(copy.patientApp.feedback.synced)
        if (lost > 0) toast.error(copy.patientApp.feedback.notSent, { duration: 10_000 })
        if (sent + lost > 0) {
          void queryClient.invalidateQueries({ queryKey: patientKeys.today })
          void queryClient.invalidateQueries({ queryKey: patientKeys.history })
        }
      }
    }

    // A failed send doesn't always come with an `online` event (flaky data
    // while the browser still reports online, the API restarting), so also
    // retry when the app comes back to the foreground and, while anything
    // is queued, once a minute.
    const onVisible = () => {
      if (document.visibilityState === "visible" && hasPendingDrafts(storage)) {
        void flush()
      }
    }
    const timer = window.setInterval(() => {
      if (hasPendingDrafts(storage)) void flush()
    }, RETRY_INTERVAL_MS)

    void flush()
    window.addEventListener("online", flush)
    document.addEventListener("visibilitychange", onVisible)
    return () => {
      window.removeEventListener("online", flush)
      document.removeEventListener("visibilitychange", onVisible)
      window.clearInterval(timer)
    }
  }, [queryClient])

  return null
}

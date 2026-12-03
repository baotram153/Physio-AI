import { ApiError } from "@/lib/api-client/client"
import type { components } from "@/lib/api-client/schema"

/**
 * Offline draft preservation for the patient feedback sheet (plan §5
 * "Offline patient", §9 task 9).
 *
 * - While the sheet is open, edited answers are saved as a draft so a reload
 *   or a dropped connection never loses them.
 * - A Save that cannot reach the server marks the draft `pending` (queued);
 *   the patient app re-sends queued logs when the browser is back online.
 * - Every draft belongs to one patient-local day (the server's date). A
 *   queued log is replayed with that day as `expected_date`, and the server
 *   refuses it (409 day_changed) rather than recording it on another day.
 *   Queued logs from an earlier day are expired — and the patient told —
 *   instead of being sent.
 *
 * Storage is injected so the logic is unit-testable; `browserStorage()`
 * returns localStorage when it is usable.
 */

export type FeedbackBody = components["schemas"]["FeedbackLogRequest"]

export type FeedbackDraft = {
  planItemId: string
  /** The patient-local day (YYYY-MM-DD, from the API) the draft is for. */
  date: string
  body: FeedbackBody
  /** True once Save was pressed but the request could not be sent. */
  pending: boolean
  savedAt: number
}

export type DraftStorage = Pick<
  Storage,
  "getItem" | "setItem" | "removeItem" | "key" | "length"
>

const PREFIX = "physio:feedback-draft:v1:"
/** Fired on the window whenever this tab changes a draft. */
export const DRAFTS_CHANGED_EVENT = "physio:feedback-drafts-changed"

export function draftKey(planItemId: string): string {
  return `${PREFIX}${planItemId}`
}

function notifyChanged(): void {
  if (typeof window !== "undefined") {
    window.dispatchEvent(new Event(DRAFTS_CHANGED_EVENT))
  }
}

function parse(raw: string | null): FeedbackDraft | null {
  if (!raw) return null
  try {
    const value = JSON.parse(raw) as Partial<FeedbackDraft>
    if (
      typeof value.planItemId !== "string" ||
      typeof value.date !== "string" ||
      typeof value.body !== "object" ||
      value.body === null ||
      typeof value.body.completion !== "string"
    ) {
      return null
    }
    return {
      planItemId: value.planItemId,
      date: value.date,
      body: value.body,
      pending: value.pending === true,
      savedAt: typeof value.savedAt === "number" ? value.savedAt : 0,
    }
  } catch {
    return null
  }
}

/** Side-effect free read (safe inside React render / store snapshots). */
function read(storage: DraftStorage, planItemId: string): FeedbackDraft | null {
  try {
    return parse(storage.getItem(draftKey(planItemId)))
  } catch {
    return null
  }
}

export function saveDraft(storage: DraftStorage, draft: FeedbackDraft): void {
  try {
    storage.setItem(draftKey(draft.planItemId), JSON.stringify(draft))
  } catch {
    // Quota exceeded / storage disabled: drafts are best-effort.
  }
  notifyChanged()
}

export function clearDraft(storage: DraftStorage, planItemId: string): void {
  try {
    storage.removeItem(draftKey(planItemId))
  } catch {
    // Best-effort.
  }
  notifyChanged()
}

/**
 * The draft for one item on `today`, or null. Unsent answers from an earlier
 * day are stale and removed; a queued log from an earlier day is left for
 * the outbox to expire (and report); a draft dated after `today` came from a
 * fresher tab and is left alone.
 */
export function loadDraft(
  storage: DraftStorage,
  planItemId: string,
  today: string,
): FeedbackDraft | null {
  const draft = read(storage, planItemId)
  if (!draft) {
    // A corrupt entry has nothing recoverable in it.
    if (rawExists(storage, planItemId)) clearDraft(storage, planItemId)
    return null
  }
  if (draft.date === today) return draft
  if (draft.date < today && !draft.pending) clearDraft(storage, planItemId)
  return null
}

function rawExists(storage: DraftStorage, planItemId: string): boolean {
  try {
    return storage.getItem(draftKey(planItemId)) !== null
  } catch {
    return false
  }
}

function draftIds(storage: DraftStorage): string[] {
  const ids: string[] = []
  try {
    for (let i = 0; i < storage.length; i += 1) {
      const key = storage.key(i)
      if (key?.startsWith(PREFIX)) ids.push(key.slice(PREFIX.length))
    }
  } catch {
    return []
  }
  return ids
}

/** Today's queued logs, oldest first. Other days are left untouched. */
export function pendingDrafts(storage: DraftStorage, today: string): FeedbackDraft[] {
  return draftIds(storage)
    .map((id) => read(storage, id))
    .filter((draft): draft is FeedbackDraft => draft?.pending === true && draft.date === today)
    .sort((a, b) => a.savedAt - b.savedAt)
}

/** Removes queued logs from days before `today` (they can never be
 * recorded on their own day any more) and returns how many there were. */
export function expirePendingDrafts(storage: DraftStorage, today: string): number {
  let expired = 0
  for (const id of draftIds(storage)) {
    const draft = read(storage, id)
    if (draft?.pending && draft.date < today) {
      clearDraft(storage, id)
      expired += 1
    }
  }
  return expired
}

const OWNER_KEY = "physio:feedback-drafts-owner:v1"

/**
 * Drafts on this device belong to the last user who signed in here (via the
 * login page or an accepted invitation). On sign-in, drafts left by anyone
 * else — a different user whose session expired instead of signing out, or
 * drafts with no recorded owner — are discarded, never replayed under the
 * new session, and the new user becomes the owner.
 */
export function claimDrafts(storage: DraftStorage, userId: string): void {
  let owner: string | null = null
  try {
    owner = storage.getItem(OWNER_KEY)
  } catch {
    return
  }
  // Drafts with no recorded owner are treated as someone else's too.
  if (owner !== userId) clearAllDrafts(storage)
  try {
    storage.setItem(OWNER_KEY, userId)
  } catch {
    // Best-effort.
  }
}

/** Whether any log (of any day) is queued on this device. */
export function hasPendingDrafts(storage: DraftStorage): boolean {
  return draftIds(storage).some((id) => read(storage, id)?.pending === true)
}

/** Removes every feedback draft (sign-out on a shared device). */
export function clearAllDrafts(storage: DraftStorage): void {
  for (const id of draftIds(storage)) {
    try {
      storage.removeItem(draftKey(id))
    } catch {
      // Best-effort.
    }
  }
  notifyChanged()
}

let probed: DraftStorage | null | undefined

/** localStorage, when the browser allows it (private modes may throw).
 * Probed once per page: a write probe fires `storage` events in other tabs,
 * so it must not run on every read. */
export function browserStorage(): DraftStorage | null {
  if (typeof window === "undefined") return null
  if (probed !== undefined) return probed
  try {
    const storage = window.localStorage
    const probe = `${PREFIX}probe`
    storage.setItem(probe, "1")
    storage.removeItem(probe)
    probed = storage
  } catch {
    probed = null
  }
  return probed
}

/** True when a failed request never reached the server (offline / network
 * drop) — `fetch` rejects with a TypeError on network failure. */
export function isNetworkFailure(error: unknown, online: boolean): boolean {
  return !online || error instanceof TypeError
}

/**
 * What to do with a queued log whose resend failed: keep it for the next
 * attempt unless the server *definitively* refused it — the item is gone
 * (404), the plan or day changed (409), or the body is invalid (422).
 * Everything else (offline, 401 expired session, 403, 408, 429, 5xx while
 * the API restarts) is transient, so the log is kept.
 */
export function outboxAction(error: unknown, online: boolean): "keep" | "drop" {
  if (isNetworkFailure(error, online)) return "keep"
  if (error instanceof ApiError && [404, 409, 422].includes(error.status)) return "drop"
  return "keep"
}

import { beforeEach, describe, expect, it } from "vitest"

import { ApiError } from "./api-client/client"
import {
  claimDrafts,
  clearAllDrafts,
  draftKey,
  expirePendingDrafts,
  hasPendingDrafts,
  isNetworkFailure,
  loadDraft,
  outboxAction,
  pendingDrafts,
  saveDraft,
  type DraftStorage,
  type FeedbackDraft,
} from "./feedback-drafts"

class MemoryStorage implements DraftStorage {
  private map = new Map<string, string>()
  get length() {
    return this.map.size
  }
  key(index: number) {
    return [...this.map.keys()][index] ?? null
  }
  getItem(key: string) {
    return this.map.get(key) ?? null
  }
  setItem(key: string, value: string) {
    this.map.set(key, value)
  }
  removeItem(key: string) {
    this.map.delete(key)
  }
}

function draft(overrides: Partial<FeedbackDraft> = {}): FeedbackDraft {
  return {
    planItemId: "item-1",
    date: "2026-12-03",
    body: { completion: "FULL", difficulty: 3 },
    pending: false,
    savedAt: 1,
    ...overrides,
  }
}

describe("feedback drafts", () => {
  let storage: MemoryStorage
  beforeEach(() => {
    storage = new MemoryStorage()
  })

  it("survives a reload (round-trips through storage)", () => {
    saveDraft(storage, draft())
    expect(loadDraft(storage, "item-1", "2026-12-03")).toEqual(draft())
  })

  it("drops unsent answers from an earlier day but keeps a queued log for the outbox", () => {
    saveDraft(storage, draft({ planItemId: "answers", date: "2026-12-02" }))
    saveDraft(storage, draft({ planItemId: "queued", date: "2026-12-02", pending: true }))
    expect(loadDraft(storage, "answers", "2026-12-03")).toBeNull()
    expect(storage.getItem(draftKey("answers"))).toBeNull()
    expect(loadDraft(storage, "queued", "2026-12-03")).toBeNull()
    expect(storage.getItem(draftKey("queued"))).not.toBeNull()
  })

  it("leaves a draft from a later day alone (a fresher tab wrote it)", () => {
    saveDraft(storage, draft({ date: "2026-12-04", pending: true }))
    expect(loadDraft(storage, "item-1", "2026-12-03")).toBeNull()
    expect(pendingDrafts(storage, "2026-12-03")).toEqual([])
    expect(expirePendingDrafts(storage, "2026-12-03")).toBe(0)
    expect(storage.getItem(draftKey("item-1"))).not.toBeNull()
  })

  it("discards corrupt drafts", () => {
    storage.setItem(draftKey("item-1"), "{not json")
    expect(loadDraft(storage, "item-1", "2026-12-03")).toBeNull()
    storage.setItem(draftKey("item-2"), JSON.stringify({ planItemId: "item-2" }))
    expect(loadDraft(storage, "item-2", "2026-12-03")).toBeNull()
    expect(storage.length).toBe(0)
  })

  it("lists only today's queued logs, oldest first, without touching other days", () => {
    saveDraft(storage, draft({ planItemId: "a", pending: true, savedAt: 20 }))
    saveDraft(storage, draft({ planItemId: "b", pending: true, savedAt: 10 }))
    saveDraft(storage, draft({ planItemId: "c", pending: false }))
    saveDraft(storage, draft({ planItemId: "d", pending: true, date: "2026-12-01" }))
    storage.setItem("unrelated", "keep me")

    const pending = pendingDrafts(storage, "2026-12-03")
    expect(pending.map((d) => d.planItemId)).toEqual(["b", "a"])
    expect(storage.getItem(draftKey("d"))).not.toBeNull()
    expect(storage.getItem("unrelated")).toBe("keep me")
  })

  it("expires queued logs from earlier days and counts them", () => {
    saveDraft(storage, draft({ planItemId: "old", pending: true, date: "2026-12-01" }))
    saveDraft(storage, draft({ planItemId: "unsent", date: "2026-12-01" }))
    saveDraft(storage, draft({ planItemId: "today", pending: true }))
    expect(expirePendingDrafts(storage, "2026-12-03")).toBe(1)
    expect(storage.getItem(draftKey("old"))).toBeNull()
    expect(pendingDrafts(storage, "2026-12-03").map((d) => d.planItemId)).toEqual(["today"])
  })

  it("discards another user's drafts on sign-in, keeps the same user's", () => {
    // Drafts with no recorded owner are not adopted.
    saveDraft(storage, draft({ planItemId: "unowned", pending: true }))
    claimDrafts(storage, "patient-a")
    expect(hasPendingDrafts(storage)).toBe(false)

    saveDraft(storage, draft({ planItemId: "a", pending: true }))
    claimDrafts(storage, "patient-a")
    expect(pendingDrafts(storage, "2026-12-03")).toHaveLength(1)
    expect(hasPendingDrafts(storage)).toBe(true)

    claimDrafts(storage, "patient-b")
    expect(pendingDrafts(storage, "2026-12-03")).toEqual([])
    expect(hasPendingDrafts(storage)).toBe(false)
  })

  it("clears every draft on sign-out, leaving other keys", () => {
    saveDraft(storage, draft({ planItemId: "a" }))
    saveDraft(storage, draft({ planItemId: "b", pending: true }))
    storage.setItem("unrelated", "keep me")
    clearAllDrafts(storage)
    expect(storage.length).toBe(1)
    expect(storage.getItem("unrelated")).toBe("keep me")
  })

  it("tolerates storage that throws", () => {
    const broken: DraftStorage = {
      length: 0,
      key: () => {
        throw new Error("denied")
      },
      getItem: () => {
        throw new Error("denied")
      },
      setItem: () => {
        throw new Error("quota")
      },
      removeItem: () => {
        throw new Error("denied")
      },
    }
    expect(() => saveDraft(broken, draft())).not.toThrow()
    expect(loadDraft(broken, "item-1", "2026-12-03")).toBeNull()
    expect(pendingDrafts(broken, "2026-12-03")).toEqual([])
  })

  it("treats offline and fetch TypeErrors as network failures", () => {
    expect(isNetworkFailure(new TypeError("Failed to fetch"), true)).toBe(true)
    expect(isNetworkFailure(new Error("409"), false)).toBe(true)
    expect(isNetworkFailure(new Error("409"), true)).toBe(false)
  })

  it.each([404, 409, 422])("drops a queued log the server definitively refused (%i)", (status) => {
    expect(outboxAction(new ApiError(status, "refused"), true)).toBe("drop")
  })

  it.each([401, 403, 408, 429, 500, 502, 503])(
    "keeps a queued log on a transient or fixable failure (%i)",
    (status) => {
      expect(outboxAction(new ApiError(status, "later"), true)).toBe("keep")
    },
  )

  it("keeps a queued log while offline, even for a refusal-shaped error", () => {
    expect(outboxAction(new TypeError("Failed to fetch"), true)).toBe("keep")
    expect(outboxAction(new ApiError(409, "x"), false)).toBe("keep")
    expect(outboxAction(new Error("unknown"), true)).toBe("keep")
  })
})

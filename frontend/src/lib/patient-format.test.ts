import { describe, expect, it } from "vitest"

import {
  dayIntensity,
  formatCalendarDate,
  formatDosage,
  formatInstant,
  itemsByWeekday,
  weekdayName,
  weekdayOf,
} from "./patient-format"
import { fill } from "./template"

describe("fill", () => {
  it("replaces known placeholders and keeps unknown ones visible", () => {
    expect(fill("{done} of {total} done", { done: 2, total: 4 })).toBe("2 of 4 done")
    expect(fill("Hi {name}", {})).toBe("Hi {name}")
  })
})

describe("formatDosage", () => {
  it("formats sets × reps with optional hold, rest and sessions", () => {
    expect(
      formatDosage({ sets: 3, reps: 12, hold_seconds: 5, rest_seconds: 45 }),
    ).toBe("3 × 12 · 5s hold · 45s rest")
    expect(formatDosage({ sets: 2, reps: 10, rest_seconds: 60 }, { includeRest: false })).toBe(
      "2 × 10",
    )
    expect(
      formatDosage({ sets: 1, reps: 5, rest_seconds: 0, sessions_per_day: 2 }),
    ).toBe("1 × 5 · 2× a day")
    expect(formatDosage(null)).toBe("")
  })
})

describe("formatCalendarDate", () => {
  it("never shifts the server's calendar day", () => {
    // Rendered in UTC: the same string in every viewer timezone.
    expect(formatCalendarDate("2026-12-06")).toBe("Sunday, December 6")
    expect(formatCalendarDate("2026-01-01", { month: "short", day: "numeric" })).toBe(
      "Jan 1",
    )
    expect(formatCalendarDate("garbage")).toBe("garbage")
  })
})

describe("itemsByWeekday", () => {
  it("groups items into Monday-first days without duplicates", () => {
    const a = { id: "a", schedule_days: [0, 2, 2] }
    const b = { id: "b", schedule_days: [2, 6, 9] }
    const week = itemsByWeekday([a, b])
    expect(week.map((day) => day.map((item) => item.id))).toEqual([
      ["a"],
      [],
      ["a", "b"],
      [],
      [],
      [],
      ["b"],
    ])
  })
})

describe("dayIntensity", () => {
  it("weights full, partial and skipped sessions", () => {
    expect(dayIntensity({ full: 0, partial: 0, skipped: 0 })).toBe(0)
    expect(dayIntensity({ full: 2, partial: 0, skipped: 0 })).toBe(1)
    expect(dayIntensity({ full: 1, partial: 1, skipped: 0 })).toBe(0.75)
    expect(dayIntensity({ full: 0, partial: 0, skipped: 2 })).toBe(0)
  })
})

describe("formatInstant", () => {
  it("uses the patient's zone, not the device's", () => {
    // 02:00 UTC on Dec 7 is still Dec 6 in New York.
    expect(formatInstant("2026-12-07T02:00:00Z", "America/New_York")).toBe(
      "December 6, 2026",
    )
    expect(formatInstant("2026-12-07T02:00:00Z", "UTC")).toBe("December 7, 2026")
    expect(formatInstant("2026-12-07T02:00:00Z", "Not/AZone")).toBe("December 7, 2026")
  })
})

describe("weekdays", () => {
  it("maps server dates to Monday-first indexes", () => {
    expect(weekdayOf("2026-11-30")).toBe(0)
    expect(weekdayOf("2026-12-06")).toBe(6)
    expect(weekdayName(0)).toBe("Monday")
    expect(weekdayName(6)).toBe("Sunday")
  })
})

import { describe, expect, it } from "vitest"

import { localIsoDate, localIsoDateInDays, weekdayNames } from "./dates"

describe("weekdayNames", () => {
  it("names days in week order (0 = Monday)", () => {
    expect(weekdayNames([4, 0, 2])).toBe("Mon, Wed, Fri")
    expect(weekdayNames([6])).toBe("Sun")
    expect(weekdayNames([1, 2, 3, 4, 5, 6])).toBe("Tue, Wed, Thu, Fri, Sat, Sun")
  })

  it("handles empty and duplicate input", () => {
    expect(weekdayNames([])).toBe("")
    expect(weekdayNames([2, 2])).toBe("Wed")
  })
})

describe("local calendar dates", () => {
  it("formats the local calendar day, not the UTC one", () => {
    // 00:30 local: in any zone east of UTC this is still the previous UTC day,
    // which is exactly where toISOString() goes wrong.
    expect(localIsoDate(new Date(2026, 11, 3, 0, 30))).toBe("2026-12-03")
    expect(localIsoDate(new Date(2026, 11, 3, 23, 30))).toBe("2026-12-03")
  })

  it("adds whole days across month and year boundaries", () => {
    expect(localIsoDateInDays(28, new Date(2026, 11, 3, 2, 30))).toBe("2026-12-31")
    expect(localIsoDateInDays(28, new Date(2026, 11, 20, 23, 59))).toBe("2027-01-17")
  })
})

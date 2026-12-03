import type { components } from "@/lib/api-client/schema"
import { copy } from "@/lib/copy"
import { fill } from "@/lib/template"

type PlanDosage = components["schemas"]["PlanDosage"]

/** Patient-facing dosage line, e.g. "3 × 12 · 5s hold · 45s rest". */
export function formatDosage(
  dosage: PlanDosage | null | undefined,
  { includeRest = true }: { includeRest?: boolean } = {},
): string {
  if (!dosage) return ""
  const labels = copy.patientApp.dosage
  const parts = [fill(labels.setsReps, { sets: dosage.sets, reps: dosage.reps })]
  if (dosage.hold_seconds) {
    parts.push(fill(labels.hold, { seconds: dosage.hold_seconds }))
  }
  if (includeRest && dosage.rest_seconds) {
    parts.push(fill(labels.rest, { seconds: dosage.rest_seconds }))
  }
  if (dosage.sessions_per_day && dosage.sessions_per_day > 1) {
    parts.push(fill(labels.sessionsPerDay, { count: dosage.sessions_per_day }))
  }
  return parts.join(" · ")
}

/**
 * Formats a server calendar date ("YYYY-MM-DD", already the patient-local
 * day) for display. It is rendered in UTC on purpose: the string names a
 * day, not an instant, so the viewer's own timezone must not shift it.
 */
export function formatCalendarDate(
  isoDate: string,
  options: Intl.DateTimeFormatOptions = {
    weekday: "long",
    month: "long",
    day: "numeric",
  },
): string {
  const [year, month, day] = isoDate.split("-").map(Number)
  if (!year || !month || !day) return isoDate
  return new Intl.DateTimeFormat("en", { ...options, timeZone: "UTC" }).format(
    new Date(Date.UTC(year, month - 1, day)),
  )
}

/** Formats an instant (ISO timestamp) as a date in the patient's timezone —
 * the zone the API reports, never the viewer's device zone. */
export function formatInstant(
  iso: string,
  timeZone: string,
  options: Intl.DateTimeFormatOptions = { month: "long", day: "numeric", year: "numeric" },
): string {
  const instant = new Date(iso)
  if (Number.isNaN(instant.getTime())) return iso
  try {
    return new Intl.DateTimeFormat("en", { ...options, timeZone }).format(instant)
  } catch {
    // Unknown zone name in this browser: fall back to UTC rather than fail.
    return new Intl.DateTimeFormat("en", { ...options, timeZone: "UTC" }).format(instant)
  }
}

/** The plan's weekday index (0 = Monday … 6 = Sunday) of a server date. */
export function weekdayOf(isoDate: string): number {
  const [year, month, day] = isoDate.split("-").map(Number)
  return (new Date(Date.UTC(year, month - 1, day)).getUTCDay() + 6) % 7
}

/** Long weekday name for a plan weekday index (0 = Monday). */
export function weekdayName(index: number): string {
  // 2024-01-01 was a Monday.
  return new Intl.DateTimeFormat("en", { weekday: "long", timeZone: "UTC" }).format(
    new Date(Date.UTC(2024, 0, 1 + index)),
  )
}

/** Groups plan items by weekday (0 = Monday … 6 = Sunday), keeping order. */
export function itemsByWeekday<T extends { schedule_days: number[] }>(
  items: readonly T[],
): T[][] {
  const week: T[][] = [[], [], [], [], [], [], []]
  for (const item of items) {
    for (const day of new Set(item.schedule_days)) {
      if (day >= 0 && day <= 6) week[day].push(item)
    }
  }
  return week
}

/** Heat-strip intensity for one History day: 0 = nothing logged … 1 = every
 * logged session done in full. Skips count as logged-but-not-done. */
export function dayIntensity(day: {
  full: number
  partial: number
  skipped: number
}): number {
  const logged = day.full + day.partial + day.skipped
  if (logged === 0) return 0
  return (day.full + day.partial * 0.5) / logged
}

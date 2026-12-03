import { copy } from "@/lib/copy"

/**
 * Calendar-date helpers for `<input type="date">` values (YYYY-MM-DD).
 *
 * These work in the viewer's LOCAL calendar. `Date#toISOString()` converts to
 * UTC first, which shifts the day for anyone east of UTC early in their day
 * (or west of UTC late in it) — never use it to build a calendar date.
 */

/** The local calendar date of `date` as YYYY-MM-DD. */
export function localIsoDate(date: Date): string {
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, "0")
  const day = String(date.getDate()).padStart(2, "0")
  return `${year}-${month}-${day}`
}

/**
 * A weekly schedule (0 = Monday … 6 = Sunday, the API's PlanItem model) as
 * short day names in week order, e.g. [4, 0, 2] → "Mon, Wed, Fri".
 */
export function weekdayNames(days: readonly number[]): string {
  const names = copy.plans.review.items.daysShort
  return [...new Set(days)]
    .sort((a, b) => a - b)
    .map((day) => names[day] ?? String(day))
    .join(", ")
}

/** The local calendar date `days` days after `from`, as YYYY-MM-DD. */
export function localIsoDateInDays(days: number, from: Date = new Date()): string {
  const date = new Date(from.getFullYear(), from.getMonth(), from.getDate() + days)
  return localIsoDate(date)
}

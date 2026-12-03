import { CalendarClockIcon, PauseCircleIcon } from "lucide-react"

import type { components } from "@/lib/api-client/schema"
import { copy } from "@/lib/copy"

type PlanSummary = components["schemas"]["PatientPlanSummary"]

/**
 * The plan-state banners shared by Today, Plan and the exercise player
 * (plan §5): "program paused" (logging disabled) and "time to check in"
 * once the review date has passed — plans never auto-expire.
 */
export function PlanBanners({
  plan,
  reviewDue,
}: {
  plan: PlanSummary | null | undefined
  reviewDue: boolean
}) {
  if (!plan) return null
  const paused = plan.status === "PAUSED"
  if (!paused && !reviewDue) return null
  return (
    <div className="grid gap-3">
      {paused && (
        <div
          role="status"
          className="flex gap-3 rounded-xl border border-warning/30 bg-warning/10 p-4"
        >
          <PauseCircleIcon className="mt-0.5 size-5 shrink-0 text-warning" aria-hidden="true" />
          <div>
            <p className="font-medium">{copy.patientApp.banners.paused.title}</p>
            <p className="text-sm text-text-secondary">
              {copy.patientApp.banners.paused.body}
            </p>
          </div>
        </div>
      )}
      {reviewDue && (
        <div
          role="status"
          className="flex gap-3 rounded-xl border border-primary/25 bg-primary/8 p-4"
        >
          <CalendarClockIcon className="mt-0.5 size-5 shrink-0 text-primary" aria-hidden="true" />
          <div>
            <p className="font-medium">{copy.patientApp.banners.reviewDue.title}</p>
            <p className="text-sm text-text-secondary">
              {copy.patientApp.banners.reviewDue.body}
            </p>
          </div>
        </div>
      )}
    </div>
  )
}

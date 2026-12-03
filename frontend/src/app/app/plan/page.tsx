"use client"

import { useQuery } from "@tanstack/react-query"
import { ChevronRightIcon, SproutIcon } from "lucide-react"
import Link from "next/link"

import { ExerciseIllustration } from "@/components/exercise-illustrations/exercise-illustration"
import { PlanBanners } from "@/components/patient/plan-banners"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import { copy } from "@/lib/copy"
import {
  formatCalendarDate,
  formatDosage,
  formatInstant,
  itemsByWeekday,
  weekdayName,
  weekdayOf,
} from "@/lib/patient-format"
import { fetchPlan, patientKeys } from "@/lib/patient-queries"
import { fill } from "@/lib/template"
import { cn } from "@/lib/utils"

const t = copy.patientApp.plan
/**
 * Plan tab (plan §6.2): the full approved plan grouped by weekday, the
 * review-date banner, and the clinician attribution ("approved by … on …").
 */
export default function PatientPlanPage() {
  const plan = useQuery({ queryKey: patientKeys.plan, queryFn: fetchPlan })

  if (plan.isLoading) {
    return (
      <div className="grid gap-4" aria-busy="true">
        <Skeleton className="h-9 w-40" />
        <Skeleton className="h-5 w-64" />
        {[0, 1, 2].map((key) => (
          <Skeleton key={key} className="h-28 w-full rounded-xl" />
        ))}
      </div>
    )
  }
  if (plan.isError || !plan.data) {
    return (
      <Card>
        <CardContent className="grid gap-4 pt-6">
          <p>{copy.patientApp.loadFailed}</p>
          <Button className="justify-self-start" onClick={() => void plan.refetch()}>
            {copy.common.actions.retry}
          </Button>
        </CardContent>
      </Card>
    )
  }

  const data = plan.data
  const summary = data.plan
  const todayIndex = weekdayOf(data.today)
  const week = itemsByWeekday(data.items)
  const short = { month: "long", day: "numeric", year: "numeric" } as const

  return (
    <main className="grid gap-6">
      <header>
        <h1 className="text-display-2 text-foreground">{t.title}</h1>
        {summary?.approved_at && (
          <p className="mt-1 text-text-secondary">
            {summary.approved_by_name
              ? fill(t.approvedBy, {
                  name: summary.approved_by_name,
                  date: formatInstant(summary.approved_at, data.timezone, short),
                })
              : fill(t.approvedOn, {
                  date: formatInstant(summary.approved_at, data.timezone, short),
                })}
          </p>
        )}
        {summary?.review_date && (
          <p className="text-sm text-text-secondary">
            {fill(t.reviewOn, { date: formatCalendarDate(summary.review_date, short) })}
          </p>
        )}
      </header>

      <PlanBanners plan={summary} reviewDue={data.review_due} />

      {!summary ? (
        <Card className="glass-strong">
          <CardContent className="grid gap-3 py-8 text-center">
            <SproutIcon className="mx-auto size-10 text-primary" aria-hidden="true" />
            <h2 className="text-display-3">{copy.patientApp.empty.title}</h2>
            <p className="mx-auto max-w-md text-text-secondary">
              {copy.patientApp.empty.body}
            </p>
          </CardContent>
        </Card>
      ) : (
        <section className="grid gap-3" aria-labelledby="plan-week">
          <h2 id="plan-week" className="text-title">
            {t.byDay}
          </h2>
          <ol className="grid gap-3">
            {week.map((items, index) => (
              <li
                key={index}
                className={cn(
                  "glass rounded-xl p-4",
                  index === todayIndex && "ring-2 ring-primary/40",
                )}
                aria-current={index === todayIndex ? "date" : undefined}
              >
                <div className="flex items-baseline justify-between gap-2">
                  <h3 className="font-medium">{weekdayName(index)}</h3>
                  {index === todayIndex && (
                    <span className="text-xs font-medium tracking-wide text-primary uppercase">
                      {t.today}
                    </span>
                  )}
                </div>
                {items.length === 0 ? (
                  <p className="mt-1 text-sm text-text-secondary">{t.restDay}</p>
                ) : (
                  <ul className="mt-2 grid gap-1">
                    {items.map((item) => (
                      <li key={item.id}>
                        <Link
                          href={`/app/exercises/${item.id}`}
                          className="flex min-h-12 items-center gap-3 rounded-lg px-1 py-1 transition-colors outline-none hover:bg-accent focus-visible:ring-3 focus-visible:ring-ring/50"
                        >
                          <ExerciseIllustration
                            illustrationKey={item.exercise.illustration_key}
                            animate={false}
                            className="size-11 shrink-0 rounded-md bg-background/60"
                          />
                          <span className="min-w-0 flex-1">
                            <span className="block truncate font-medium">
                              {item.exercise.name}
                            </span>
                            <span className="text-numeral block text-sm text-text-secondary">
                              {formatDosage(item.dosage, { includeRest: false })}
                            </span>
                          </span>
                          <ChevronRightIcon
                            className="size-4 shrink-0 text-muted-foreground"
                            aria-hidden="true"
                          />
                        </Link>
                      </li>
                    ))}
                  </ul>
                )}
              </li>
            ))}
          </ol>
        </section>
      )}
    </main>
  )
}

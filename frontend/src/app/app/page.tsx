"use client"

import { useQuery } from "@tanstack/react-query"
import { CheckCircle2Icon, ChevronRightIcon, SproutIcon } from "lucide-react"
import Link from "next/link"

import { ExerciseIllustration } from "@/components/exercise-illustrations/exercise-illustration"
import { RevealGroup, RevealItem } from "@/components/motion/reveal"
import { PlanBanners } from "@/components/patient/plan-banners"
import { ProgressRing } from "@/components/patient/progress-ring"
import { usePendingDraftIds } from "@/components/patient/use-pending-drafts"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import type { components } from "@/lib/api-client/schema"
import { copy } from "@/lib/copy"
import { missingFieldLabel } from "@/lib/missing-fields"
import { formatCalendarDate, formatDosage } from "@/lib/patient-format"
import { fetchOnboarding, fetchToday, patientKeys } from "@/lib/patient-queries"
import { cn } from "@/lib/utils"

type TodayItem = components["schemas"]["TodayItem"]

/**
 * Today view (plan §6.2): the patient-local date (computed by the API in the
 * patient's timezone), a progress ring, and a card per exercise scheduled
 * today. Covers the §5 states: no approved plan (calm empty state + profile
 * CTA), paused (banner, cards greyed, logging off), review date passed.
 */
export default function TodayPage() {
  const today = useQuery({ queryKey: patientKeys.today, queryFn: fetchToday })
  const onboarding = useQuery({
    queryKey: patientKeys.onboarding,
    queryFn: fetchOnboarding,
  })
  const queued = usePendingDraftIds(today.data?.date)

  if (today.isLoading) return <TodaySkeleton />
  if (today.isError || !today.data) {
    return (
      <Card>
        <CardContent className="grid gap-4 pt-6">
          <p>{copy.patientApp.loadFailed}</p>
          <Button className="justify-self-start" onClick={() => void today.refetch()}>
            {copy.common.actions.retry}
          </Button>
        </CardContent>
      </Card>
    )
  }

  const data = today.data
  const paused = data.plan?.status === "PAUSED"
  const missing = onboarding.data?.missing_fields ?? []

  return (
    <main className="grid gap-6">
      <header className="flex items-center justify-between gap-4">
        <div>
          <p className="text-sm font-medium tracking-wide text-text-secondary uppercase">
            {copy.patientApp.nav.today}
          </p>
          <h1 className="text-display-2 text-foreground">
            {formatCalendarDate(data.date)}
          </h1>
        </div>
        {data.plan && data.total_count > 0 && (
          <ProgressRing done={data.completed_count} total={data.total_count} />
        )}
      </header>

      <PlanBanners plan={data.plan} reviewDue={data.review_due} />

      {!data.plan ? (
        <Card className="glass-strong">
          <CardContent className="grid gap-3 py-8 text-center">
            <SproutIcon className="mx-auto size-10 text-primary" aria-hidden="true" />
            <h2 className="text-display-3">{copy.patientApp.empty.title}</h2>
            <p className="mx-auto max-w-md text-text-secondary">
              {copy.patientApp.empty.body}
            </p>
            {missing.length > 0 && (
              <div className="mx-auto mt-2 grid max-w-md gap-3">
                <p className="text-sm text-text-secondary">
                  {copy.patientApp.empty.profileHint}{" "}
                  <span className="text-foreground">
                    {missing.map(missingFieldLabel).join(", ")}
                  </span>
                </p>
                <Button
                  className="justify-self-center"
                  render={<Link href="/app/profile" />}
                  nativeButton={false}
                >
                  {copy.patientApp.empty.profileCta}
                </Button>
              </div>
            )}
          </CardContent>
        </Card>
      ) : data.items.length === 0 ? (
        <Card>
          <CardContent className="grid gap-2 py-6">
            <h2 className="text-display-3">{copy.patientApp.today.restDay.title}</h2>
            <p className="text-text-secondary">{copy.patientApp.today.restDay.body}</p>
            <Button
              variant="outline"
              className="mt-2 justify-self-start"
              render={<Link href="/app/plan" />}
              nativeButton={false}
            >
              {copy.patientApp.today.restDay.viewPlan}
            </Button>
          </CardContent>
        </Card>
      ) : (
        <>
          {data.items.every((entry) => entry.feedback) && (
            <p
              role="status"
              className="flex items-center gap-2 font-medium text-success"
            >
              <CheckCircle2Icon className="size-5" aria-hidden="true" />
              {copy.patientApp.today.allLogged}
            </p>
          )}
          <RevealGroup>
            <ul className="grid gap-3" aria-label={copy.patientApp.nav.today}>
              {data.items.map((entry) => (
                <li key={entry.item.id}>
                  <RevealItem>
                    <TodayCard
                      entry={entry}
                      paused={paused}
                      queued={queued.has(entry.item.id)}
                    />
                  </RevealItem>
                </li>
              ))}
            </ul>
          </RevealGroup>
        </>
      )}
    </main>
  )
}

function TodayCard({
  entry,
  paused,
  queued,
}: {
  entry: TodayItem
  paused: boolean
  /** A log for this item is saved on the device, waiting to be sent. */
  queued: boolean
}) {
  const { item, feedback } = entry
  return (
    <Link
      href={`/app/exercises/${item.id}`}
      className={cn(
        "glass lift flex items-center gap-4 rounded-xl p-3 pr-4 outline-none focus-visible:ring-3 focus-visible:ring-ring/50",
        paused && "opacity-60 grayscale",
      )}
    >
      <ExerciseIllustration
        illustrationKey={item.exercise.illustration_key}
        animate={!paused}
        className="size-20 shrink-0 rounded-lg bg-background/60"
      />
      <div className="min-w-0 flex-1">
        <p className="text-title truncate">{item.exercise.name}</p>
        <p className="text-numeral text-sm text-text-secondary">
          {formatDosage(item.dosage, { includeRest: false })}
        </p>
        {queued && (
          <Badge variant="outline" className="mt-1.5 border-warning/40 bg-warning/10 text-warning">
            {copy.patientApp.feedback.pendingBadge}
          </Badge>
        )}
        {feedback && !queued && (
          <Badge
            variant="outline"
            className={cn(
              "mt-1.5",
              feedback.completion === "SKIPPED"
                ? "border-border text-text-secondary"
                : "border-success/40 bg-success/10 text-success",
            )}
          >
            {copy.patientApp.today.logged[feedback.completion]}
          </Badge>
        )}
      </div>
      <ChevronRightIcon className="size-5 shrink-0 text-muted-foreground" aria-hidden="true" />
    </Link>
  )
}

function TodaySkeleton() {
  return (
    <div className="grid gap-6" aria-busy="true">
      <span className="sr-only">{copy.patientApp.loading}</span>
      <div className="flex items-center justify-between">
        <div className="grid gap-2">
          <Skeleton className="h-4 w-16" />
          <Skeleton className="h-9 w-56" />
        </div>
        <Skeleton className="size-24 rounded-full" />
      </div>
      {[0, 1, 2].map((key) => (
        <Skeleton key={key} className="h-26 w-full rounded-xl" />
      ))}
    </div>
  )
}

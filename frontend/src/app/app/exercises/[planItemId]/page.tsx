"use client"

import { useQuery } from "@tanstack/react-query"
import { AlertTriangleIcon, ArrowLeftIcon, CheckIcon } from "lucide-react"
import Link from "next/link"
import { useParams } from "next/navigation"
import { useState } from "react"

import { ExerciseIllustration } from "@/components/exercise-illustrations/exercise-illustration"
import { FeedbackSheet } from "@/components/patient/feedback-sheet"
import { HoldTimer } from "@/components/patient/hold-timer"
import { PlanBanners } from "@/components/patient/plan-banners"
import { usePendingDraftIds } from "@/components/patient/use-pending-drafts"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import type { components } from "@/lib/api-client/schema"
import { copy } from "@/lib/copy"
import { formatDosage } from "@/lib/patient-format"
import { fetchPlan, fetchToday, patientKeys } from "@/lib/patient-queries"
import { fill } from "@/lib/template"
import { cn } from "@/lib/utils"

type Completion = components["schemas"]["FeedbackCompletion"]

const t = copy.patientApp.player

/**
 * Exercise player (plan §6.2): looping SVG demonstration, step-by-step
 * instructions, precautions, a set tracker with big touch targets, a hold
 * timer, and Done / Partial / Skip → the feedback sheet.
 *
 * The item comes from the patient's approved plan (the API never returns an
 * unapproved one); today's log state and `can_log` come from the Today view.
 */
export default function ExercisePlayerPage() {
  const params = useParams<{ planItemId: string }>()
  const plan = useQuery({ queryKey: patientKeys.plan, queryFn: fetchPlan })
  const today = useQuery({ queryKey: patientKeys.today, queryFn: fetchToday })
  const [setsDone, setSetsDone] = useState(0)
  const [sheet, setSheet] = useState<Completion | null>(null)
  const queued = usePendingDraftIds(today.data?.date)

  if (plan.isLoading || today.isLoading) {
    return (
      <div className="grid gap-4" aria-busy="true">
        <Skeleton className="h-9 w-2/3" />
        <Skeleton className="h-64 w-full rounded-xl" />
        <Skeleton className="h-40 w-full rounded-xl" />
      </div>
    )
  }

  const item = plan.data?.items.find((entry) => entry.id === params.planItemId)
  if (!item || !today.data) {
    return (
      <Card>
        <CardContent className="grid gap-4 pt-6">
          <p>{plan.isError || today.isError ? copy.patientApp.loadFailed : t.notFound}</p>
          <Button
            variant="outline"
            className="justify-self-start"
            render={<Link href="/app" />}
            nativeButton={false}
          >
            {t.back}
          </Button>
        </CardContent>
      </Card>
    )
  }

  const todayEntry = today.data.items.find((entry) => entry.item.id === item.id)
  const logged = todayEntry?.feedback ?? null
  const canLog = today.data.can_log
  const totalSets = item.dosage?.sets ?? 0
  const precautions = [
    ...item.exercise.precautions,
    ...(item.cautions ? [item.cautions] : []),
  ]

  return (
    <main className="grid gap-6">
      <div>
        <Button
          variant="ghost"
          className="-ml-3 mb-2"
          render={<Link href="/app" />}
          nativeButton={false}
        >
          <ArrowLeftIcon aria-hidden="true" />
          {t.back}
        </Button>
        <h1 className="text-display-2 text-foreground">{item.exercise.name}</h1>
        <p className="text-numeral mt-1 text-text-secondary">{formatDosage(item.dosage)}</p>
        {queued.has(params.planItemId) && (
          <p role="status" className="mt-2 text-sm font-medium text-warning">
            {copy.patientApp.feedback.pendingSync}
          </p>
        )}
        {logged && !queued.has(params.planItemId) && (
          <Badge
            variant="outline"
            className="mt-2 border-success/40 bg-success/10 text-success"
          >
            {fill(t.loggedToday, {
              status: copy.patientApp.today.logged[logged.completion],
            })}
          </Badge>
        )}
      </div>

      <PlanBanners plan={plan.data?.plan} reviewDue={plan.data?.review_due ?? false} />
      {!todayEntry && canLog && (
        <p className="text-sm text-text-secondary">{t.notToday}</p>
      )}

      <Card className="glass-strong overflow-hidden">
        <ExerciseIllustration
          illustrationKey={item.exercise.illustration_key}
          title={item.exercise.name}
          className="mx-auto h-64 w-full max-w-md sm:h-80"
        />
      </Card>

      {precautions.length > 0 && (
        <div
          role="note"
          className="flex gap-3 rounded-xl border border-warning/30 bg-warning/10 p-4"
        >
          <AlertTriangleIcon className="mt-0.5 size-5 shrink-0 text-warning" aria-hidden="true" />
          <div>
            <p className="font-medium">{t.precautions}</p>
            <ul className="mt-1 grid gap-1 text-sm text-text-secondary">
              {precautions.map((line) => (
                <li key={line}>{line}</li>
              ))}
            </ul>
          </div>
        </div>
      )}

      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="text-title">{t.howTo}</CardTitle>
          </CardHeader>
          <CardContent>
            <ol className="grid gap-3">
              {item.exercise.instructions.map((step, index) => (
                <li key={step} className="flex gap-3">
                  <span className="text-numeral flex size-7 shrink-0 items-center justify-center rounded-full bg-primary/10 text-sm text-primary">
                    {index + 1}
                  </span>
                  <span className="pt-0.5">{step}</span>
                </li>
              ))}
            </ol>
            {item.exercise.equipment.length > 0 && (
              <div className="mt-5 grid gap-2">
                <p className="text-sm font-medium">{t.equipment}</p>
                <div className="flex flex-wrap gap-2">
                  {item.exercise.equipment.map((thing) => (
                    <Badge key={thing} variant="outline">
                      {thing}
                    </Badge>
                  ))}
                </div>
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-title">{t.sets}</CardTitle>
          </CardHeader>
          <CardContent className="grid gap-5">
            {totalSets > 0 && (
              <div className="grid gap-3">
                <div className="flex items-center gap-2" aria-hidden="true">
                  {Array.from({ length: totalSets }, (_, index) => (
                    <span
                      key={index}
                      className={cn(
                        "flex size-10 items-center justify-center rounded-full border-2 transition-colors",
                        index < setsDone
                          ? "border-success bg-success text-primary-foreground"
                          : "border-border",
                      )}
                    >
                      {index < setsDone ? (
                        <CheckIcon className="size-5" />
                      ) : (
                        <span className="text-numeral text-sm">{index + 1}</span>
                      )}
                    </span>
                  ))}
                </div>
                <p className="text-sm text-text-secondary" aria-live="polite">
                  {fill(t.setsProgress, { done: setsDone, total: totalSets })}
                  {item.dosage ? ` · ${fill(t.repsPerSet, { reps: item.dosage.reps })}` : ""}
                </p>
                <div className="flex gap-2">
                  <Button
                    size="lg"
                    className="flex-1"
                    disabled={setsDone >= totalSets}
                    onClick={() => setSetsDone((value) => Math.min(totalSets, value + 1))}
                  >
                    {t.completeSet}
                  </Button>
                  <Button
                    size="lg"
                    variant="ghost"
                    disabled={setsDone === 0}
                    onClick={() => setSetsDone((value) => Math.max(0, value - 1))}
                  >
                    {t.undoSet}
                  </Button>
                </div>
              </div>
            )}
            {item.dosage?.hold_seconds ? <HoldTimer seconds={item.dosage.hold_seconds} /> : null}
          </CardContent>
        </Card>
      </div>

      {item.rationale && (
        <Card>
          <CardHeader>
            <CardTitle className="text-title">{t.why}</CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-text-secondary">{item.rationale}</p>
          </CardContent>
        </Card>
      )}

      <section className="glass-strong grid gap-3 rounded-xl p-4">
        <h2 className="text-title">{t.finish}</h2>
        {canLog ? (
          <div className="grid grid-cols-3 gap-2">
            <Button
              size="lg"
              onClick={() => setSheet("FULL")}
              className={cn(setsDone >= totalSets && totalSets > 0 && "ring-3 ring-ring/40")}
            >
              {t.full}
            </Button>
            <Button size="lg" variant="outline" onClick={() => setSheet("PARTIAL")}>
              {t.partial}
            </Button>
            <Button size="lg" variant="ghost" onClick={() => setSheet("SKIPPED")}>
              {t.skip}
            </Button>
          </div>
        ) : (
          <p className="text-sm text-text-secondary">{t.pausedNote}</p>
        )}
      </section>

      {sheet && (
        <FeedbackSheet
          open
          onOpenChange={(open) => {
            if (!open) setSheet(null)
          }}
          planItemId={item.id}
          today={today.data.date}
          completion={sheet}
          dosage={item.dosage}
          completedSets={setsDone}
          existing={logged}
        />
      )}
    </main>
  )
}

"use client"

import { useQuery } from "@tanstack/react-query"

import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import type { components } from "@/lib/api-client/schema"
import { copy } from "@/lib/copy"
import { dayIntensity, formatCalendarDate } from "@/lib/patient-format"
import { fetchHistory, patientKeys } from "@/lib/patient-queries"
import { fill } from "@/lib/template"
import { cn } from "@/lib/utils"

type Entry = components["schemas"]["PatientFeedbackOut"]
type Day = components["schemas"]["HistoryDay"]

const t = copy.patientApp.history
const labels = copy.feedbackTimeline

/**
 * History tab (plan §6.2): a 28-day calendar heat-strip of patient-local
 * days (computed by the API) and the feedback timeline, newest first.
 */
export default function PatientHistoryPage() {
  const history = useQuery({ queryKey: patientKeys.history, queryFn: fetchHistory })

  if (history.isLoading) {
    return (
      <div className="grid gap-4" aria-busy="true">
        <Skeleton className="h-9 w-40" />
        <Skeleton className="h-36 w-full rounded-xl" />
        <Skeleton className="h-48 w-full rounded-xl" />
      </div>
    )
  }
  if (history.isError || !history.data) {
    return (
      <Card>
        <CardContent className="grid gap-4 pt-6">
          <p>{copy.patientApp.loadFailed}</p>
          <Button className="justify-self-start" onClick={() => void history.refetch()}>
            {copy.common.actions.retry}
          </Button>
        </CardContent>
      </Card>
    )
  }

  const { days, entries, today } = history.data
  const byDate = new Map<string, Entry[]>()
  for (const entry of entries) {
    byDate.set(entry.date, [...(byDate.get(entry.date) ?? []), entry])
  }

  return (
    <main className="grid gap-6">
      <header>
        <h1 className="text-display-2 text-foreground">{t.title}</h1>
        <p className="mt-1 text-text-secondary">{t.subtitle}</p>
      </header>

      <Card>
        <CardHeader>
          <CardTitle className="text-title">{t.strip}</CardTitle>
        </CardHeader>
        <CardContent className="grid gap-4">
          <ol className="grid grid-cols-7 gap-1.5">
            {days.map((day) => (
              <HeatCell key={day.date} day={day} isToday={day.date === today} />
            ))}
          </ol>
          <div className="flex flex-wrap items-center gap-4 text-xs text-text-secondary">
            <Legend swatch="border border-dashed border-border" label={t.legend.none} />
            <Legend swatch="bg-primary/35" label={t.legend.partial} />
            <Legend swatch="bg-primary" label={t.legend.full} />
          </div>
        </CardContent>
      </Card>

      <section className="grid gap-3" aria-labelledby="history-timeline">
        <h2 id="history-timeline" className="text-title">
          {t.timeline}
        </h2>
        {entries.length === 0 ? (
          <p className="text-text-secondary">{t.empty}</p>
        ) : (
          <ol className="grid gap-4">
            {[...byDate.entries()].map(([date, dayEntries]) => (
              <li key={date} className="grid gap-2">
                <h3 className="text-sm font-medium text-text-secondary">
                  {formatCalendarDate(date)}
                </h3>
                <ul className="grid gap-2">
                  {dayEntries.map((entry) => (
                    <TimelineEntry key={entry.id} entry={entry} />
                  ))}
                </ul>
              </li>
            ))}
          </ol>
        )}
      </section>
    </main>
  )
}

function HeatCell({ day, isToday }: { day: Day; isToday: boolean }) {
  const logged = day.full + day.partial + day.skipped
  const intensity = dayIntensity(day)
  const dayNumber = Number(day.date.slice(8, 10))
  return (
    <li
      aria-label={fill(t.dayLabel, {
        date: formatCalendarDate(day.date, { month: "short", day: "numeric" }),
        full: day.full,
        partial: day.partial,
        skipped: day.skipped,
      })}
      title={formatCalendarDate(day.date, { weekday: "short", month: "short", day: "numeric" })}
      className={cn(
        "flex aspect-square items-center justify-center rounded-md text-xs font-medium",
        logged === 0 && "border border-dashed border-border text-muted-foreground",
        logged > 0 && intensity < 0.5 && "bg-primary/15 text-foreground",
        intensity >= 0.5 && intensity < 1 && "bg-primary/35 text-foreground",
        intensity >= 1 && "bg-primary text-primary-foreground",
        isToday && "ring-2 ring-foreground/60 ring-offset-1 ring-offset-background",
      )}
    >
      <span aria-hidden="true">{dayNumber}</span>
    </li>
  )
}

function Legend({ swatch, label }: { swatch: string; label: string }) {
  return (
    <span className="flex items-center gap-1.5">
      <span className={cn("size-3.5 rounded-sm", swatch)} aria-hidden="true" />
      {label}
    </span>
  )
}

function TimelineEntry({ entry }: { entry: Entry }) {
  const details: string[] = []
  if (entry.sessions_done && entry.sessions_done > 1) {
    details.push(fill(t.sessions, { count: entry.sessions_done }))
  }
  if (entry.sets_done !== null && entry.sets_done !== undefined && entry.reps_done) {
    details.push(`${entry.sets_done} × ${entry.reps_done}`)
  }
  if (entry.difficulty) {
    details.push(fill(t.difficulty, { value: entry.difficulty }))
  }
  if (entry.symptom_response) {
    const symptom: string[] = [labels.symptomLabels[entry.symptom_response]]
    if (entry.symptom_onset) symptom.push(labels.onsetLabels[entry.symptom_onset].toLowerCase())
    if (entry.symptom_duration) {
      symptom.push(labels.durationLabels[entry.symptom_duration].toLowerCase())
    }
    details.push(symptom.join(", "))
  }
  return (
    <li className="glass-subtle grid gap-1 rounded-xl p-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="font-medium">{entry.exercise_name ?? "—"}</span>
        <Badge
          variant="outline"
          className={cn(
            entry.completion === "FULL" && "border-success/40 bg-success/10 text-success",
            entry.completion === "PARTIAL" && "border-primary/30 bg-primary/8 text-primary",
            entry.completion === "SKIPPED" && "text-text-secondary",
          )}
        >
          {copy.patientApp.today.logged[entry.completion]}
        </Badge>
      </div>
      {details.length > 0 && (
        <p className="text-numeral text-sm text-text-secondary">{details.join(" · ")}</p>
      )}
      {entry.barriers.length > 0 && (
        <p className="text-sm text-text-secondary">
          {labels.barriers}:{" "}
          {entry.barriers
            .map((barrier) =>
              barrier.note
                ? `${labels.barrierLabels[barrier.type]} (${barrier.note})`
                : labels.barrierLabels[barrier.type],
            )
            .join(", ")}
        </p>
      )}
      {entry.note && <p className="text-sm">{entry.note}</p>}
    </li>
  )
}

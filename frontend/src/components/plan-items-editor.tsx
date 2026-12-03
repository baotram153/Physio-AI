"use client"

import { useMemo, useState } from "react"

import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import type { components } from "@/lib/api-client/schema"
import { cn } from "@/lib/utils"
import { copy } from "@/lib/copy"

export type CarePlanDetail = components["schemas"]["CarePlanDetail"]
export type ExercisePublic = components["schemas"]["ExercisePublic"]
export type PlanItemOut = components["schemas"]["PlanItemOut"]

export type EditableItem = {
  exercise_id: string
  name: string
  sets: number
  reps: number
  hold_seconds: number | null
  rest_seconds: number
  schedule_days: number[]
  rationale: string
  cautions: string
  progression_note: string
}

export function itemsFromPlan(plan: CarePlanDetail): EditableItem[] {
  return plan.items.map((item) => ({
    exercise_id: item.exercise_id,
    name: item.exercise_name,
    sets: asInt(item.dosage.sets, 1),
    reps: asInt(item.dosage.reps, 0),
    hold_seconds:
      item.dosage.holdSeconds === null || item.dosage.holdSeconds === undefined
        ? null
        : asInt(item.dosage.holdSeconds, null),
    rest_seconds: asInt(item.dosage.restSeconds, 60),
    schedule_days: item.schedule_days,
    rationale: item.rationale ?? "",
    cautions: item.cautions ?? "",
    progression_note: item.progression_note ?? "",
  }))
}

function asInt(value: unknown, fallback: number | null): number {
  return typeof value === "number" && Number.isFinite(value) ? value : (fallback ?? 0)
}

/** Save payload shape (plan §6.3): snake_case dosage per the API contract. */
export function itemsToPayload(items: EditableItem[]) {
  return items.map((item) => ({
    exercise_id: item.exercise_id,
    dosage: {
      sets: item.sets,
      reps: item.reps,
      hold_seconds: item.hold_seconds,
      rest_seconds: item.rest_seconds,
    },
    schedule_days: item.schedule_days,
    rationale: item.rationale,
    cautions: item.cautions
      .split(",")
      .map((c) => c.trim())
      .filter((c) => c.length > 0),
    progression_note: item.progression_note || null,
  }))
}

function Stepper({
  label,
  value,
  min,
  max,
  step = 1,
  optional = false,
  onChange,
}: {
  label: string
  value: number | null
  min: number
  max: number
  step?: number
  optional?: boolean
  onChange: (next: number | null) => void
}) {
  return (
    <div className="flex items-center gap-1">
      <span className="w-16 text-xs text-muted-foreground">{label}</span>
      <Button
        type="button"
        variant="outline"
        size="icon"
        aria-label={`${label} −`}
        onClick={() =>
          onChange(Math.max(min, (value ?? min) - step))
        }
      >
        −
      </Button>
      <span aria-live="polite" className="w-10 text-center text-sm tabular-nums">
        {value ?? "—"}
      </span>
      <Button
        type="button"
        variant="outline"
        size="icon"
        aria-label={`${label} +`}
        onClick={() =>
          onChange(Math.min(max, (value ?? min) + step))
        }
      >
        +
      </Button>
      {optional && (
        <Button
          type="button"
          variant="ghost"
          size="sm"
          onClick={() => onChange(value === null ? min : null)}
        >
          {value === null ? "add" : "remove"}
        </Button>
      )}
    </div>
  )
}

function DayPicker({
  days,
  onChange,
}: {
  days: number[]
  onChange: (next: number[]) => void
}) {
  return (
    <div className="flex flex-wrap items-center gap-1">
      <span className="mr-1 text-xs text-muted-foreground">
        {copy.plans.review.items.days}
      </span>
      {copy.plans.review.items.daysShort.map((day, index) => {
        const active = days.includes(index)
        return (
          <button
            key={day}
            type="button"
            aria-pressed={active}
            onClick={() =>
              onChange(
                active
                  ? days.filter((d) => d !== index)
                  : [...days, index].sort((a, b) => a - b),
              )
            }
            className={cn(
              "h-8 min-w-8 rounded-full border px-2 text-xs transition-colors",
              active
                ? "border-primary bg-primary text-primary-foreground"
                : "border-border bg-card text-text-secondary",
            )}
          >
            {day}
          </button>
        )
      })}
    </div>
  )
}

/**
 * The inline plan editor (plan §6.2): dosage steppers bounded by the
 * catalogue's prescription parameters, day toggles, remove/add via the
 * catalogue picker. Dosage is clamped server-side regardless.
 */
export function PlanItemsEditor({
  items,
  catalogue,
  onChange,
}: {
  items: EditableItem[]
  catalogue: ExercisePublic[]
  onChange: (next: EditableItem[]) => void
}) {
  const [pickerOpen, setPickerOpen] = useState(false)

  const bounds = useMemo(() => {
    const map = new Map<string, ExercisePublic>()
    for (const exercise of catalogue) {
      map.set(exercise.id, exercise)
    }
    return map
  }, [catalogue])

  function update(index: number, patch: Partial<EditableItem>) {
    const next = [...items]
    next[index] = { ...next[index], ...patch }
    onChange(next)
  }

  function remove(index: number) {
    onChange(items.filter((_, i) => i !== index))
  }

  function add(exercise: ExercisePublic) {
    onChange([
      ...items,
      {
        exercise_id: exercise.id,
        name: exercise.name,
        sets: exercise.prescription.min_sets,
        reps: exercise.prescription.min_reps,
        hold_seconds: exercise.prescription.min_hold_seconds ?? null,
        rest_seconds: exercise.prescription.min_rest_seconds,
        schedule_days: [0, 2, 4],
        rationale: "",
        cautions: exercise.precautions.join(", "),
        progression_note: "",
      },
    ])
    setPickerOpen(false)
  }

  return (
    <div className="grid gap-3">
      {items.map((item, index) => {
        const exercise = bounds.get(item.exercise_id)
        const p = exercise?.prescription
        return (
          <div
            key={`${item.exercise_id}-${index}`}
            className="grid gap-3 rounded-xl border border-border glass p-4"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="grid gap-0.5">
                <p className="font-medium">{item.name}</p>
                {p && (
                  <p className="text-xs text-muted-foreground">
                    {exercise?.category}
                  </p>
                )}
              </div>
              <Button variant="ghost" size="sm" onClick={() => remove(index)}>
                {copy.plans.review.items.remove}
              </Button>
            </div>

            <div className="flex flex-wrap gap-4">
              <Stepper
                label={copy.plans.review.items.sets}
                value={item.sets}
                min={p?.min_sets ?? 1}
                max={p?.max_sets ?? 20}
                onChange={(v) => update(index, { sets: v ?? 1 })}
              />
              <Stepper
                label={copy.plans.review.items.reps}
                value={item.reps}
                min={p?.min_reps ?? 0}
                max={p?.max_reps ?? 100}
                onChange={(v) => update(index, { reps: v ?? 0 })}
              />
              <Stepper
                label={copy.plans.review.items.hold}
                value={item.hold_seconds}
                min={p?.min_hold_seconds ?? 0}
                max={p?.max_hold_seconds ?? 600}
                optional={p?.min_hold_seconds == null}
                onChange={(v) => update(index, { hold_seconds: v })}
              />
              <Stepper
                label={copy.plans.review.items.rest}
                value={item.rest_seconds}
                min={p?.min_rest_seconds ?? 0}
                max={p?.max_rest_seconds ?? 600}
                step={5}
                onChange={(v) => update(index, { rest_seconds: v ?? 0 })}
              />
            </div>

            <DayPicker
              days={item.schedule_days}
              onChange={(days) => update(index, { schedule_days: days })}
            />

            <div className="grid gap-2 sm:grid-cols-2">
              <div className="grid gap-1">
                <Label htmlFor={`rationale-${index}`}>
                  {copy.plans.review.items.rationale}
                </Label>
                <Textarea
                  id={`rationale-${index}`}
                  rows={2}
                  value={item.rationale}
                  onChange={(event) =>
                    update(index, { rationale: event.target.value })
                  }
                />
              </div>
              <div className="grid gap-1">
                <Label htmlFor={`progression-${index}`}>
                  {copy.plans.review.items.progressions}
                </Label>
                <Textarea
                  id={`progression-${index}`}
                  rows={2}
                  value={item.progression_note}
                  onChange={(event) =>
                    update(index, { progression_note: event.target.value })
                  }
                />
              </div>
            </div>

            {item.cautions.trim().length > 0 && (
              <div className="flex flex-wrap items-center gap-1.5">
                <span className="text-xs text-warning">
                  {copy.plans.review.items.cautions}:
                </span>
                {item.cautions
                  .split(",")
                  .map((c) => c.trim())
                  .filter((c) => c.length > 0)
                  .map((caution) => (
                    <Badge key={caution} variant="outline" className="text-warning">
                      {caution}
                    </Badge>
                  ))}
              </div>
            )}
          </div>
        )
      })}

      <Dialog open={pickerOpen} onOpenChange={setPickerOpen}>
        <DialogTrigger render={<Button variant="outline" />}>
          {copy.plans.review.items.addExercise}
        </DialogTrigger>
        <DialogContent className="sm:max-w-lg">
          <DialogHeader>
            <DialogTitle>{copy.plans.review.items.addExercise}</DialogTitle>
            <DialogDescription>
              {catalogue.length}{" "}
              {copy.plans.review.items.addExercise.toLowerCase()}
            </DialogDescription>
          </DialogHeader>
          <ul className="grid max-h-80 gap-2 overflow-y-auto">
            {catalogue.map((exercise) => (
              <li key={exercise.id}>
                <DialogClose
                  render={
                    <button
                      type="button"
                      className="grid w-full gap-1 rounded-lg border border-border bg-card p-3 text-left transition-colors hover:border-primary"
                    />
                  }
                  onClick={() => add(exercise)}
                >
                  <span className="font-medium">{exercise.name}</span>
                  <span className="text-xs text-muted-foreground">
                    {exercise.category} · {exercise.body_regions.join(", ")}
                  </span>
                  <span className="text-xs text-text-secondary">
                    {exercise.prescription.min_sets}–{exercise.prescription.max_sets}{" "}
                    × {exercise.prescription.min_reps}–{exercise.prescription.max_reps}
                  </span>
                </DialogClose>
              </li>
            ))}
          </ul>
        </DialogContent>
      </Dialog>
    </div>
  )
}

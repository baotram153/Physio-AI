"use client"

import { Badge } from "@/components/ui/badge"
import { cn } from "@/lib/utils"
import { copy } from "@/lib/copy"
import { weekdayNames } from "@/lib/dates"

export type DiffField = { field: string; old: unknown; new: unknown }

export type DiffItem = {
  exercise_id: string
  exercise_name: string | null
  change: "added" | "removed" | "changed" | "unchanged"
  fields: DiffField[]
}

export type PlanDiffData = {
  items: DiffItem[]
  counts: { added: number; removed: number; changed: number; unchanged: number }
}

function fieldLabel(field: string): string {
  return (
    copy.plans.diff.fieldLabels[
      field as keyof typeof copy.plans.diff.fieldLabels
    ] ?? field
  )
}

function formatValue(field: string, value: unknown): string {
  if (value === null || value === undefined) {
    return "—"
  }
  if (
    field === "schedule_days" &&
    Array.isArray(value) &&
    value.every((day) => typeof day === "number")
  ) {
    return weekdayNames(value)
  }
  if (Array.isArray(value)) {
    return value.join(", ")
  }
  return String(value)
}

/**
 * Renders a server-computed plan diff (plan §4): added = green card,
 * removed = red strikethrough, changed = old → new inline with arrows.
 * The UI only renders diffs — it never computes them.
 */
export function PlanDiffView({ diff }: { diff: PlanDiffData }) {
  const meaningful = diff.items.filter(
    (item) => item.change !== "unchanged" || item.fields.length > 0,
  )
  if (meaningful.length === 0) {
    return <p className="text-text-secondary">{copy.plans.diff.none}</p>
  }
  return (
    <ul className="grid gap-2" aria-label={copy.plans.diff.title}>
      {meaningful.map((item) => (
        <li
          key={item.exercise_id}
          className={cn(
            "rounded-lg border px-3 py-2 text-sm",
            item.change === "added" && "border-success/40 bg-success/10",
            item.change === "removed" && "border-destructive/40 bg-destructive/10",
            (item.change === "changed" || item.change === "unchanged") &&
              "border-border bg-secondary",
          )}
        >
          <div className="flex flex-wrap items-center gap-2">
            <span
              className={cn(
                "font-medium",
                item.change === "removed" && "text-text-secondary line-through",
              )}
            >
              {item.exercise_name ?? item.exercise_id}
            </span>
            <Badge variant="outline" className="text-xs">
              {copy.plans.diff[item.change]}
            </Badge>
          </div>
          {item.fields.length > 0 && (
            <dl className="mt-1.5 grid gap-1">
              {item.fields.map((field) => (
                <div
                  key={field.field}
                  className="flex flex-wrap items-baseline gap-x-2"
                >
                  <dt className="text-muted-foreground">
                    {fieldLabel(field.field)}:
                  </dt>
                  <dd className="text-text-secondary line-through">
                    {formatValue(field.field, field.old)}
                  </dd>
                  <dd aria-hidden="true" className="text-muted-foreground">
                    →
                  </dd>
                  <dd className="font-medium">
                    {formatValue(field.field, field.new)}
                  </dd>
                </div>
              ))}
            </dl>
          )}
        </li>
      ))}
    </ul>
  )
}

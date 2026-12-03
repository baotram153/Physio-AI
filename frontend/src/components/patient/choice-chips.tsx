"use client"

import { useId } from "react"

import { cn } from "@/lib/utils"

export type ChoiceOption<T extends string | number> = { value: T; label: string }

/**
 * Large touch-target chip groups (≥44px, plan §6.1 "Mobile"). Both variants
 * are groups of toggle buttons (`aria-pressed`), which keep plain Tab/Space
 * keyboard semantics; `ChoiceChips` allows one pressed chip at a time,
 * `ToggleChips` any number.
 */
export function ChoiceChips<T extends string | number>({
  options,
  value,
  onChange,
  label,
  allowDeselect = false,
  className,
}: {
  options: readonly ChoiceOption<T>[]
  value: T | null | undefined
  onChange: (value: T | null) => void
  label: string
  allowDeselect?: boolean
  className?: string
}) {
  return (
    <div role="group" aria-label={label} className={cn("flex flex-wrap gap-2", className)}>
      {options.map((option) => {
        const selected = value === option.value
        return (
          <button
            key={String(option.value)}
            type="button"
            aria-pressed={selected}
            onClick={() => onChange(selected && allowDeselect ? null : option.value)}
            className={chipClass(selected)}
          >
            {option.label}
          </button>
        )
      })}
    </div>
  )
}

export function ToggleChips<T extends string>({
  options,
  values,
  onChange,
  label,
}: {
  options: readonly ChoiceOption<T>[]
  values: readonly T[]
  onChange: (values: T[]) => void
  label: string
}) {
  return (
    <div role="group" aria-label={label} className="flex flex-wrap gap-2">
      {options.map((option) => {
        const selected = values.includes(option.value)
        return (
          <button
            key={option.value}
            type="button"
            aria-pressed={selected}
            onClick={() =>
              onChange(
                selected
                  ? values.filter((v) => v !== option.value)
                  : [...values, option.value],
              )
            }
            className={chipClass(selected)}
          >
            {option.label}
          </button>
        )
      })}
    </div>
  )
}

function chipClass(selected: boolean): string {
  return cn(
    "min-h-11 rounded-full border px-4 text-sm font-medium transition-colors outline-none focus-visible:ring-3 focus-visible:ring-ring/50",
    selected
      ? "border-primary bg-primary text-primary-foreground"
      : "border-border bg-background/60 text-foreground hover:bg-accent",
  )
}

/** A − value + stepper with big touch targets, for sets/reps counts. */
export function Stepper({
  label,
  value,
  min,
  max,
  onChange,
}: {
  label: string
  value: number
  min: number
  max: number
  onChange: (value: number) => void
}) {
  const labelId = useId()
  return (
    <div className="flex items-center justify-between gap-3">
      <span className="text-sm font-medium" id={labelId}>
        {label}
      </span>
      <div className="flex items-center gap-1" role="group" aria-labelledby={labelId}>
        <button
          type="button"
          className={stepClass}
          onClick={() => onChange(Math.max(min, value - 1))}
          disabled={value <= min}
          aria-label={`${label} −1`}
        >
          −
        </button>
        <output className="text-numeral w-10 text-center text-lg" aria-live="polite">
          {value}
        </output>
        <button
          type="button"
          className={stepClass}
          onClick={() => onChange(Math.min(max, value + 1))}
          disabled={value >= max}
          aria-label={`${label} +1`}
        >
          +
        </button>
      </div>
    </div>
  )
}

const stepClass =
  "flex size-11 items-center justify-center rounded-full border border-border bg-background/60 text-lg font-medium outline-none transition-colors hover:bg-accent focus-visible:ring-3 focus-visible:ring-ring/50 disabled:opacity-40"

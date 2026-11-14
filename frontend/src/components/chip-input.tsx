"use client"

import { useId, useState } from "react"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { cn } from "@/lib/utils"

/**
 * Chip-list editor: type + Enter adds a chip, click a chip to remove it,
 * optional suggestion chips toggle values in and out. Used by the
 * onboarding wizard (goals, history, experience steps).
 */
export function ChipInput({
  values,
  onChange,
  suggestions = [],
  ariaLabel,
  placeholder,
  id,
  className,
}: {
  values: string[]
  onChange: (next: string[]) => void
  suggestions?: string[]
  ariaLabel: string
  placeholder?: string
  id?: string
  className?: string
}) {
  const [draft, setDraft] = useState("")
  const inputId = useId()
  const listId = id ?? inputId

  function addChip(raw: string) {
    const chip = raw.trim()
    if (chip === "" || values.includes(chip)) {
      setDraft("")
      return
    }
    onChange([...values, chip])
    setDraft("")
  }

  function toggleSuggestion(suggestion: string) {
    if (values.includes(suggestion)) {
      onChange(values.filter((value) => value !== suggestion))
    } else {
      onChange([...values, suggestion])
    }
  }

  const remaining = suggestions.filter((s) => !values.includes(s))

  return (
    <div className={cn("grid gap-2", className)}>
      <div className="flex gap-2">
        <Input
          id={listId}
          aria-label={ariaLabel}
          placeholder={placeholder}
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter") {
              event.preventDefault()
              addChip(draft)
            }
          }}
        />
        <Button
          type="button"
          variant="outline"
          onClick={() => addChip(draft)}
          aria-label={`${ariaLabel} — add`}
        >
          Add
        </Button>
      </div>
      {values.length > 0 && (
        <ul className="flex flex-wrap gap-1.5" aria-label={`${ariaLabel} — added`}>
          {values.map((value) => (
            <li key={value}>
              <button
                type="button"
                onClick={() => onChange(values.filter((v) => v !== value))}
                className="inline-flex items-center gap-1 rounded-full border border-border bg-accent px-3 py-1 text-sm text-foreground transition-colors hover:bg-destructive/10"
              >
                {value}
                <span aria-hidden="true" className="text-muted-foreground">
                  ×
                </span>
                <span className="sr-only">Remove {value}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
      {remaining.length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          {remaining.map((suggestion) => (
            <button
              key={suggestion}
              type="button"
              onClick={() => toggleSuggestion(suggestion)}
              className="rounded-full border border-dashed border-border px-3 py-1 text-sm text-muted-foreground transition-colors hover:border-primary hover:text-foreground"
            >
              + {suggestion}
            </button>
          ))}
        </div>
      )}
    </div>
  )
}

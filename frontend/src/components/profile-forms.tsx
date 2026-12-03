"use client"

import { useState } from "react"

import { ChipInput } from "@/components/chip-input"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import type { components } from "@/lib/api-client/schema"
import { copy } from "@/lib/copy"

/**
 * The patient profile forms (plan §6.2): shared by the onboarding wizard's
 * steps 3–6 and the patient app's Profile tab, so both save through the same
 * `/patients/me/onboarding/*` endpoints with the same fields.
 */

type ProfileBody = components["schemas"]["ProfileStepRequest"]
type HistoryBody = components["schemas"]["HistoryStepRequest"]
type GoalsBody = components["schemas"]["GoalsStepRequest"]
type ExperienceBody = components["schemas"]["ExperienceStepRequest"]

const TIMEZONES: string[] =
  typeof Intl !== "undefined" &&
  typeof (Intl as { supportedValuesOf?: (key: string) => string[] })
    .supportedValuesOf === "function"
    ? (Intl as { supportedValuesOf: (key: string) => string[] }).supportedValuesOf(
        "timeZone",
      )
    : []

export function asString(value: unknown): string {
  return typeof value === "string" ? value : ""
}

export function asList(value: unknown): string[] {
  if (!Array.isArray(value)) return []
  return value.filter((item): item is string => typeof item === "string")
}

/** The button row each form ends with. The wizard labels them "Skip for
 * now" / "Save and continue"; the Profile tab "Cancel" / "Save". */
export type FormActions = {
  saving: boolean
  submitLabel: string
  savingLabel: string
  secondaryLabel: string
  onSecondary: () => void
}

function ActionRow({
  actions,
  onSave,
}: {
  actions: FormActions
  onSave: () => void
}) {
  return (
    <div className="flex items-center justify-between">
      <Button
        type="button"
        variant="ghost"
        onClick={actions.onSecondary}
        disabled={actions.saving}
      >
        {actions.secondaryLabel}
      </Button>
      <Button type="button" onClick={onSave} disabled={actions.saving}>
        {actions.saving ? actions.savingLabel : actions.submitLabel}
      </Button>
    </div>
  )
}

export function ProfileBasicsForm({
  initial,
  initialTimezone,
  actions,
  onSave,
}: {
  initial: { [key: string]: unknown }
  /** The saved zone; the wizard defaults to the browser's zone instead. */
  initialTimezone?: string
  actions: FormActions
  onSave: (body: ProfileBody) => void
}) {
  const [preferredName, setPreferredName] = useState(
    asString(initial.preferred_name),
  )
  const [dateOfBirth, setDateOfBirth] = useState(asString(initial.date_of_birth))
  const [timezone, setTimezone] = useState(
    () => initialTimezone ?? Intl.DateTimeFormat().resolvedOptions().timeZone,
  )
  // The saved zone stays selectable even if this browser doesn't list it.
  const zones = TIMEZONES.includes(timezone) ? TIMEZONES : [timezone, ...TIMEZONES]

  return (
    <div className="grid gap-5">
      <div className="grid gap-2">
        <Label htmlFor="preferredName">
          {copy.onboarding.steps.profile.preferredName}
        </Label>
        <Input
          id="preferredName"
          value={preferredName}
          maxLength={200}
          onChange={(event) => setPreferredName(event.target.value)}
        />
        <p className="text-sm text-muted-foreground">
          {copy.onboarding.steps.profile.preferredNameHint}
        </p>
      </div>
      <div className="grid gap-2">
        <Label htmlFor="dateOfBirth">
          {copy.onboarding.steps.profile.dateOfBirth}
        </Label>
        <Input
          id="dateOfBirth"
          type="date"
          value={dateOfBirth}
          onChange={(event) => setDateOfBirth(event.target.value)}
        />
      </div>
      <div className="grid gap-2">
        <Label htmlFor="timezone">{copy.onboarding.steps.profile.timezone}</Label>
        <select
          id="timezone"
          className="h-11 rounded-lg border border-input bg-transparent px-2 text-sm outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50"
          value={timezone}
          onChange={(event) => setTimezone(event.target.value)}
        >
          {zones.map((zone) => (
            <option key={zone} value={zone}>
              {zone.replaceAll("_", " ")}
            </option>
          ))}
        </select>
        <p className="text-sm text-muted-foreground">
          {copy.onboarding.steps.profile.timezoneHint}
        </p>
      </div>
      <ActionRow
        actions={actions}
        onSave={() =>
          onSave({
            preferred_name: preferredName,
            date_of_birth: dateOfBirth === "" ? null : dateOfBirth,
            timezone,
          })
        }
      />
    </div>
  )
}

export function HistoryForm({
  initialHistory,
  initialLimitations,
  actions,
  onSave,
}: {
  initialHistory: { [key: string]: unknown }
  initialLimitations: { [key: string]: unknown }
  actions: FormActions
  onSave: (body: HistoryBody) => void
}) {
  const structured = (initialHistory.structured ?? {}) as {
    [key: string]: unknown
  }
  const [conditions, setConditions] = useState(asList(structured.conditions))
  const [surgeries, setSurgeries] = useState(asList(structured.surgeries))
  const [medications, setMedications] = useState(asList(structured.medications))
  const [historyText, setHistoryText] = useState(asString(initialHistory.free_text))
  const [limitationItems, setLimitationItems] = useState(
    asList(initialLimitations.items),
  )
  const [limitationsText, setLimitationsText] = useState(
    asString(initialLimitations.free_text),
  )
  const stepCopy = copy.onboarding.steps.history

  return (
    <div className="grid gap-5">
      <div className="grid gap-2">
        <Label>{stepCopy.conditions}</Label>
        <ChipInput
          values={conditions}
          onChange={setConditions}
          ariaLabel={stepCopy.conditions}
          placeholder={stepCopy.conditionsHint}
        />
      </div>
      <div className="grid gap-2">
        <Label>{stepCopy.surgeries}</Label>
        <ChipInput
          values={surgeries}
          onChange={setSurgeries}
          ariaLabel={stepCopy.surgeries}
          placeholder={stepCopy.surgeriesHint}
        />
      </div>
      <div className="grid gap-2">
        <Label>{stepCopy.medications}</Label>
        <ChipInput
          values={medications}
          onChange={setMedications}
          ariaLabel={stepCopy.medications}
          placeholder={stepCopy.medicationsHint}
        />
      </div>
      <div className="grid gap-2">
        <Label htmlFor="historyText">{stepCopy.freeText}</Label>
        <textarea
          id="historyText"
          className="min-h-16 w-full rounded-lg border border-input bg-transparent px-2.5 py-2 text-sm outline-none placeholder:text-muted-foreground focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50"
          value={historyText}
          onChange={(event) => setHistoryText(event.target.value)}
        />
      </div>
      <div className="grid gap-2">
        <Label>{stepCopy.limitationItems}</Label>
        <ChipInput
          values={limitationItems}
          onChange={setLimitationItems}
          ariaLabel={stepCopy.limitationItems}
          placeholder={stepCopy.limitationItemsHint}
        />
      </div>
      <div className="grid gap-2">
        <Label htmlFor="limitationsText">{stepCopy.limitationsFreeText}</Label>
        <textarea
          id="limitationsText"
          className="min-h-16 w-full rounded-lg border border-input bg-transparent px-2.5 py-2 text-sm outline-none placeholder:text-muted-foreground focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50"
          value={limitationsText}
          onChange={(event) => setLimitationsText(event.target.value)}
        />
      </div>
      <ActionRow
        actions={actions}
        onSave={() =>
          onSave({
            conditions,
            surgeries,
            medications,
            history_free_text: historyText,
            limitation_items: limitationItems,
            limitations_free_text: limitationsText,
          })
        }
      />
    </div>
  )
}

export function GoalsForm({
  initial,
  actions,
  onSave,
}: {
  initial: { [key: string]: unknown }
  actions: FormActions
  onSave: (body: GoalsBody) => void
}) {
  const [chips, setChips] = useState(asList(initial.chips))
  const [freeText, setFreeText] = useState(asString(initial.free_text))
  const stepCopy = copy.onboarding.steps.goals

  return (
    <div className="grid gap-5">
      <div className="grid gap-2">
        <Label>{stepCopy.title}</Label>
        <p className="text-sm text-muted-foreground">{stepCopy.chipsHint}</p>
        <ChipInput
          values={chips}
          onChange={setChips}
          suggestions={[...copy.onboarding.goalSuggestions]}
          ariaLabel={stepCopy.title}
        />
      </div>
      <div className="grid gap-2">
        <Label htmlFor="goalsText">{stepCopy.freeText}</Label>
        <textarea
          id="goalsText"
          className="min-h-16 w-full rounded-lg border border-input bg-transparent px-2.5 py-2 text-sm outline-none placeholder:text-muted-foreground focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50"
          value={freeText}
          onChange={(event) => setFreeText(event.target.value)}
        />
      </div>
      <ActionRow
        actions={actions}
        onSave={() => onSave({ chips, free_text: freeText })}
      />
    </div>
  )
}

export function ExperienceForm({
  initial,
  actions,
  onSave,
}: {
  initial: { [key: string]: unknown }
  actions: FormActions
  onSave: (body: ExperienceBody) => void
}) {
  const [experiences, setExperiences] = useState(asList(initial.experiences))
  const [freeText, setFreeText] = useState(asString(initial.free_text))
  const stepCopy = copy.onboarding.steps.experience

  return (
    <div className="grid gap-5">
      <div className="grid gap-2">
        <p className="text-sm text-muted-foreground">{stepCopy.chipsHint}</p>
        <ChipInput
          values={experiences}
          onChange={setExperiences}
          suggestions={[...copy.onboarding.experienceSuggestions]}
          ariaLabel={stepCopy.title}
        />
      </div>
      <div className="grid gap-2">
        <Label htmlFor="experienceText">{stepCopy.freeText}</Label>
        <textarea
          id="experienceText"
          className="min-h-16 w-full rounded-lg border border-input bg-transparent px-2.5 py-2 text-sm outline-none placeholder:text-muted-foreground focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50"
          value={freeText}
          onChange={(event) => setFreeText(event.target.value)}
        />
      </div>
      <ActionRow
        actions={actions}
        onSave={() => onSave({ experiences, free_text: freeText })}
      />
    </div>
  )
}

"use client"

import { AnimatePresence, motion, useReducedMotion } from "motion/react"
import Link from "next/link"
import { useRouter } from "next/navigation"
import { useCallback, useEffect, useRef, useState } from "react"
import { toast } from "sonner"

import { ChipInput } from "@/components/chip-input"
import { SignOutButton } from "@/components/sign-out-button"
import { Button } from "@/components/ui/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Skeleton } from "@/components/ui/skeleton"
import {
  apiGet,
  apiPost,
  apiPut,
  ApiError,
  type PutBody,
} from "@/lib/api-client/client"
import type { components } from "@/lib/api-client/schema"
import { copy } from "@/lib/copy"
import { cn } from "@/lib/utils"

type OnboardingState = components["schemas"]["PatientOnboardingState"]
type ProfileBody = components["schemas"]["ProfileStepRequest"]
type HistoryBody = components["schemas"]["HistoryStepRequest"]
type GoalsBody = components["schemas"]["GoalsStepRequest"]
type ExperienceBody = components["schemas"]["ExperienceStepRequest"]

type OnboardingPath =
  | "/api/v1/patients/me/onboarding/profile"
  | "/api/v1/patients/me/onboarding/history"
  | "/api/v1/patients/me/onboarding/goals"
  | "/api/v1/patients/me/onboarding/experience"

const STEP_KEYS = [
  "intro",
  "policy",
  "profile",
  "history",
  "goals",
  "experience",
] as const

const POLICY_VERSION = "2026-11-01"

const TIMEZONES: string[] =
  typeof Intl !== "undefined" &&
  typeof (Intl as { supportedValuesOf?: (key: string) => string[] })
    .supportedValuesOf === "function"
    ? (Intl as { supportedValuesOf: (key: string) => string[] }).supportedValuesOf(
        "timeZone",
      )
    : []

function asString(value: unknown): string {
  return typeof value === "string" ? value : ""
}

function asList(value: unknown): string[] {
  if (!Array.isArray(value)) return []
  return value.filter((item): item is string => typeof item === "string")
}

export default function OnboardingPage() {
  const router = useRouter()
  const reducedMotion = useReducedMotion()
  const [state, setState] = useState<OnboardingState | null>(null)
  const [failed, setFailed] = useState(false)
  const [index, setIndex] = useState(0)
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    let cancelled = false
    apiGet<"/api/v1/patients/me/onboarding">("/api/v1/patients/me/onboarding")
      .then((body) => {
        if (cancelled) return
        setState(body)
        const resume = STEP_KEYS.indexOf(
          body.resume_step as (typeof STEP_KEYS)[number],
        )
        setIndex(resume === -1 ? 0 : resume)
      })
      .catch(() => {
        if (!cancelled) setFailed(true)
      })
    return () => {
      cancelled = true
    }
  }, [])

  const advance = useCallback(() => {
    setIndex((current) => Math.min(current + 1, STEP_KEYS.length - 1))
  }, [])

  const saveStep = useCallback(
    async <P extends OnboardingPath>(path: P, body: PutBody<P>) => {
      setSaving(true)
      try {
        const next = (await apiPut(path, body)) as OnboardingState
        setState(next)
        if (next.onboarding_status === "COMPLETED") {
          toast.success(copy.onboarding.finished)
          router.replace("/app")
          return
        }
        advance()
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) {
          // The session cookie is gone (expired/cleared) — send the patient
          // to sign in rather than silently dropping their save.
          setFailed(true)
        } else {
          toast.error(copy.common.errors.generic)
        }
      } finally {
        setSaving(false)
      }
    },
    [advance, router],
  )

  if (failed) {
    return (
      <main className="flex min-h-screen items-center justify-center p-6">
        <Card className="w-full max-w-md">
          <CardContent className="grid gap-4 pt-6">
            <p>{copy.auth.errors.sessionExpired}</p>
            <Button
              render={<Link href="/login" />}
              nativeButton={false}
              className="justify-self-start"
            >
              {copy.auth.login.submit}
            </Button>
          </CardContent>
        </Card>
      </main>
    )
  }

  if (state === null) {
    return (
      <main className="flex min-h-screen items-center justify-center p-6">
        <Card className="w-full max-w-lg">
          <CardContent className="grid gap-3 pt-6">
            <Skeleton className="h-7 w-2/3" />
            <Skeleton className="h-4 w-full" />
            <Skeleton className="h-4 w-4/5" />
          </CardContent>
        </Card>
      </main>
    )
  }

  const step = STEP_KEYS[index]

  return (
    <main className="flex min-h-screen flex-col items-center p-6">
      <div className="w-full max-w-lg flex-1 py-8">
        <header className="mb-6 flex items-start justify-between gap-4">
          <div>
            <h1 className="text-display-2 text-foreground">
              {copy.onboarding.title}
            </h1>
            <p className="mt-1 text-text-secondary">{copy.onboarding.subtitle}</p>
          </div>
          <SignOutButton />
        </header>

        <ProgressRail index={index} />

        <AnimatePresence mode="wait" initial={false}>
          <motion.div
            key={step}
            initial={{ opacity: 0, y: reducedMotion ? 0 : 12 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: reducedMotion ? 0 : -12 }}
            transition={{ duration: 0.25, ease: "easeOut" }}
          >
            <Card>
              <CardHeader>
                <CardTitle className="text-display-3">
                  {copy.onboarding.steps[step].title}
                </CardTitle>
                <CardDescription>
                  {copy.onboarding.steps[step].subtitle}
                </CardDescription>
              </CardHeader>
              <CardContent>
                {step === "intro" && (
                  <IntroStep onDone={advance} />
                )}
                {step === "policy" && (
                  <PolicyStep
                    accepted={state.consent_accepted}
                    onDone={advance}
                    onSessionExpired={() => setFailed(true)}
                  />
                )}
                {step === "profile" && (
                  <ProfileStep
                    initial={state.steps.profile ?? {}}
                    saving={saving}
                    onSave={(body) => saveStep("/api/v1/patients/me/onboarding/profile", body)}
                    onSkip={() => saveStep("/api/v1/patients/me/onboarding/profile", {})}
                  />
                )}
                {step === "history" && (
                  <HistoryStep
                    initialHistory={state.steps.history ?? {}}
                    initialLimitations={state.steps.practical_limitations ?? {}}
                    saving={saving}
                    onSave={(body) => saveStep("/api/v1/patients/me/onboarding/history", body)}
                    onSkip={() => saveStep("/api/v1/patients/me/onboarding/history", {})}
                  />
                )}
                {step === "goals" && (
                  <GoalsStep
                    initial={state.steps.goals ?? {}}
                    saving={saving}
                    onSave={(body) => saveStep("/api/v1/patients/me/onboarding/goals", body)}
                    onSkip={() => saveStep("/api/v1/patients/me/onboarding/goals", {})}
                  />
                )}
                {step === "experience" && (
                  <ExperienceStep
                    initial={state.steps.experience ?? {}}
                    saving={saving}
                    onSave={(body) => saveStep("/api/v1/patients/me/onboarding/experience", body)}
                    onSkip={() => saveStep("/api/v1/patients/me/onboarding/experience", {})}
                  />
                )}
              </CardContent>
            </Card>
          </motion.div>
        </AnimatePresence>
      </div>
    </main>
  )
}

function ProgressRail({ index }: { index: number }) {
  return (
    <ol
      className="mb-6 flex items-center gap-1"
      aria-label={`${copy.onboarding.stepLabel} ${index + 1} ${copy.onboarding.ofLabel} ${STEP_KEYS.length}`}
    >
      {STEP_KEYS.map((key, i) => (
        <li key={key} className="flex flex-1 items-center gap-1">
          <span
            className={cn(
              "flex size-7 shrink-0 items-center justify-center rounded-full border text-xs font-medium",
              i < index && "border-primary bg-primary text-primary-foreground",
              i === index && "border-primary text-primary",
              i > index && "border-border text-muted-foreground",
            )}
          >
            {i + 1}
          </span>
          {i < STEP_KEYS.length - 1 && (
            <span
              className={cn(
                "h-px flex-1",
                i < index ? "bg-primary/50" : "bg-border",
              )}
            />
          )}
        </li>
      ))}
    </ol>
  )
}

function IntroStep({ onDone }: { onDone: () => void }) {
  const items = copy.onboarding.steps.intro.items
  return (
    <div className="grid gap-6">
      <ol className="grid gap-3">
        {items.map((item) => (
          <li key={item.number} className="flex gap-3">
            <span className="font-serif text-lg text-primary">{item.number}</span>
            <div>
              <p className="font-medium">{item.title}</p>
              <p className="text-sm text-text-secondary">{item.description}</p>
            </div>
          </li>
        ))}
      </ol>
      <p className="rounded-lg bg-accent p-3 text-sm text-text-secondary">
        {copy.onboarding.steps.intro.privacy}
      </p>
      <div className="flex justify-end">
        <Button type="button" onClick={onDone}>
          {copy.common.actions.continue}
        </Button>
      </div>
    </div>
  )
}

function PolicyStep({
  accepted,
  onDone,
  onSessionExpired,
}: {
  accepted: boolean
  onDone: () => void
  onSessionExpired: () => void
}) {
  const [reachedBottom, setReachedBottom] = useState(accepted)
  const [checked, setChecked] = useState(accepted)
  const scrollRef = useRef<HTMLDivElement>(null)

  // Content that fits without a scrollbar can be "read" immediately —
  // otherwise the checkbox would be unreachable.
  useEffect(() => {
    const el = scrollRef.current
    if (el !== null && el.scrollHeight <= el.clientHeight + 8) {
      setReachedBottom(true)
    }
  }, [])

  async function handleAccept() {
    try {
      await apiPost("/api/v1/consent", { policy_version: POLICY_VERSION })
      toast.success(copy.onboarding.steps.policy.accepted)
      onDone()
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        // The session cookie is gone — surface it instead of swallowing.
        onSessionExpired()
      } else {
        toast.error(copy.common.errors.generic)
      }
    }
  }

  return (
    <div className="grid gap-4">
      <div
        ref={scrollRef}
        className="max-h-56 overflow-y-auto rounded-lg border border-border bg-secondary p-4 text-sm"
        onScroll={(event) => {
          const el = event.currentTarget
          if (el.scrollTop + el.clientHeight >= el.scrollHeight - 8) {
            setReachedBottom(true)
          }
        }}
      >
        <h3 className="font-medium">{copy.onboarding.steps.policy.policyHeading}</h3>
        <ul className="mt-2 grid gap-2">
          {copy.onboarding.steps.policy.policyBody.map((paragraph) => (
            <li key={paragraph}>{paragraph}</li>
          ))}
        </ul>
      </div>
      {!reachedBottom && (
        <p className="text-sm text-muted-foreground">
          {copy.onboarding.steps.policy.scrollHint}
        </p>
      )}
      <label className="flex items-start gap-2 text-sm">
        <input
          type="checkbox"
          className="mt-0.5 size-4 accent-[var(--primary)]"
          checked={checked}
          disabled={!reachedBottom}
          onChange={(event) => setChecked(event.target.checked)}
        />
        {copy.onboarding.steps.policy.accept}
      </label>
      <div className="flex justify-end">
        <Button
          type="button"
          onClick={handleAccept}
          disabled={!checked}
        >
          {copy.common.actions.continue}
        </Button>
      </div>
    </div>
  )
}

function StepActions({
  saving,
  isLast,
  onSave,
  onSkip,
}: {
  saving: boolean
  isLast?: boolean
  onSave: () => void
  onSkip: () => void
}) {
  return (
    <div className="flex items-center justify-between">
      <Button type="button" variant="ghost" onClick={onSkip} disabled={saving}>
        {copy.onboarding.skipForNow}
      </Button>
      <Button type="button" onClick={onSave} disabled={saving}>
        {saving
          ? copy.onboarding.saving
          : isLast
            ? copy.onboarding.finish
            : copy.onboarding.saveAndContinue}
      </Button>
    </div>
  )
}

function ProfileStep({
  initial,
  saving,
  onSave,
  onSkip,
}: {
  initial: { [key: string]: unknown }
  saving: boolean
  onSave: (body: ProfileBody) => void
  onSkip: () => void
}) {
  const [preferredName, setPreferredName] = useState(
    asString(initial.preferred_name),
  )
  const [dateOfBirth, setDateOfBirth] = useState(asString(initial.date_of_birth))
  const [timezone, setTimezone] = useState(
    () => Intl.DateTimeFormat().resolvedOptions().timeZone,
  )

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
          className="h-9 rounded-lg border border-input bg-transparent px-2 text-sm outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50"
          value={timezone}
          onChange={(event) => setTimezone(event.target.value)}
        >
          {TIMEZONES.map((zone) => (
            <option key={zone} value={zone}>
              {zone.replaceAll("_", " ")}
            </option>
          ))}
        </select>
        <p className="text-sm text-muted-foreground">
          {copy.onboarding.steps.profile.timezoneHint}
        </p>
      </div>
      <StepActions
        saving={saving}
        onSave={() =>
          onSave({
            preferred_name: preferredName,
            date_of_birth: dateOfBirth === "" ? null : dateOfBirth,
            timezone,
          })
        }
        onSkip={onSkip}
      />
    </div>
  )
}

function HistoryStep({
  initialHistory,
  initialLimitations,
  saving,
  onSave,
  onSkip,
}: {
  initialHistory: { [key: string]: unknown }
  initialLimitations: { [key: string]: unknown }
  saving: boolean
  onSave: (body: HistoryBody) => void
  onSkip: () => void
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
      <StepActions
        saving={saving}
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
        onSkip={onSkip}
      />
    </div>
  )
}

function GoalsStep({
  initial,
  saving,
  onSave,
  onSkip,
}: {
  initial: { [key: string]: unknown }
  saving: boolean
  onSave: (body: GoalsBody) => void
  onSkip: () => void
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
      <StepActions
        saving={saving}
        onSave={() => onSave({ chips, free_text: freeText })}
        onSkip={onSkip}
      />
    </div>
  )
}

function ExperienceStep({
  initial,
  saving,
  onSave,
  onSkip,
}: {
  initial: { [key: string]: unknown }
  saving: boolean
  onSave: (body: ExperienceBody) => void
  onSkip: () => void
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
      <StepActions
        saving={saving}
        isLast
        onSave={() => onSave({ experiences, free_text: freeText })}
        onSkip={onSkip}
      />
    </div>
  )
}

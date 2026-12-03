"use client"

import { useQueryClient } from "@tanstack/react-query"
import { AnimatePresence, motion, useReducedMotion } from "motion/react"
import Link from "next/link"
import { useRouter } from "next/navigation"
import { useCallback, useEffect, useRef, useState } from "react"
import { toast } from "sonner"

import {
  ExperienceForm,
  GoalsForm,
  HistoryForm,
  ProfileBasicsForm,
  type FormActions,
} from "@/components/profile-forms"
import { SignOutButton } from "@/components/sign-out-button"
import { Button } from "@/components/ui/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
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
import { patientKeys } from "@/lib/patient-queries"
import { cn } from "@/lib/utils"

type OnboardingState = components["schemas"]["PatientOnboardingState"]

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

export default function OnboardingPage() {
  const router = useRouter()
  const queryClient = useQueryClient()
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
        // Keep the patient-app gate's cache in step, so leaving the wizard
        // doesn't bounce off a stale "not finished" state.
        queryClient.setQueryData(patientKeys.onboarding, next)
        // Every step visited (skipped ones stay on the clarification list):
        // the wizard is done and the patient app opens.
        if (next.wizard_completed) {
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
    [advance, queryClient, router],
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
  // Steps 3–6 offer "Skip for now" (saves the step empty → missingFields).
  const stepActions = (onSkip: () => void, isLast = false): FormActions => ({
    saving,
    submitLabel: isLast ? copy.onboarding.finish : copy.onboarding.saveAndContinue,
    savingLabel: copy.onboarding.saving,
    secondaryLabel: copy.onboarding.skipForNow,
    onSecondary: onSkip,
  })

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
                  <ProfileBasicsForm
                    initial={state.steps.profile ?? {}}
                    actions={stepActions(() =>
                      saveStep("/api/v1/patients/me/onboarding/profile", {}),
                    )}
                    onSave={(body) => saveStep("/api/v1/patients/me/onboarding/profile", body)}
                  />
                )}
                {step === "history" && (
                  <HistoryForm
                    initialHistory={state.steps.history ?? {}}
                    initialLimitations={state.steps.practical_limitations ?? {}}
                    actions={stepActions(() =>
                      saveStep("/api/v1/patients/me/onboarding/history", {}),
                    )}
                    onSave={(body) => saveStep("/api/v1/patients/me/onboarding/history", body)}
                  />
                )}
                {step === "goals" && (
                  <GoalsForm
                    initial={state.steps.goals ?? {}}
                    actions={stepActions(() =>
                      saveStep("/api/v1/patients/me/onboarding/goals", {}),
                    )}
                    onSave={(body) => saveStep("/api/v1/patients/me/onboarding/goals", body)}
                  />
                )}
                {step === "experience" && (
                  <ExperienceForm
                    initial={state.steps.experience ?? {}}
                    actions={stepActions(
                      () => saveStep("/api/v1/patients/me/onboarding/experience", {}),
                      true,
                    )}
                    onSave={(body) => saveStep("/api/v1/patients/me/onboarding/experience", body)}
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

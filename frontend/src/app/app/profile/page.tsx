"use client"

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { InfoIcon } from "lucide-react"
import { useState } from "react"
import { toast } from "sonner"

import {
  asList,
  asString,
  ExperienceForm,
  GoalsForm,
  HistoryForm,
  ProfileBasicsForm,
  type FormActions,
} from "@/components/profile-forms"
import { SignOutButton } from "@/components/sign-out-button"
import { Button } from "@/components/ui/button"
import { Card, CardAction, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import { apiPut, type PutBody } from "@/lib/api-client/client"
import type { components } from "@/lib/api-client/schema"
import { copy } from "@/lib/copy"
import { missingFieldLabel } from "@/lib/missing-fields"
import { formatInstant } from "@/lib/patient-format"
import {
  fetchConsent,
  fetchMe,
  fetchOnboarding,
  patientKeys,
} from "@/lib/patient-queries"
import { fill } from "@/lib/template"

type OnboardingState = components["schemas"]["PatientOnboardingState"]
type Section = "profile" | "history" | "goals" | "experience"
type SectionPath =
  | "/api/v1/patients/me/onboarding/profile"
  | "/api/v1/patients/me/onboarding/history"
  | "/api/v1/patients/me/onboarding/goals"
  | "/api/v1/patients/me/onboarding/experience"
// One save shape per section: the path and its own request body, paired.
type SaveVars = {
  [P in SectionPath]: { path: P; body: PutBody<P> }
}[SectionPath]

const t = copy.patientApp.profile
const steps = copy.onboarding.steps

/**
 * Profile tab (plan §6.2): view/edit profile basics, history & limitations,
 * goals and exercise experience, plus consent status. Edits save through the
 * same per-step endpoints as the onboarding wizard, so `missing_fields` (the
 * clinician's clarification list) stays in step automatically.
 */
export default function PatientProfilePage() {
  const queryClient = useQueryClient()
  const onboarding = useQuery({ queryKey: patientKeys.onboarding, queryFn: fetchOnboarding })
  const me = useQuery({ queryKey: patientKeys.me, queryFn: fetchMe })
  const consent = useQuery({ queryKey: patientKeys.consent, queryFn: fetchConsent })
  const [editing, setEditing] = useState<Section | null>(null)

  const save = useMutation({
    mutationFn: (vars: SaveVars): Promise<OnboardingState> =>
      apiPut<SectionPath>(vars.path, vars.body as PutBody<SectionPath>),
    onSuccess: (next) => {
      queryClient.setQueryData(patientKeys.onboarding, next)
      // A timezone change moves the patient's "today".
      void queryClient.invalidateQueries({ queryKey: patientKeys.today })
      void queryClient.invalidateQueries({ queryKey: patientKeys.plan })
      void queryClient.invalidateQueries({ queryKey: patientKeys.history })
      toast.success(t.saved)
      setEditing(null)
    },
    onError: () => toast.error(copy.common.errors.generic),
  })

  if (onboarding.isLoading) {
    return (
      <div className="grid gap-4" aria-busy="true">
        <Skeleton className="h-9 w-40" />
        {[0, 1, 2].map((key) => (
          <Skeleton key={key} className="h-36 w-full rounded-xl" />
        ))}
      </div>
    )
  }
  // A failed background refetch keeps the cached profile (and any open form).
  if (!onboarding.data) {
    return (
      <Card>
        <CardContent className="grid gap-4 pt-6">
          <p>{copy.patientApp.loadFailed}</p>
          <Button className="justify-self-start" onClick={() => void onboarding.refetch()}>
            {copy.common.actions.retry}
          </Button>
        </CardContent>
      </Card>
    )
  }

  const state = onboarding.data
  const profile = state.steps.profile ?? {}
  const history = state.steps.history ?? {}
  const structured = (history.structured ?? {}) as Record<string, unknown>
  const limitations = state.steps.practical_limitations ?? {}
  const goals = state.steps.goals ?? {}
  const experience = state.steps.experience ?? {}

  const actions: FormActions = {
    saving: save.isPending,
    submitLabel: t.save,
    savingLabel: t.saving,
    secondaryLabel: t.cancel,
    onSecondary: () => setEditing(null),
  }

  const section = (
    key: Section,
    title: string,
    view: React.ReactNode,
    form: React.ReactNode,
  ) => (
    <Card>
      <CardHeader>
        <CardTitle className="text-title">{title}</CardTitle>
        {editing !== key && (
          <CardAction>
            <Button variant="outline" onClick={() => setEditing(key)}>
              {t.edit}
            </Button>
          </CardAction>
        )}
      </CardHeader>
      <CardContent>{editing === key ? form : view}</CardContent>
    </Card>
  )

  return (
    <main className="grid gap-6">
      <header>
        <h1 className="text-display-2 text-foreground">{t.title}</h1>
        <p className="mt-1 text-text-secondary">{t.subtitle}</p>
      </header>

      {state.missing_fields.length > 0 && (
        <div role="status" className="flex gap-3 rounded-xl border border-primary/25 bg-primary/8 p-4">
          <InfoIcon className="mt-0.5 size-5 shrink-0 text-primary" aria-hidden="true" />
          <div>
            <p className="font-medium">{t.missing.title}</p>
            <p className="text-sm text-text-secondary">
              {t.missing.body} {state.missing_fields.map(missingFieldLabel).join(", ")}
            </p>
          </div>
        </div>
      )}

      {section(
        "profile",
        steps.profile.title,
        <Fields
          rows={[
            [t.preferredName, asString(profile.preferred_name)],
            [t.dateOfBirth, asString(profile.date_of_birth)],
            [t.timezone, state.timezone.replaceAll("_", " ")],
          ]}
        />,
        <ProfileBasicsForm
          initial={profile}
          initialTimezone={state.timezone}
          actions={actions}
          onSave={(body) =>
            save.mutate({ path: "/api/v1/patients/me/onboarding/profile", body })
          }
        />,
      )}

      {section(
        "history",
        steps.history.title,
        <Fields
          rows={[
            [t.conditions, asList(structured.conditions).join(", ")],
            [t.surgeries, asList(structured.surgeries).join(", ")],
            [t.medications, asList(structured.medications).join(", ")],
            [t.notes, asString(history.free_text)],
            [t.limitations, [...asList(limitations.items), asString(limitations.free_text)].filter(Boolean).join(" · ")],
          ]}
        />,
        <HistoryForm
          initialHistory={history}
          initialLimitations={limitations}
          actions={actions}
          onSave={(body) =>
            save.mutate({ path: "/api/v1/patients/me/onboarding/history", body })
          }
        />,
      )}

      {section(
        "goals",
        steps.goals.title,
        <Fields
          rows={[
            [t.goals, asList(goals.chips).join(", ")],
            [t.notes, asString(goals.free_text)],
          ]}
        />,
        <GoalsForm
          initial={goals}
          actions={actions}
          onSave={(body) => save.mutate({ path: "/api/v1/patients/me/onboarding/goals", body })}
        />,
      )}

      {section(
        "experience",
        steps.experience.title,
        <Fields
          rows={[
            [t.experience, asList(experience.experiences).join(", ")],
            [t.notes, asString(experience.free_text)],
          ]}
        />,
        <ExperienceForm
          initial={experience}
          actions={actions}
          onSave={(body) =>
            save.mutate({ path: "/api/v1/patients/me/onboarding/experience", body })
          }
        />,
      )}

      <Card>
        <CardHeader>
          <CardTitle className="text-title">{t.consent.title}</CardTitle>
        </CardHeader>
        <CardContent className="grid gap-4">
          {consent.isLoading ? (
            <Skeleton className="h-5 w-2/3" />
          ) : consent.data ? (
            <p className="text-text-secondary">
              {fill(t.consent.accepted, {
                version: consent.data.policy_version,
                date: formatInstant(consent.data.accepted_at, state.timezone),
              })}
            </p>
          ) : (
            <p className="text-text-secondary">{t.consent.notAccepted}</p>
          )}
          <div className="flex items-center justify-between gap-4 border-t border-border pt-4">
            <div className="min-w-0">
              {me.data && (
                <>
                  <p className="truncate font-medium">{me.data.name ?? me.data.email}</p>
                  <p className="truncate text-sm text-text-secondary">{me.data.email}</p>
                </>
              )}
            </div>
            <SignOutButton className="h-11 px-4" />
          </div>
        </CardContent>
      </Card>
    </main>
  )
}

function Fields({ rows }: { rows: [string, string][] }) {
  return (
    <dl className="grid gap-3 sm:grid-cols-[10rem_1fr]">
      {rows.map(([label, value]) => (
        <div key={label} className="grid gap-0.5 sm:contents">
          <dt className="text-sm text-text-secondary">{label}</dt>
          <dd className={value ? "" : "text-muted-foreground"}>{value || t.notProvided}</dd>
        </div>
      ))}
    </dl>
  )
}

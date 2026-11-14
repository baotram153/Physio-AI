"use client"

import { useParams, useRouter } from "next/navigation"
import { useEffect, useState } from "react"

import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import { apiGet, ApiError } from "@/lib/api-client/client"
import type { components } from "@/lib/api-client/schema"
import { copy } from "@/lib/copy"

type PatientDetail = components["schemas"]["PatientDetail"]

const MISSING_FIELD_LABELS: Record<string, string> = {
  profile: copy.patients.record.missingFields.profile,
  history: copy.patients.record.missingFields.history,
  goals: copy.patients.record.missingFields.goals,
  experience: copy.patients.record.missingFields.experience,
}

function asString(value: unknown): string {
  return typeof value === "string" ? value : ""
}

function asList(value: unknown): string[] {
  if (!Array.isArray(value)) return []
  return value.filter((item): item is string => typeof item === "string")
}

/**
 * Clinician patient record (plan §6.2 patient detail, task-5 scope):
 * profile summary, onboarding status and the missing-fields /
 * clarification-request list. Tabs for assessments, plans, feedback and
 * audit arrive with task 8.
 */
export default function PatientRecordPage() {
  const params = useParams<{ patientId: string }>()
  const router = useRouter()
  const [patient, setPatient] = useState<PatientDetail | null>(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    let cancelled = false
    apiGet<"/api/v1/patients/{patient_id}">(`/api/v1/patients/${params.patientId}`)
      .then((body) => {
        if (!cancelled) setPatient(body)
      })
      .catch((error) => {
        if (!cancelled && !(error instanceof ApiError && error.status === 401)) {
          setFailed(true)
        }
      })
    return () => {
      cancelled = true
    }
  }, [params.patientId])

  if (failed) {
    return (
      <main className="mx-auto w-full max-w-3xl p-6">
        <p className="text-destructive">{copy.common.errors.generic}</p>
      </main>
    )
  }

  if (patient === null) {
    return (
      <main className="mx-auto w-full max-w-3xl p-6">
        <Skeleton className="h-8 w-1/3" />
        <Skeleton className="mt-6 h-40 w-full" />
      </main>
    )
  }

  const history = (patient.history.structured ?? {}) as { [key: string]: unknown }
  const goals = asList(patient.goals.chips)

  return (
    <main className="mx-auto w-full max-w-3xl p-6">
      <Button
        variant="ghost"
        className="mb-4"
        onClick={() => router.push("/clinician")}
      >
        {copy.patients.record.backToList}
      </Button>

      <h1 className="text-display-2 text-foreground">
        {patient.name ?? patient.email ?? "Invited patient"}
      </h1>
      <div className="mt-2 flex flex-wrap items-center gap-1.5">
        {patient.onboarding_status === "COMPLETED" ? (
          <Badge variant="outline" className="text-success">
            {copy.patients.record.onboarding.completed}
          </Badge>
        ) : (
          <Badge variant="destructive">
            {copy.patients.record.onboarding.inProgress}
          </Badge>
        )}
        <Badge variant="outline">
          {copy.patients.fields.timezone}: {patient.timezone}
        </Badge>
      </div>

      <div className="mt-8 grid gap-4">
        <Card>
          <CardHeader>
            <CardTitle className="text-display-3">
              {copy.patients.record.missingFields.heading}
            </CardTitle>
            <CardDescription>
              {copy.patients.record.missingFields.hint}
            </CardDescription>
          </CardHeader>
          <CardContent>
            {patient.missing_fields.length === 0 ? (
              <p className="text-text-secondary">
                {copy.patients.record.missingFields.none}
              </p>
            ) : (
              <ul className="grid gap-2">
                {patient.missing_fields.map((field) => (
                  <li
                    key={field}
                    className="flex items-center gap-2 rounded-lg border border-border bg-secondary px-3 py-2 text-sm"
                  >
                    <span
                      aria-hidden="true"
                      className="size-2 rounded-full bg-warning"
                    />
                    {MISSING_FIELD_LABELS[field] ?? field}
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-display-3">
              {copy.patients.record.history}
            </CardTitle>
          </CardHeader>
          <CardContent className="grid gap-3">
            {[
              ...asList(history.conditions),
              ...asList(history.surgeries),
              ...asList(patient.practical_limitations.items),
            ].length === 0 && asString(patient.history.free_text) === "" ? (
              <p className="text-text-secondary">
                {copy.patients.record.noHistory}
              </p>
            ) : (
              <div className="grid gap-2 text-sm">
                {asList(history.conditions).map((condition) => (
                  <p key={condition}>{condition}</p>
                ))}
                {asList(history.surgeries).map((surgery) => (
                  <p key={surgery}>{surgery}</p>
                ))}
                {asString(patient.history.free_text) !== "" && (
                  <p className="text-text-secondary">
                    {asString(patient.history.free_text)}
                  </p>
                )}
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-display-3">
              {copy.patients.record.goals}
            </CardTitle>
          </CardHeader>
          <CardContent>
            {goals.length === 0 ? (
              <p className="text-text-secondary">{copy.patients.record.noGoals}</p>
            ) : (
              <div className="flex flex-wrap gap-1.5">
                {goals.map((goal) => (
                  <Badge key={goal} variant="outline">
                    {goal}
                  </Badge>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </main>
  )
}

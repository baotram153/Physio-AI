"use client"

import { useMemo, useState } from "react"
import { useParams, useRouter } from "next/navigation"
import { toast } from "sonner"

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
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { useMutation, useQuery } from "@tanstack/react-query"
import { apiGet, apiPost, ApiError } from "@/lib/api-client/client"
import type { components } from "@/lib/api-client/schema"
import { copy } from "@/lib/copy"
import { missingFieldLabel } from "@/lib/missing-fields"

type FeedbackEntry = components["schemas"]["FeedbackEntry"]

function asString(value: unknown): string {
  return typeof value === "string" ? value : ""
}

function asList(value: unknown): string[] {
  if (!Array.isArray(value)) return []
  return value.filter((item): item is string => typeof item === "string")
}

/**
 * Clinician patient record (plan §6.2): tabs for Profile, Assessments,
 * Plans, the feedback timeline, and the audit history.
 */
export default function PatientRecordPage() {
  const params = useParams<{ patientId: string }>()
  const router = useRouter()

  const [tab, setTab] = useState("profile")

  const patient = useQuery({
    queryKey: ["patient", params.patientId],
    queryFn: () =>
      apiGet<"/api/v1/patients/{patient_id}">(
        `/api/v1/patients/${params.patientId}`,
      ),
  })
  const assessments = useQuery({
    queryKey: ["assessments", params.patientId],
    queryFn: () =>
      apiGet<"/api/v1/assessments">(
        "/api/v1/assessments",
        new URLSearchParams({ patient_id: params.patientId }),
      ),
    enabled: patient.isSuccess,
  })
  const plans = useQuery({
    queryKey: ["plans", params.patientId],
    queryFn: () =>
      apiGet<"/api/v1/care-plans">(
        "/api/v1/care-plans",
        new URLSearchParams({ patient_id: params.patientId }),
      ),
    enabled: patient.isSuccess,
  })
  const feedback = useQuery({
    queryKey: ["feedback", params.patientId],
    queryFn: () =>
      apiGet<"/api/v1/feedback">(
        "/api/v1/feedback",
        new URLSearchParams({ patient_id: params.patientId }),
      ),
    enabled: patient.isSuccess,
  })
  const audit = useQuery({
    queryKey: ["audit", params.patientId],
    queryFn: () =>
      apiGet<"/api/v1/audit-logs">(
        "/api/v1/audit-logs",
        new URLSearchParams({ patient_id: params.patientId, limit: "100" }),
      ),
    enabled: patient.isSuccess,
  })

  const createPlan = useMutation({
    mutationFn: () =>
      apiPost<"/api/v1/care-plans">("/api/v1/care-plans", {
        patient_id: params.patientId,
      }),
    onSuccess: (plan) =>
      router.push(
        `/clinician/patients/${params.patientId}/plan/${plan.id}`,
      ),
    onError: (error) => {
      if (error instanceof ApiError && error.status === 409) {
        toast.error(error.detail ?? copy.plans.empty)
        void plans.refetch()
      } else if (!(error instanceof ApiError && error.status === 401)) {
        toast.error(copy.common.errors.generic)
      }
    },
  })


  if (patient.isLoading) {
    return (
      <main className="mx-auto w-full max-w-4xl p-6">
        <Skeleton className="h-8 w-1/3" />
        <Skeleton className="mt-6 h-40 w-full" />
      </main>
    )
  }

  if (patient.isError || patient.data === undefined) {
    return (
      <main className="mx-auto w-full max-w-4xl p-6">
        <p className="text-destructive">{copy.common.errors.generic}</p>
      </main>
    )
  }

  const detail = patient.data
  const history = (detail.history.structured ?? {}) as { [key: string]: unknown }

  return (
    <main className="mx-auto w-full max-w-4xl p-6">
      <Button
        variant="ghost"
        className="mb-4"
        onClick={() => router.push("/clinician")}
      >
        {copy.patients.record.backToList}
      </Button>

      <h1 className="text-display-2 text-foreground">
        {detail.name ?? detail.email ?? "Invited patient"}
      </h1>
      <div className="mt-2 flex flex-wrap items-center gap-1.5">
        {detail.onboarding_status === "COMPLETED" ? (
          <Badge variant="outline" className="text-success">
            {copy.patients.record.onboarding.completed}
          </Badge>
        ) : (
          <Badge variant="destructive">
            {copy.patients.record.onboarding.inProgress}
          </Badge>
        )}
        {detail.missing_fields.length > 0 && (
          <Badge variant="outline" className="text-warning">
            {detail.missing_fields.length}{" "}
            {copy.dashboard.chips.missing.label}
          </Badge>
        )}
        <Badge variant="outline">
          {copy.patients.fields.timezone}: {detail.timezone}
        </Badge>
      </div>

      <Tabs value={tab} onValueChange={setTab} className="mt-8">
        <TabsList>
          <TabsTrigger value="profile">{copy.patients.record.history}</TabsTrigger>
          <TabsTrigger value="assessments">{copy.assessments.title}</TabsTrigger>
          <TabsTrigger value="plans">{copy.plans.title}</TabsTrigger>
          <TabsTrigger value="feedback">
            {copy.feedbackTimeline.title}
          </TabsTrigger>
          <TabsTrigger value="audit">{copy.auditTrail.title}</TabsTrigger>
        </TabsList>

        <TabsContent value="profile" className="mt-4 grid gap-4">
          <Card>
            <CardHeader>
              <CardTitle className="text-display-3">
                {copy.patients.record.missingFields.heading}
              </CardTitle>
              {detail.missing_fields.length > 0 && (
                <CardDescription>
                  {copy.patients.record.missingFields.hint}
                </CardDescription>
              )}
            </CardHeader>
            <CardContent>
              {detail.missing_fields.length === 0 ? (
                <p className="text-text-secondary">
                  {copy.patients.record.missingFields.none}
                </p>
              ) : (
                <ul className="grid gap-2">
                  {detail.missing_fields.map((field) => (
                    <li
                      key={field}
                      className="flex items-center gap-2 rounded-lg border border-border bg-secondary px-3 py-2 text-sm"
                    >
                      <span
                        aria-hidden="true"
                        className="size-2 rounded-full bg-warning"
                      />
                      {missingFieldLabel(field)}
                    </li>
                  ))}
                </ul>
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
              {asList(detail.goals.chips).length === 0 ? (
                <p className="text-text-secondary">
                  {copy.patients.record.noGoals}
                </p>
              ) : (
                <div className="flex flex-wrap gap-1.5">
                  {asList(detail.goals.chips).map((goal) => (
                    <Badge key={goal} variant="outline">
                      {goal}
                    </Badge>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-display-3">
                {copy.patients.record.history}
              </CardTitle>
            </CardHeader>
            <CardContent className="grid gap-2 text-sm">
              {[
                ...asList(history.conditions),
                ...asList(history.surgeries),
                ...asList(detail.practical_limitations.items),
              ].length === 0 &&
              asString(detail.history.free_text) === "" ? (
                <p className="text-text-secondary">
                  {copy.patients.record.noHistory}
                </p>
              ) : (
                <div className="grid gap-2">
                  {asList(history.conditions).map((condition) => (
                    <p key={condition}>{condition}</p>
                  ))}
                  {asList(history.surgeries).map((surgery) => (
                    <p key={surgery}>{surgery}</p>
                  ))}
                  {asString(detail.history.free_text) !== "" && (
                    <p className="text-text-secondary">
                      {asString(detail.history.free_text)}
                    </p>
                  )}
                </div>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="assessments" className="mt-4 grid gap-3">
          <div className="flex justify-end">
            <Button
              onClick={() =>
                router.push(
                  `/clinician/patients/${params.patientId}/assessment/new`,
                )
              }
            >
              {copy.assessments.newAssessment}
            </Button>
          </div>
          {assessments.isLoading ? (
            <Skeleton className="h-20 w-full" />
          ) : (assessments.data ?? []).length === 0 ? (
            <p className="text-text-secondary">{copy.assessments.empty}</p>
          ) : (
            (assessments.data ?? []).map((assessment) => (
              <Card key={assessment.id}>
                <CardContent className="flex flex-wrap items-center justify-between gap-3 pt-6">
                  <div className="grid gap-1">
                    <p className="font-medium">
                      {new Date(assessment.created_at).toLocaleDateString()}
                      {assessment.pathway_name ? ` · ${assessment.pathway_name}` : ""}
                      {assessment.stage_name ? ` · ${assessment.stage_name}` : ""}
                    </p>
                    <div className="flex flex-wrap items-center gap-1.5">
                      <Badge variant="outline">
                        {copy.assessments.statuses[assessment.status]}
                      </Badge>
                      {assessment.missing_fields.length > 0 && (
                        <Badge variant="outline" className="text-warning">
                          {assessment.missing_fields.length}{" "}
                          {copy.dashboard.chips.missing.label}
                        </Badge>
                      )}
                    </div>
                  </div>
                  <Button
                    variant="outline"
                    onClick={() =>
                      router.push(
                        `/clinician/patients/${params.patientId}/assessment/${assessment.id}`,
                      )
                    }
                  >
                    {copy.patients.viewRecord}
                  </Button>
                </CardContent>
              </Card>
            ))
          )}
        </TabsContent>

        <TabsContent value="plans" className="mt-4 grid gap-3">
          <div className="flex justify-end">
            <Button
              onClick={() => createPlan.mutate()}
              disabled={createPlan.isPending}
            >
              {copy.plans.newPlan}
            </Button>
          </div>
          {plans.isLoading ? (
            <Skeleton className="h-20 w-full" />
          ) : (plans.data ?? []).length === 0 ? (
            <p className="text-text-secondary">{copy.plans.empty}</p>
          ) : (
            (plans.data ?? []).map((plan) => (
              <Card key={plan.id}>
                <CardContent className="flex flex-wrap items-center justify-between gap-3 pt-6">
                  <div className="grid gap-1">
                    <p className="font-medium">
                      {new Date(plan.created_at).toLocaleDateString()} ·{" "}
                      {copy.plans.review.revision.number} {plan.version}
                    </p>
                    <div className="flex flex-wrap items-center gap-1.5">
                      <Badge variant="outline">
                        {copy.plans.statuses[plan.status]}
                      </Badge>
                      {plan.review_date !== null && (
                        <Badge variant="outline">
                          {copy.plans.review.attribution.reviewOn}: {plan.review_date}
                        </Badge>
                      )}
                    </div>
                  </div>
                  <Button
                    variant="outline"
                    onClick={() =>
                      router.push(
                        `/clinician/patients/${params.patientId}/plan/${plan.id}`,
                      )
                    }
                  >
                    {copy.patients.viewRecord}
                  </Button>
                </CardContent>
              </Card>
            ))
          )}
        </TabsContent>

        <TabsContent value="feedback" className="mt-4 grid gap-3">
          {feedback.isLoading ? (
            <Skeleton className="h-20 w-full" />
          ) : (feedback.data?.entries ?? []).length === 0 ? (
            <p className="text-text-secondary">{copy.feedbackTimeline.empty}</p>
          ) : (
            <Card>
              <CardHeader>
                <CardTitle className="text-display-3">
                  {copy.feedbackTimeline.title}
                </CardTitle>
                <CardDescription>
                  {copy.feedbackTimeline.subtitle}
                </CardDescription>
              </CardHeader>
              <CardContent>
                <ol className="grid gap-3 border-l border-border pl-4">
                  {(feedback.data?.entries ?? []).map((entry) => (
                    <FeedbackRow key={entry.id} entry={entry} />
                  ))}
                </ol>
              </CardContent>
            </Card>
          )}
        </TabsContent>

        <TabsContent value="audit" className="mt-4 grid gap-3">
          {audit.isLoading ? (
            <Skeleton className="h-20 w-full" />
          ) : (audit.data?.entries ?? []).length === 0 ? (
            <p className="text-text-secondary">{copy.auditTrail.empty}</p>
          ) : (
            <Card>
              <CardHeader>
                <CardTitle className="text-display-3">
                  {copy.auditTrail.title}
                </CardTitle>
                <CardDescription>{copy.auditTrail.subtitle}</CardDescription>
              </CardHeader>
              <CardContent>
                <ol className="grid gap-2 text-sm">
                  {(audit.data?.entries ?? []).map((entry) => (
                    <li
                      key={entry.id}
                      className="grid gap-0.5 rounded-lg border border-border bg-secondary px-3 py-2"
                    >
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge variant="outline">{entry.action}</Badge>
                        <span className="text-xs text-muted-foreground">
                          {entry.target_type ?? ""}
                        </span>
                        <span className="ml-auto text-xs text-muted-foreground">
                          {new Date(entry.created_at).toLocaleString()}
                        </span>
                      </div>
                      <span className="text-xs text-text-secondary">
                        {copy.auditTrail.actor}: {entry.actor_role ?? "system"}
                      </span>
                    </li>
                  ))}
                </ol>
              </CardContent>
            </Card>
          )}
        </TabsContent>
      </Tabs>
    </main>
  )
}

function FeedbackRow({ entry }: { entry: FeedbackEntry }) {
  const barriers = useMemo(
    () =>
      entry.barriers
        .map((barrier) => {
          const type = barrier.type
          if (typeof type !== "string") return null
          const labels = copy.feedbackTimeline.barrierLabels
          const known = type as keyof typeof labels
          const label: string = labels[known] ?? type
          return typeof barrier.note === "string" && barrier.note
            ? `${label} (${barrier.note})`
            : label
        })
        .filter((barrier): barrier is string => barrier !== null),
    [entry.barriers],
  )
  const labels = copy.feedbackTimeline
  const symptoms = [
    entry.symptom_response ? labels.symptomLabels[entry.symptom_response] : null,
    entry.symptom_onset ? labels.onsetLabels[entry.symptom_onset] : null,
    entry.symptom_duration ? labels.durationLabels[entry.symptom_duration] : null,
  ].filter((part) => part !== null)
  return (
    <li className="relative grid gap-1 pl-4">
      <span
        aria-hidden="true"
        className="absolute top-1.5 -left-[21px] size-2 rounded-full bg-primary"
      />
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-medium">{entry.exercise_name ?? "—"}</span>
        <Badge variant="outline">
          {copy.feedbackTimeline.completion[entry.completion]}
        </Badge>
        <span className="text-xs text-muted-foreground">{entry.date}</span>
      </div>
      {entry.difficulty !== null && (
        <p className="text-text-secondary">
          {copy.feedbackTimeline.difficulty}: {entry.difficulty}/5
        </p>
      )}
      {entry.sessions_done && entry.sessions_done > 1 ? (
        <p className="text-text-secondary">
          {copy.feedbackTimeline.sessions}: {entry.sessions_done}
        </p>
      ) : null}
      {barriers.length > 0 && (
        <p className="text-text-secondary">
          {copy.feedbackTimeline.barriers}: {barriers.join(", ")}
        </p>
      )}
      {symptoms.length > 0 && (
        <p className="text-text-secondary">
          {copy.feedbackTimeline.symptoms}: {symptoms.join(" · ")}
        </p>
      )}
      {entry.note && <p className="text-text-secondary">“{entry.note}”</p>}
    </li>
  )
}

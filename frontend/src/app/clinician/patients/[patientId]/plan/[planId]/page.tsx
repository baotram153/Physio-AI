"use client"

import Link from "next/link"
import { useEffect, useMemo, useState } from "react"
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
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Skeleton } from "@/components/ui/skeleton"
import { Textarea } from "@/components/ui/textarea"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { DictationButton } from "@/components/dictation-button"
import { MockModeBadge } from "@/components/mock-mode-badge"
import { PlanDiffView, type PlanDiffData } from "@/components/plan-diff"
import {
  itemsFromPlan,
  itemsToPayload,
  PlanItemsEditor,
  type EditableItem,
} from "@/components/plan-items-editor"
import { apiGet, apiPost, apiPut, ApiError } from "@/lib/api-client/client"
import type { components } from "@/lib/api-client/schema"
import { useJob } from "@/lib/jobs"
import { copy } from "@/lib/copy"
import { localIsoDateInDays } from "@/lib/dates"
import { missingFieldLabel } from "@/lib/missing-fields"

type PatientDetail = components["schemas"]["PatientDetail"]

const LIVE_STATUSES = new Set(["DRAFT", "PENDING_REVIEW", "CHANGES_REQUESTED"])
const PAST_PLAN_STATUSES = new Set(["APPROVED", "PAUSED", "ARCHIVED"])
const DAYS_AHEAD_DEFAULT_REVIEW = 28

function defaultReviewDate(): string {
  return localIsoDateInDays(DAYS_AHEAD_DEFAULT_REVIEW)
}

/**
 * Plan review (plan §6.2): required-info gate, AI draft generation, inline
 * editing, request-changes with the animated diff, revision history, and the
 * approval sheet showing the cumulative diff (revision #1 → current) with
 * the +4-week review-date default.
 */
export default function PlanReviewPage() {
  const params = useParams<{ patientId: string; planId: string }>()
  const router = useRouter()
  const queryClient = useQueryClient()

  const plan = useQuery({
    queryKey: ["plan", params.planId],
    queryFn: () =>
      apiGet<"/api/v1/care-plans/{care_plan_id}">(
        `/api/v1/care-plans/${params.planId}`,
      ),
    refetchInterval: (query) =>
      query.state.data?.status === "CHANGES_REQUESTED" ? 10_000 : false,
  })

  const patient = useQuery({
    queryKey: ["patient", params.patientId],
    queryFn: () =>
      apiGet<"/api/v1/patients/{patient_id}">(
        `/api/v1/patients/${params.patientId}`,
      ),
  })
  const feedback = useQuery({
    queryKey: ["feedback", params.patientId],
    queryFn: () =>
      apiGet<"/api/v1/feedback">(
        "/api/v1/feedback",
        new URLSearchParams({ patient_id: params.patientId }),
      ),
  })
  const catalogue = useQuery({
    queryKey: ["exercises"],
    queryFn: () => apiGet<"/api/v1/exercises">("/api/v1/exercises"),
  })

  // Context rail (plan §6.2): SOAP summary + pathway/stage from the latest
  // verified assessment, and the exercises of the patient's previous plan.
  const assessments = useQuery({
    queryKey: ["assessments", params.patientId],
    queryFn: () =>
      apiGet<"/api/v1/assessments">(
        "/api/v1/assessments",
        new URLSearchParams({ patient_id: params.patientId }),
      ),
  })
  const latestVerifiedId =
    assessments.data?.find((row) => row.status === "VERIFIED")?.id ?? null
  const latestAssessment = useQuery({
    queryKey: ["assessment", latestVerifiedId],
    queryFn: () =>
      apiGet<"/api/v1/assessments/{assessment_id}">(
        `/api/v1/assessments/${latestVerifiedId as string}`,
      ),
    enabled: latestVerifiedId !== null,
  })
  const patientPlans = useQuery({
    queryKey: ["plans", params.patientId],
    queryFn: () =>
      apiGet<"/api/v1/care-plans">(
        "/api/v1/care-plans",
        new URLSearchParams({ patient_id: params.patientId }),
      ),
  })
  const previousPlanId =
    patientPlans.data?.find(
      (row) => row.id !== params.planId && PAST_PLAN_STATUSES.has(row.status),
    )?.id ?? null
  const previousPlan = useQuery({
    queryKey: ["plan", previousPlanId],
    queryFn: () =>
      apiGet<"/api/v1/care-plans/{care_plan_id}">(
        `/api/v1/care-plans/${previousPlanId as string}`,
      ),
    enabled: previousPlanId !== null,
  })

  const [items, setItems] = useState<EditableItem[]>([])
  const [dirty, setDirty] = useState(false)
  const [syncedVersion, setSyncedVersion] = useState<number | null>(null)
  const [conflict, setConflict] = useState(false)
  const [draftJobId, setDraftJobId] = useState<string | null>(null)
  const [revisionJobId, setRevisionJobId] = useState<string | null>(null)
  const [prompt, setPrompt] = useState("")
  const [reviewDate, setReviewDate] = useState(defaultReviewDate())
  const [seenRevisions, setSeenRevisions] = useState(0)

  const data = plan.data
  const editable = data !== undefined && LIVE_STATUSES.has(data.status)

  // Mirror the server snapshot into local edit state while the user has no
  // unsaved edits. With unsaved edits, a server version jump (a concurrent
  // clinician save/approve) surfaces the reload prompt instead.
  useEffect(() => {
    if (data === undefined) return
    if (dirty) {
      if (syncedVersion !== null && data.version !== syncedVersion) {
        setConflict(true)
        setSyncedVersion(data.version)
      }
      return
    }
    setItems(itemsFromPlan(data))
    setSyncedVersion(data.version)
  }, [data, dirty, syncedVersion])

  // Track how many revisions were visible, so the diff of a NEW revision
  // (the AI revision that just landed) is surfaced.
  useEffect(() => {
    if (data && data.revisions.length > seenRevisions) {
      setSeenRevisions(data.revisions.length)
    }
  }, [data, seenRevisions])

  const draftJob = useJob(draftJobId)
  const revisionJob = useJob(revisionJobId)

  useEffect(() => {
    if (draftJob.data?.status === "SUCCEEDED") {
      setDraftJobId(null)
      void queryClient.invalidateQueries({ queryKey: ["plan", params.planId] })
    }
  }, [draftJob.data?.status, queryClient, params.planId])

  useEffect(() => {
    if (revisionJob.data?.status === "SUCCEEDED") {
      setRevisionJobId(null)
      void queryClient.invalidateQueries({ queryKey: ["plan", params.planId] })
    }
  }, [revisionJob.data?.status, queryClient, params.planId])

  const generateDraft = useMutation({
    mutationFn: () =>
      apiPost<"/api/v1/care-plans/{care_plan_id}/draft">(
        `/api/v1/care-plans/${params.planId}/draft`,
        undefined,
      ),
    onSuccess: (result) => setDraftJobId(result.job_id),
    onError: (error) => {
      if (!(error instanceof ApiError && error.status === 401)) {
        toast.error(copy.common.errors.generic)
      }
    },
  })

  const saveItems = useMutation({
    mutationFn: () =>
      apiPut<"/api/v1/care-plans/{care_plan_id}/items">(
        `/api/v1/care-plans/${params.planId}/items`,
        {
          expected_version: data?.version ?? 1,
          items: itemsToPayload(items),
        },
      ),
    onSuccess: () => {
      setConflict(false)
      setDirty(false)
      toast.success(copy.plans.review.saved)
      void queryClient.invalidateQueries({ queryKey: ["plan", params.planId] })
    },
    onError: (error) => {
      if (error instanceof ApiError && error.status === 409) {
        setConflict(true)
      } else if (!(error instanceof ApiError && error.status === 401)) {
        toast.error(copy.common.errors.generic)
      }
    },
  })

  const requestChanges = useMutation({
    mutationFn: () =>
      apiPost<"/api/v1/care-plans/{care_plan_id}/revisions">(
        `/api/v1/care-plans/${params.planId}/revisions`,
        { prompt },
      ),
    onSuccess: (result) => {
      setRevisionJobId(result.job_id)
      setPrompt("")
    },
    onError: (error) => {
      if (!(error instanceof ApiError && error.status === 401)) {
        toast.error(copy.common.errors.generic)
      }
    },
  })

  const approve = useMutation({
    mutationFn: () =>
      apiPost<"/api/v1/care-plans/{care_plan_id}/approve">(
        `/api/v1/care-plans/${params.planId}/approve`,
        { expected_version: data?.version ?? 1, review_date: reviewDate },
      ),
    onSuccess: () => {
      toast.success(copy.plans.review.approve.done)
      void queryClient.invalidateQueries({ queryKey: ["plan", params.planId] })
    },
    onError: (error) => {
      if (error instanceof ApiError && error.status === 409) {
        setConflict(true)
      } else if (!(error instanceof ApiError && error.status === 401)) {
        toast.error(copy.common.errors.generic)
      }
    },
  })

  const pauseResume = useMutation({
    mutationFn: () =>
      data?.status === "PAUSED"
        ? apiPost<"/api/v1/care-plans/{care_plan_id}/resume">(
            `/api/v1/care-plans/${params.planId}/resume`,
            undefined,
          )
        : apiPost<"/api/v1/care-plans/{care_plan_id}/pause">(
            `/api/v1/care-plans/${params.planId}/pause`,
            undefined,
          ),
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: ["plan", params.planId] }),
    onError: (error) => {
      if (!(error instanceof ApiError && error.status === 401)) {
        toast.error(copy.common.errors.generic)
      }
    },
  })

  const violations = useMemo(() => {
    const fromJob = revisionJob.data?.result?.violations ?? draftJob.data?.result?.violations
    return Array.isArray(fromJob) ? fromJob : []
  }, [revisionJob.data?.result, draftJob.data?.result])

  const latestRevision = data?.revisions[data.revisions.length - 1]

  if (plan.isLoading) {
    return (
      <main className="mx-auto w-full max-w-5xl p-6">
        <Skeleton className="h-8 w-1/3" />
        <Skeleton className="mt-6 h-64 w-full" />
      </main>
    )
  }

  if (plan.isError || data === undefined) {
    return (
      <main className="mx-auto w-full max-w-5xl p-6">
        <p className="text-destructive">{copy.common.errors.generic}</p>
      </main>
    )
  }

  const busy =
    generateDraft.isPending ||
    draftJob.data?.status === "QUEUED" ||
    draftJob.data?.status === "PROCESSING" ||
    requestChanges.isPending ||
    revisionJob.data?.status === "QUEUED" ||
    revisionJob.data?.status === "PROCESSING"

  // Approve sends the server version, so it must never run over unsaved local
  // edits (the clinician would approve a plan they didn't mean) or while an
  // AI job is about to rewrite the items.
  const approveBlockedReason =
    data.items.length === 0 || data.status === "DRAFT"
      ? copy.plans.review.approve.blockedEmpty
      : dirty
        ? copy.plans.review.approve.blockedUnsaved
        : busy
          ? copy.plans.review.approve.blockedBusy
          : null

  return (
    <main className="mx-auto w-full max-w-5xl p-6">
      <Button
        variant="ghost"
        className="mb-4"
        onClick={() => router.push(`/clinician/patients/${params.patientId}`)}
      >
        {copy.plans.backToPlans}
      </Button>

      <div className="flex flex-wrap items-center gap-2">
        <h1 className="text-display-2 text-foreground">
          {copy.plans.review.title}
        </h1>
        <Badge variant="outline">{copy.plans.statuses[data.status]}</Badge>
        {(data.mock_mode ||
          draftJob.data?.mock_mode === true ||
          revisionJob.data?.mock_mode === true) && <MockModeBadge />}
      </div>
      <p className="mt-1 text-text-secondary">{copy.plans.review.subtitle}</p>

      {data.status === "PAUSED" && (
        <p className="mt-4 rounded-lg border border-warning/40 bg-warning/10 px-3 py-2 text-sm text-warning">
          {copy.plans.review.paused}
        </p>
      )}

      {conflict && (
        <Card className="mt-4 border-destructive/40">
          <CardContent className="flex flex-wrap items-center justify-between gap-3 pt-6">
            <p className="text-sm text-destructive">
              {copy.plans.review.conflict}
            </p>
            <Button
              variant="outline"
              onClick={() => {
                setConflict(false)
                setDirty(false)
                setSyncedVersion(data.version)
                setItems(itemsFromPlan(data))
                void queryClient.invalidateQueries({
                  queryKey: ["plan", params.planId],
                })
              }}
            >
              {copy.plans.review.reload}
            </Button>
          </CardContent>
        </Card>
      )}

      <div className="mt-8 grid gap-6 lg:grid-cols-[1fr_280px]">
        <div className="grid content-start gap-4">
          {/* Required-info gate */}
          {editable && data.required_missing.length > 0 && (
            <Card className="border-warning/40">
              <CardHeader>
                <CardTitle className="text-display-3 text-warning">
                  {copy.plans.review.gate.title}
                </CardTitle>
                <CardDescription>{copy.plans.review.gate.hint}</CardDescription>
              </CardHeader>
              <CardContent className="grid gap-3">
                <ul className="flex flex-wrap gap-1.5">
                  {data.required_missing.map((field) => (
                    <li key={field}>
                      <Badge variant="outline" className="text-warning">
                        {missingFieldLabel(field)}
                      </Badge>
                    </li>
                  ))}
                </ul>
              </CardContent>
            </Card>
          )}

          {/* Generation */}
          {editable && (
            <Card>
              <CardContent className="flex flex-wrap items-center gap-3 pt-6">
                <Button
                  onClick={() => generateDraft.mutate()}
                  disabled={busy || data.required_missing.length > 0}
                >
                  {data.items.length === 0
                    ? copy.plans.review.generate
                    : copy.plans.review.regenerate}
                </Button>
                {busy && (
                  <span aria-live="polite" className="text-sm text-text-secondary">
                    {data.items.length === 0
                      ? copy.plans.review.generating
                      : copy.plans.review.regenerating}
                  </span>
                )}
                {(draftJob.data?.status === "FAILED" ||
                  revisionJob.data?.status === "FAILED") && (
                  <span className="text-sm text-destructive">
                    {copy.plans.review.jobFailed}{" "}
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => generateDraft.mutate()}
                    >
                      {copy.plans.review.retry}
                    </Button>
                  </span>
                )}
              </CardContent>
            </Card>
          )}

          {/* Clamp violations */}
          {violations.length > 0 && (
            <Card className="border-warning/40">
              <CardHeader>
                <CardTitle className="text-display-3 text-warning">
                  {copy.plans.review.violations.title}
                </CardTitle>
                <CardDescription>
                  {copy.plans.review.violations.hint}
                </CardDescription>
              </CardHeader>
              <CardContent>
                <ul className="grid gap-1 text-sm">
                  {violations.map((violation, index) => (
                    <li key={index}>
                      {String(
                        (violation as Record<string, unknown>).field ??
                          (violation as Record<string, unknown>).kind,
                      )}
                    </li>
                  ))}
                </ul>
              </CardContent>
            </Card>
          )}

          {/* Items */}
          {data.items.length === 0 && !editable ? (
            <Card>
              <CardContent className="pt-6">
                <p className="text-text-secondary">
                  {copy.plans.empty}
                </p>
              </CardContent>
            </Card>
          ) : (
            // Approved / paused / archived plans are read-only here (changing
            // one means a new plan that supersedes it), so every control in
            // the editor is disabled — there is no Save for them either.
            <fieldset disabled={!editable} className="contents">
              <PlanItemsEditor
                items={items}
                catalogue={catalogue.data ?? []}
                onChange={(next) => {
                  setItems(next)
                  setDirty(true)
                }}
              />
            </fieldset>
          )}

          {editable && (
            <div className="flex flex-wrap items-center gap-2">
              <Button
                variant="outline"
                onClick={() => saveItems.mutate()}
                disabled={
                  !dirty ||
                  busy ||
                  saveItems.isPending ||
                  items.length === 0 ||
                  items.some((item) => item.rationale.trim().length === 0)
                }
              >
                {saveItems.isPending
                  ? copy.plans.review.saving
                  : copy.plans.review.save}
              </Button>
            </div>
          )}

          {/* Request changes (alternative flow 6) */}
          {editable && (
            <Card>
              <CardHeader>
                <CardTitle className="text-display-3">
                  {copy.plans.review.requestChanges.title}
                </CardTitle>
                <CardDescription>
                  {copy.plans.review.requestChanges.hint}
                </CardDescription>
              </CardHeader>
              <CardContent className="grid gap-3">
                <div className="flex items-start gap-2">
                  <Textarea
                    rows={3}
                    value={prompt}
                    onChange={(event) => setPrompt(event.target.value)}
                    placeholder={copy.plans.review.requestChanges.placeholder}
                    aria-label={copy.plans.review.requestChanges.title}
                  />
                  <DictationButton onTranscribed={setPrompt} />
                </div>
                <Button
                  className="justify-self-start"
                  onClick={() => requestChanges.mutate()}
                  disabled={
                    prompt.trim().length === 0 ||
                    busy ||
                    revisionJob.data?.status === "SUCCEEDED"
                  }
                >
                  {requestChanges.isPending || revisionJobId !== null
                    ? copy.plans.review.requestChanges.submitting
                    : copy.plans.review.requestChanges.submit}
                </Button>
              </CardContent>
            </Card>
          )}

          {/* Diff of the latest revision (when one just landed) */}
          {latestRevision?.diff != null && (
            <Card>
              <CardHeader>
                <CardTitle className="text-display-3">
                  {copy.plans.diff.title}
                </CardTitle>
                <CardDescription>
                  {copy.plans.review.revision.number} {latestRevision.revision_number} ·{" "}
                  {latestRevision.author_type === "AI"
                    ? copy.plans.review.revision.byAi
                    : copy.plans.review.revision.byClinician}
                </CardDescription>
              </CardHeader>
              <CardContent>
                <PlanDiffView diff={latestRevision.diff as PlanDiffData} />
              </CardContent>
            </Card>
          )}
        </div>

        {/* Context rail */}
        <aside className="grid content-start gap-4">
          <Card>
            <CardHeader>
              <CardTitle className="text-display-3">
                {copy.plans.review.contextRail}
              </CardTitle>
            </CardHeader>
            <CardContent className="grid gap-3 text-sm">
              <div>
                <p className="font-medium">
                  {patient.data?.name ?? patient.data?.email ?? ""}
                </p>
                <p className="text-muted-foreground">
                  {patient.data?.timezone}
                </p>
              </div>
              <div>
                <p className="text-xs uppercase tracking-wide text-muted-foreground">
                  {copy.plans.review.latestAssessment}
                </p>
                {latestAssessment.data ? (
                  <div className="mt-1 grid gap-1.5">
                    {latestAssessment.data.pathway_name && (
                      <p className="font-medium">
                        {latestAssessment.data.pathway_name}
                        {latestAssessment.data.stage_name
                          ? ` · ${latestAssessment.data.stage_name}`
                          : ""}
                      </p>
                    )}
                    {(["assessment", "plan"] as const).map((key) => {
                      const text = soapText(latestAssessment.data[key])
                      return text === "" ? null : (
                        <p key={key} className="line-clamp-3 text-text-secondary">
                          <span className="font-medium text-foreground">
                            {copy.assessments.editor.soap[key]}:
                          </span>{" "}
                          {text}
                        </p>
                      )
                    })}
                    <div>
                      <p className="font-medium">{copy.plans.review.restrictions}</p>
                      {restrictionsList(latestAssessment.data.restrictions).length >
                      0 ? (
                        <ul className="grid gap-0.5 text-text-secondary">
                          {restrictionsList(latestAssessment.data.restrictions).map(
                            (line) => (
                              <li key={line}>{line}</li>
                            ),
                          )}
                        </ul>
                      ) : (
                        <p className="text-text-secondary">
                          {copy.plans.review.noRestrictions}
                        </p>
                      )}
                    </div>
                    <Link
                      href={`/clinician/patients/${params.patientId}/assessment/${latestAssessment.data.id}`}
                      className="text-primary underline-offset-4 hover:underline"
                    >
                      {copy.plans.review.openAssessment}
                    </Link>
                  </div>
                ) : (
                  <p className="mt-1 text-text-secondary">
                    {copy.plans.review.noAssessment}
                  </p>
                )}
              </div>
              <div>
                <p className="text-xs uppercase tracking-wide text-muted-foreground">
                  {copy.plans.review.goals}
                </p>
                <ul className="mt-1 grid gap-0.5">
                  {goalsList(patient.data).map((goal) => (
                    <li key={goal}>{goal}</li>
                  ))}
                </ul>
              </div>
              <div>
                <p className="text-xs uppercase tracking-wide text-muted-foreground">
                  {copy.plans.review.previousPlan}
                </p>
                {previousPlan.data && previousPlan.data.items.length > 0 ? (
                  <ul className="mt-1 grid gap-0.5 text-text-secondary">
                    {previousPlan.data.items.map((item) => (
                      <li key={item.id}>
                        {item.exercise_name} · {String(item.dosage.sets)}×
                        {String(item.dosage.reps)}
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="mt-1 text-text-secondary">
                    {copy.plans.review.noPreviousPlan}
                  </p>
                )}
              </div>
              <div>
                <p className="text-xs uppercase tracking-wide text-muted-foreground">
                  {copy.plans.review.recentFeedback}
                </p>
                {feedback.data && feedback.data.entries.length > 0 ? (
                  <ul className="mt-1 grid gap-1">
                    {feedback.data.entries.slice(0, 5).map((entry) => (
                      <li key={entry.id} className="text-text-secondary">
                        {entry.exercise_name ?? "—"} ·{" "}
                        {copy.feedbackTimeline.completion[entry.completion]}
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="mt-1 text-text-secondary">
                    {copy.plans.review.noFeedback}
                  </p>
                )}
              </div>
            </CardContent>
          </Card>

          {/* Revision history */}
          <Card>
            <CardHeader>
              <CardTitle className="text-display-3">
                {copy.plans.review.history}
              </CardTitle>
            </CardHeader>
            <CardContent>
              <ol className="grid gap-2 text-sm">
                {data.revisions.length === 0 && (
                  <li className="text-text-secondary">
                    {copy.plans.review.revision.none}
                  </li>
                )}
                {data.revisions
                  .slice()
                  .reverse()
                  .map((revision) => (
                    <li key={revision.id} className="grid gap-0.5">
                      <span className="font-medium">
                        {copy.plans.review.revision.number} {revision.revision_number} ·{" "}
                        {revision.author_type === "AI"
                          ? copy.plans.review.revision.byAi
                          : copy.plans.review.revision.byClinician}
                      </span>
                      {revision.clinician_prompt && (
                        <span className="text-text-secondary">
                          {copy.plans.review.revision.prompt}:{" "}
                          {revision.clinician_prompt}
                        </span>
                      )}
                      <span className="text-xs text-muted-foreground">
                        {new Date(revision.created_at).toLocaleString()}
                      </span>
                    </li>
                  ))}
              </ol>
            </CardContent>
          </Card>

          {/* Approval / lifecycle */}
          <Card>
            <CardHeader>
              <CardTitle className="text-display-3">
                {copy.plans.review.approve.action}
              </CardTitle>
              {data.latest_approval && (
                <CardDescription>
                  {copy.plans.review.attribution.approvedBy}{" "}
                  {new Date(data.latest_approval.approved_at).toLocaleDateString()}
                  {data.review_date !== null && (
                    <>
                      {" · "}
                      {copy.plans.review.attribution.reviewOn}{" "}
                      {data.review_date}
                    </>
                  )}
                </CardDescription>
              )}
            </CardHeader>
            <CardContent className="grid gap-2">
              {editable && approveBlockedReason !== null && (
                <p className="text-sm text-text-secondary">{approveBlockedReason}</p>
              )}
              {editable && (
                <Dialog>
                  <DialogTrigger
                    render={<Button disabled={approveBlockedReason !== null} />}
                  >
                    {copy.plans.review.approve.action}
                  </DialogTrigger>
                  <DialogContent className="sm:max-w-lg">
                    <DialogHeader>
                      <DialogTitle>
                        {copy.plans.review.approve.title}
                      </DialogTitle>
                      <DialogDescription>
                        {copy.plans.review.approve.summary}
                      </DialogDescription>
                    </DialogHeader>
                    <div className="grid gap-3">
                      <p className="text-sm font-medium">
                        {copy.plans.review.approve.cumulativeDiff}
                      </p>
                      {data.cumulative_diff != null ? (
                        <div className="max-h-64 overflow-y-auto">
                          <PlanDiffView
                            diff={data.cumulative_diff as PlanDiffData}
                          />
                        </div>
                      ) : (
                        <p className="text-sm text-text-secondary">
                          {copy.plans.diff.none}
                        </p>
                      )}
                      <div className="grid gap-1">
                        <Label htmlFor="review-date">
                          {copy.plans.review.approve.reviewDate}
                        </Label>
                        <Input
                          id="review-date"
                          type="date"
                          value={reviewDate}
                          onChange={(event) => setReviewDate(event.target.value)}
                        />
                        <p className="text-xs text-muted-foreground">
                          {copy.plans.review.approve.reviewDateHint}
                        </p>
                      </div>
                    </div>
                    <DialogFooter>
                      <DialogClose render={<Button variant="outline" />}>
                        {copy.common.actions.cancel}
                      </DialogClose>
                      <Button
                        onClick={() => approve.mutate()}
                        disabled={approve.isPending}
                      >
                        {approve.isPending
                          ? copy.plans.review.approve.approving
                          : copy.plans.review.approve.confirm}
                      </Button>
                    </DialogFooter>
                  </DialogContent>
                </Dialog>
              )}
              {(data.status === "APPROVED" || data.status === "PAUSED") && (
                <Button variant="outline" onClick={() => pauseResume.mutate()}>
                  {data.status === "PAUSED"
                    ? copy.plans.review.resume
                    : copy.plans.review.pause}
                </Button>
              )}
            </CardContent>
          </Card>
        </aside>
      </div>
    </main>
  )
}

function soapText(field: unknown): string {
  if (typeof field !== "object" || field === null) return ""
  const content = (field as { content?: unknown }).content
  return typeof content === "string" ? content.trim() : ""
}

function restrictionsList(restrictions: unknown): string[] {
  if (!Array.isArray(restrictions)) return []
  return restrictions.flatMap((row: unknown) => {
    if (typeof row !== "object" || row === null) return []
    const { kind, detail } = row as { kind?: unknown; detail?: unknown }
    // `kind: "none"` is the explicit "no restrictions" marker (required_info).
    if (typeof kind !== "string" || kind === "none") return []
    const label = kind.replace(/_/g, " ")
    return [typeof detail === "string" && detail !== "" ? `${label} — ${detail}` : label]
  })
}

function goalsList(patient: PatientDetail | undefined): string[] {
  const chips = patient?.goals?.chips
  if (!Array.isArray(chips)) return []
  return chips.filter((chip): chip is string => typeof chip === "string")
}

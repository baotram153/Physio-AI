"use client"

import { useParams, useRouter } from "next/navigation"
import { useEffect, useRef } from "react"
import { toast } from "sonner"

import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import { MockModeBadge } from "@/components/mock-mode-badge"
import { SoapEditor } from "@/components/soap-editor"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { apiGet, apiPost, ApiError } from "@/lib/api-client/client"
import { useJob } from "@/lib/jobs"
import { copy } from "@/lib/copy"

/**
 * The assessment page (plan §6.2): processing state (polled job progress →
 * shimmer) then the SOAP editor with confidence / missing-field UX and the
 * Verify action (which triggers the audio purge).
 */
export default function AssessmentPage() {
  const params = useParams<{ patientId: string; assessmentId: string }>()
  const router = useRouter()
  const queryClient = useQueryClient()

  const assessment = useQuery({
    queryKey: ["assessment", params.assessmentId],
    queryFn: () =>
      apiGet<"/api/v1/assessments/{assessment_id}">(
        `/api/v1/assessments/${params.assessmentId}`,
      ),
    refetchInterval: (query) =>
      query.state.data?.status === "IN_PROGRESS" ? 5_000 : false,
  })

  const jobId = assessment.data?.latest_job?.id ?? null
  const job = useJob(jobId)
  const extractTriggered = useRef<string | null>(null)

  const extract = useMutation({
    mutationFn: () =>
      apiPost<"/api/v1/assessments/{assessment_id}/extract">(
        `/api/v1/assessments/${params.assessmentId}/extract`,
        undefined,
      ),
    onSuccess: () => {
      void queryClient.invalidateQueries({
        queryKey: ["assessment", params.assessmentId],
      })
    },
    onError: (error) => {
      if (!(error instanceof ApiError && error.status === 401)) {
        toast.error(copy.common.errors.generic)
      }
    },
  })

  // STT succeeded → start the extraction job (the API is the orchestrator;
  // queue internals stay hidden). Runs at most once per job id.
  const currentJob = job.data
  const readyForExtraction =
    currentJob?.status === "SUCCEEDED" &&
    (currentJob.type === "STT" || currentJob.type === "SOAP_EXTRACTION") &&
    assessment.data?.status === "IN_PROGRESS"
  useEffect(() => {
    if (
      readyForExtraction &&
      currentJob.type === "STT" &&
      extractTriggered.current !== currentJob.id
    ) {
      extractTriggered.current = currentJob.id
      extract.mutate()
    }
  }, [readyForExtraction, currentJob, extract])

  // Extraction finished → refetch the assessment now rather than on the next
  // 5s poll; the editor stays behind the processing state until it arrives.
  const extractionSucceeded =
    readyForExtraction && currentJob.type === "SOAP_EXTRACTION"
  useEffect(() => {
    if (extractionSucceeded) {
      void queryClient.invalidateQueries({
        queryKey: ["assessment", params.assessmentId],
      })
    }
  }, [extractionSucceeded, queryClient, params.assessmentId])

  const pathways = useQuery({
    queryKey: ["pathways"],
    queryFn: () => apiGet<"/api/v1/pathways">("/api/v1/pathways"),
    enabled: assessment.data?.status !== "IN_PROGRESS",
  })

  if (assessment.isLoading) {
    return (
      <main className="mx-auto w-full max-w-3xl p-6">
        <Skeleton className="h-8 w-1/3" />
        <Skeleton className="mt-6 h-64 w-full" />
      </main>
    )
  }

  if (assessment.isError || assessment.data === undefined) {
    return (
      <main className="mx-auto w-full max-w-3xl p-6">
        <p className="text-destructive">{copy.common.errors.generic}</p>
      </main>
    )
  }

  const data = assessment.data
  // Everything short of a FAILED job is "processing" while the assessment is
  // IN_PROGRESS — including a job that already SUCCEEDED but whose result the
  // assessment query hasn't picked up yet. Mounting the editor in that window
  // would seed its local state from the still-empty SOAP fields.
  const processing =
    data.status === "IN_PROGRESS" && currentJob?.status !== "FAILED"

  return (
    <main className="mx-auto w-full max-w-3xl p-6">
      <Button
        variant="ghost"
        className="mb-4"
        onClick={() => router.push(`/clinician/patients/${params.patientId}`)}
      >
        {copy.assessments.backToAssessments}
      </Button>

      <div className="flex flex-wrap items-center gap-2">
        <h1 className="text-display-2 text-foreground">
          {copy.assessments.editor.title}
        </h1>
        <Badge variant="outline">
          {copy.assessments.statuses[data.status]}
        </Badge>
        {(currentJob?.mock_mode === true ||
          data.extraction_meta?.mock === true) && <MockModeBadge />}
      </div>
      <p className="mt-1 text-text-secondary">
        {copy.assessments.editor.subtitle}
      </p>

      <div className="mt-8">
        {processing ? (
          <Card>
            <CardContent className="grid gap-4 pt-6" aria-live="polite">
              <h2 className="text-display-3">
                {copy.assessments.processing.title}
              </h2>
              <p className="text-sm text-text-secondary">
                {copy.assessments.processing.subtitle}
              </p>
              <div className="grid gap-2">
                <Skeleton className="h-20 w-full" />
                <Skeleton className="h-20 w-full" />
                <Skeleton className="h-20 w-full" />
              </div>
            </CardContent>
          </Card>
        ) : data.status === "IN_PROGRESS" &&
          currentJob?.status === "FAILED" &&
          currentJob.type === "STT" ? (
          <Card className="border-destructive/40">
            <CardContent className="grid gap-3 pt-6">
              <h2 className="text-display-3 text-destructive">
                {copy.assessments.processing.failed}
              </h2>
              <Button
                variant="outline"
                className="justify-self-start"
                onClick={() => extract.mutate()}
                disabled={extract.isPending}
              >
                {copy.assessments.processing.continueManually}
              </Button>
            </CardContent>
          </Card>
        ) : data.status === "IN_PROGRESS" &&
          currentJob?.status === "FAILED" &&
          currentJob.type === "SOAP_EXTRACTION" ? (
          <Card className="border-destructive/40">
            <CardContent className="grid gap-3 pt-6">
              <h2 className="text-display-3 text-destructive">
                {copy.assessments.processing.extractFailed}
              </h2>
              <Button
                variant="outline"
                className="justify-self-start"
                onClick={() => extract.mutate()}
                disabled={extract.isPending}
              >
                {copy.common.actions.retry}
              </Button>
            </CardContent>
          </Card>
        ) : (
          <SoapEditor
            key={data.status}
            assessment={data}
            pathways={pathways.data ?? []}
            onVerified={() =>
              queryClient.invalidateQueries({
                queryKey: ["assessment", params.assessmentId],
              })
            }
          />
        )}
      </div>
    </main>
  )
}

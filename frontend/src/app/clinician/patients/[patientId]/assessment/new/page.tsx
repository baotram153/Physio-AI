"use client"

import { useRouter } from "next/navigation"
import { useParams } from "next/navigation"

import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { AssessmentCapture } from "@/components/assessment-capture"
import { useQuery } from "@tanstack/react-query"
import { apiGet } from "@/lib/api-client/client"
import { copy } from "@/lib/copy"

/**
 * The assessment capture page (plan §6.2): recording, upload, or paste.
 * The patient record is fetched only to scope the page (401/403 handled by
 * the cheap middleware guard + the authoritative API checks).
 */
export default function NewAssessmentPage() {
  const params = useParams<{ patientId: string }>()
  const router = useRouter()

  const patient = useQuery({
    queryKey: ["patient", params.patientId],
    queryFn: () =>
      apiGet<"/api/v1/patients/{patient_id}">(
        `/api/v1/patients/${params.patientId}`,
      ),
  })

  return (
    <main className="mx-auto w-full max-w-3xl p-6">
      <Button
        variant="ghost"
        className="mb-4"
        onClick={() => router.push(`/clinician/patients/${params.patientId}`)}
      >
        {copy.assessments.backToAssessments}
      </Button>

      {patient.isLoading ? (
        <Skeleton className="h-8 w-1/3" />
      ) : (
        <h1 className="text-display-2 text-foreground">
          {patient.data?.name ?? copy.assessments.capture.title}
        </h1>
      )}
      <p className="mt-1 text-text-secondary">
        {copy.assessments.capture.subtitle}
      </p>

      <div className="mt-8">
        <AssessmentCapture
          patientId={params.patientId}
          onCreated={(assessmentId) =>
            router.replace(
              `/clinician/patients/${params.patientId}/assessment/${assessmentId}`,
            )
          }
        />
      </div>
    </main>
  )
}

"use client"

import { useEffect, useState } from "react"
import { useRouter } from "next/navigation"

import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import { apiGet, ApiError } from "@/lib/api-client/client"
import type { components } from "@/lib/api-client/schema"
import { copy } from "@/lib/copy"

type PatientSummary = components["schemas"]["PatientSummary"]

/**
 * Clinician dashboard — patient list with status chips (plan §6.2).
 * Task-5 scope: onboarding status + missing-field count per patient;
 * the full dashboard (needs-review surfacing, search) arrives with task 8.
 */
export default function ClinicianDashboardPage() {
  const router = useRouter()
  const [patients, setPatients] = useState<PatientSummary[] | null>(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    let cancelled = false
    apiGet<"/api/v1/patients">("/api/v1/patients")
      .then((body) => {
        if (!cancelled) setPatients(body)
      })
      .catch((error) => {
        if (!cancelled && !(error instanceof ApiError && error.status === 401)) {
          setFailed(true)
        }
      })
    return () => {
      cancelled = true
    }
  }, [])

  return (
    <main className="mx-auto w-full max-w-3xl p-6">
      <h1 className="text-display-2 text-foreground">{copy.patients.title}</h1>
      <p className="mt-1 text-text-secondary">{copy.patients.subtitle}</p>

      <div className="mt-8 grid gap-3">
        {failed ? (
          <p className="text-destructive">{copy.common.errors.generic}</p>
        ) : patients === null ? (
          <>
            <Skeleton className="h-20 w-full" />
            <Skeleton className="h-20 w-full" />
          </>
        ) : patients.length === 0 ? (
          <p className="text-text-secondary">{copy.patients.empty}</p>
        ) : (
          patients.map((patient) => (
            <Card key={patient.id}>
              <CardContent className="flex flex-wrap items-center justify-between gap-3 pt-6">
                <div className="grid gap-1">
                  <p className="font-medium">
                    {patient.name ?? patient.email ?? "Invited patient"}
                  </p>
                  <p className="text-sm text-muted-foreground">{patient.email}</p>
                  <div className="flex flex-wrap items-center gap-1.5">
                    {patient.onboarding_status === "COMPLETED" ? (
                      <Badge variant="outline" className="text-success">
                        {copy.patients.record.onboarding.completed}
                      </Badge>
                    ) : (
                      <Badge variant="destructive">
                        {copy.patients.record.onboarding.inProgress}
                      </Badge>
                    )}
                    {patient.missing_fields.length > 0 && (
                      <Badge variant="outline" className="text-warning">
                        {patient.missing_fields.length} missing
                      </Badge>
                    )}
                  </div>
                </div>
                <Button
                  variant="outline"
                  onClick={() =>
                    router.push(`/clinician/patients/${patient.id}`)
                  }
                >
                  {copy.patients.viewRecord}
                </Button>
              </CardContent>
            </Card>
          ))
        )}
      </div>
    </main>
  )
}

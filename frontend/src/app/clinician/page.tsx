"use client"

import Link from "next/link"
import { useRouter } from "next/navigation"
import { useMemo, useState } from "react"

import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Skeleton } from "@/components/ui/skeleton"
import { useQuery } from "@tanstack/react-query"
import { apiGet, ApiError } from "@/lib/api-client/client"
import { copy } from "@/lib/copy"


/**
 * The clinician dashboard (plan §6.2): patient list with status chips —
 * onboarding incomplete / awaiting assessment / plan under review /
 * approved / needs review by date — and a global search.
 */
export default function ClinicianDashboardPage() {
  const router = useRouter()
  const [search, setSearch] = useState("")

  const dashboard = useQuery({
    queryKey: ["patients-dashboard"],
    queryFn: () => apiGet<"/api/v1/patients/dashboard">("/api/v1/patients/dashboard"),
  })

  const entries = useMemo(() => {
    const all = dashboard.data ?? []
    const needle = search.trim().toLowerCase()
    if (needle === "") return all
    return all.filter(
      (entry) =>
        (entry.name ?? "").toLowerCase().includes(needle) ||
        (entry.email ?? "").toLowerCase().includes(needle),
    )
  }, [dashboard.data, search])

  return (
    <main className="mx-auto w-full max-w-3xl p-6">
      <h1 className="text-display-2 text-foreground">
        {copy.dashboard.title}
      </h1>
      <p className="mt-1 text-text-secondary">{copy.dashboard.subtitle}</p>

      <div className="mt-6">
        <Input
          type="search"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
          placeholder={copy.dashboard.search}
          aria-label={copy.dashboard.search}
        />
      </div>

      <div className="mt-6 grid gap-3">
        {dashboard.isLoading ? (
          <>
            <Skeleton className="h-20 w-full" />
            <Skeleton className="h-20 w-full" />
          </>
        ) : dashboard.isError ? (
          dashboard.error instanceof ApiError && dashboard.error.status === 401 ? (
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
          ) : (
            <p className="text-destructive">{copy.common.errors.generic}</p>
          )
        ) : entries.length === 0 ? (
          <p className="text-text-secondary">
            {search.trim() === "" ? copy.dashboard.empty : copy.dashboard.searchHint}
          </p>
        ) : (
          entries.map((entry) => (
            <Card key={entry.id}>
              <CardContent className="flex flex-wrap items-center justify-between gap-3 pt-6">
                <div className="grid gap-1">
                  <p className="font-medium">
                    {entry.name ?? entry.email ?? "Invited patient"}
                  </p>
                  <p className="text-sm text-muted-foreground">{entry.email}</p>
                  <div className="flex flex-wrap items-center gap-1.5">
                    {entry.onboarding_status !== "COMPLETED" ? (
                      <Badge variant="destructive">
                        {copy.dashboard.chips.onboardingIncomplete}
                      </Badge>
                    ) : null}
                    {entry.latest_assessment_status === null ||
                    entry.latest_assessment_status === "IN_PROGRESS" ? (
                      <Badge variant="outline" className="text-warning">
                        {copy.dashboard.chips.awaitingAssessment}
                      </Badge>
                    ) : null}
                    {entry.plan_status != null &&
                      ["DRAFT", "PENDING_REVIEW", "CHANGES_REQUESTED"].includes(
                        entry.plan_status,
                      ) && (
                        <Badge variant="outline" className="text-primary">
                          {copy.dashboard.chips.draftPending}
                        </Badge>
                      )}
                    {entry.plan_status === "APPROVED" && !entry.needs_review && (
                      <Badge variant="outline" className="text-success">
                        {copy.dashboard.chips.approved}
                      </Badge>
                    )}
                    {entry.plan_status === "PAUSED" && (
                      <Badge variant="outline">{copy.dashboard.chips.paused}</Badge>
                    )}
                    {entry.needs_review && (
                      <Badge variant="destructive">
                        {copy.dashboard.chips.needsReview}
                      </Badge>
                    )}
                    {entry.missing_fields.length > 0 && (
                      <Badge variant="outline" className="text-warning">
                        {entry.missing_fields.length}{" "}
                        {copy.dashboard.chips.missing.label}
                      </Badge>
                    )}
                  </div>
                  {entry.needs_review && entry.review_date !== null && (
                    <p className="text-xs text-muted-foreground">
                      {copy.dashboard.reviewOverdue}: {entry.review_date}
                    </p>
                  )}
                </div>
                <div className="flex gap-2">
                  {(() => {
                    const planId = entry.plan_id
                    return planId !== null ? (
                      <Button
                        variant="outline"
                        onClick={() =>
                          router.push(
                            `/clinician/patients/${entry.id}/plan/${planId}`,
                          )
                        }
                      >
                        {copy.plans.review.title}
                      </Button>
                    ) : null
                  })()}
                  <Button
                    variant="outline"
                    onClick={() => router.push(`/clinician/patients/${entry.id}`)}
                  >
                    {copy.dashboard.openRecord}
                  </Button>
                </div>
              </CardContent>
            </Card>
          ))
        )}
      </div>
    </main>
  )
}

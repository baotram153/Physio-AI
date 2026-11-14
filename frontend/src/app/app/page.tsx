"use client"

import { useRouter } from "next/navigation"
import { useEffect, useState } from "react"

import { PortalShell } from "@/components/portal-shell"
import { apiGet, ApiError } from "@/lib/api-client/client"
import { copy } from "@/lib/copy"

/**
 * Patient app entry (plan §6.2, §5 "mid-onboarding patient"): a patient whose
 * onboarding is not COMPLETED is routed into the resumable wizard. The status
 * comes from the API — the frontend never makes an authorization decision.
 */
export default function PatientAppPage() {
  const router = useRouter()
  const [ready, setReady] = useState(false)

  useEffect(() => {
    let cancelled = false
    apiGet<"/api/v1/patients/me/onboarding">("/api/v1/patients/me/onboarding")
      .then((state) => {
        if (!cancelled && state.onboarding_status !== "COMPLETED") {
          router.replace("/app/onboarding")
        } else if (!cancelled) {
          setReady(true)
        }
      })
      .catch((error) => {
        // 404 = signed in as a role without a patient record; anything else
        // falls through to the shell's session-expired handling.
        if (!cancelled && error instanceof ApiError && error.status === 404) {
          setReady(true)
        }
      })
    return () => {
      cancelled = true
    }
  }, [router])

  if (!ready) {
    return (
      <main className="flex min-h-screen items-center justify-center p-6">
        <p className="text-muted-foreground">{copy.portals.patient.onboardingRedirect}</p>
      </main>
    )
  }

  return (
    <PortalShell
      title={copy.portals.patient.title}
      subtitle={copy.portals.patient.subtitle}
    />
  )
}

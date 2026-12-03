"use client"

import { useRouter } from "next/navigation"
import { useEffect, useState } from "react"

import { PortalShell } from "@/components/portal-shell"
import { apiGet, ApiError } from "@/lib/api-client/client"
import { copy } from "@/lib/copy"

/**
 * Patient app entry (plan §6.2, §5 "mid-onboarding patient"): a patient who
 * has not been through every wizard step is routed into the resumable wizard.
 * The flag (`wizard_completed`) comes from the API — the frontend never makes
 * an authorization decision.
 */
export default function PatientAppPage() {
  const router = useRouter()
  const [ready, setReady] = useState(false)

  useEffect(() => {
    let cancelled = false
    apiGet<"/api/v1/patients/me/onboarding">("/api/v1/patients/me/onboarding")
      .then((state) => {
        if (!cancelled && !state.wizard_completed) {
          router.replace("/app/onboarding")
        } else if (!cancelled) {
          setReady(true)
        }
      })
      .catch((error) => {
        if (cancelled) return
        if (error instanceof ApiError && error.status === 401) {
          // No live session behind the cookie — back to the login screen.
          router.replace("/login")
          return
        }
        // 404 = signed in as a role without a patient record; any other
        // error falls through to the shell's session-expired handling.
        setReady(true)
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

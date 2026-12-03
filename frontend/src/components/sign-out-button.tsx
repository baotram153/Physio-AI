"use client"

import { useRouter } from "next/navigation"
import { useState } from "react"
import { toast } from "sonner"

import { Button } from "@/components/ui/button"
import { apiPost, ApiError } from "@/lib/api-client/client"
import { copy } from "@/lib/copy"

/**
 * The portal sign-out action (plan §7): revokes the session server-side
 * (the Session row is deleted) and returns to the login screen. Shared by
 * the clinician layout, the patient app, and the onboarding wizard — every
 * signed-in surface must offer a way out, including mid-onboarding.
 */
export function SignOutButton({ className }: { className?: string }) {
  const router = useRouter()
  const [pending, setPending] = useState(false)

  async function handleLogout() {
    setPending(true)
    try {
      await apiPost<"/api/v1/auth/logout">("/api/v1/auth/logout", undefined)
      router.replace("/login")
    } catch (error) {
      // 401 = the session was already gone; go to login either way.
      if (error instanceof ApiError && error.status === 401) {
        router.replace("/login")
        return
      }
      toast.error(copy.common.errors.generic)
    } finally {
      setPending(false)
    }
  }

  return (
    <Button
      variant="ghost"
      size="sm"
      onClick={handleLogout}
      disabled={pending}
      className={className}
    >
      {copy.auth.logout}
    </Button>
  )
}

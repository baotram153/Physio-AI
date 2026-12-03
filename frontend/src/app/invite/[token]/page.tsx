"use client"

import { useQueryClient } from "@tanstack/react-query"
import { useParams, useRouter } from "next/navigation"
import { useEffect, useState } from "react"
import { toast } from "sonner"

import { Button } from "@/components/ui/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import { Label } from "@/components/ui/label"
import { PasswordInput } from "@/components/ui/password-input"
import { apiGet, apiPost, ApiError } from "@/lib/api-client/client"
import type { components } from "@/lib/api-client/schema"
import { copy } from "@/lib/copy"
import { browserStorage, claimDrafts } from "@/lib/feedback-drafts"

type InvitationStatus = components["schemas"]["InvitationTokenStatus"]

const VALID = "valid"

const ERROR_COPY: Record<string, string> = {
  expired: copy.invite.errors.expired,
  already_used: copy.invite.errors.alreadyUsed,
  not_found: copy.invite.errors.notFound,
}

export default function InvitePage() {
  const params = useParams<{ token: string }>()
  const router = useRouter()
  const queryClient = useQueryClient()
  const [status, setStatus] = useState<InvitationStatus | null>(null)
  const [loadError, setLoadError] = useState(false)
  const [password, setPassword] = useState("")
  const [confirmPassword, setConfirmPassword] = useState("")
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    let cancelled = false
    apiGet<"/api/v1/invitations/by-token/{token}">(
      `/api/v1/invitations/by-token/${params.token}`,
    )
      .then((body) => {
        if (!cancelled) setStatus(body)
      })
      .catch(() => {
        if (!cancelled) setLoadError(true)
      })
    return () => {
      cancelled = true
    }
  }, [params.token])

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (password !== confirmPassword) {
      toast.error(copy.invite.mismatch)
      return
    }
    setSubmitting(true)
    try {
      const { user } = await apiPost<"/api/v1/invitations/consume">(
        "/api/v1/invitations/consume",
        { token: params.token, password },
      )
      // Accepting the invitation signs the patient in: like the login page,
      // drop any cached responses and other users' feedback drafts first.
      queryClient.clear()
      const storage = browserStorage()
      if (storage) claimDrafts(storage, user.id)
      router.replace("/app")
    } catch (error) {
      if (error instanceof ApiError && error.detail && error.detail in ERROR_COPY) {
        // The token state changed (expired/used) — surface the terminal state.
        toast.error(ERROR_COPY[error.detail])
        setStatus({ status: error.detail, patient_name: status?.patient_name ?? null })
      } else {
        toast.error(copy.common.errors.generic)
      }
      setSubmitting(false)
    }
  }

  if (loadError) {
    return <InviteShell>{copy.common.errors.generic}</InviteShell>
  }

  if (status === null) {
    return <InviteShell>{copy.common.status.loading}</InviteShell>
  }

  if (status.status !== VALID) {
    return (
      <InviteShell>
        <p>{ERROR_COPY[status.status]}</p>
        <p className="text-text-secondary">{copy.invite.errors.contactClinic}</p>
      </InviteShell>
    )
  }

  return (
    <main className="flex min-h-screen items-center justify-center p-6">
      <Card className="w-full max-w-sm">
        <CardHeader>
          <CardTitle className="text-display-2">{copy.invite.title}</CardTitle>
          <CardDescription>
            {status.patient_name
              ? `${copy.invite.welcome} ${status.patient_name}. ${copy.invite.subtitle}`
              : copy.invite.subtitle}
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form className="grid gap-5" onSubmit={handleSubmit}>
            <div className="grid gap-2">
              <Label htmlFor="password">{copy.invite.password}</Label>
              <PasswordInput
                id="password"
                autoComplete="new-password"
                minLength={8}
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
              <p className="text-sm text-muted-foreground">{copy.invite.passwordHint}</p>
            </div>
            <div className="grid gap-2">
              <Label htmlFor="confirmPassword">{copy.invite.confirmPassword}</Label>
              <PasswordInput
                id="confirmPassword"
                autoComplete="new-password"
                minLength={8}
                required
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
              />
            </div>
            <Button type="submit" disabled={submitting}>
              {submitting ? copy.invite.submitting : copy.invite.submit}
            </Button>
          </form>
        </CardContent>
      </Card>
    </main>
  )
}

function InviteShell({ children }: { children: React.ReactNode }) {
  return (
    <main className="flex min-h-screen items-center justify-center p-6">
      <Card className="w-full max-w-sm">
        <CardHeader>
          <CardTitle className="text-display-2">{copy.invite.title}</CardTitle>
        </CardHeader>
        <CardContent className="grid gap-2 text-center">{children}</CardContent>
      </Card>
    </main>
  )
}

"use client"

import { useRouter } from "next/navigation"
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
import { Skeleton } from "@/components/ui/skeleton"
import { apiGet, apiPost, ApiError } from "@/lib/api-client/client"
import type { Role } from "@/lib/auth"
import { copy } from "@/lib/copy"

type Me = { id: string; email: string; role: Role; name: string | null }

/**
 * Minimal signed-in shell for the portal route groups (plan §9 task 4).
 * Confirms the middleware guard + session cookie end to end; the real portal
 * content arrives with tasks 8–10.
 */
export function PortalShell({
  title,
  subtitle,
}: {
  title: string
  subtitle: string
}) {
  const router = useRouter()
  const [me, setMe] = useState<Me | null>(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    let cancelled = false
    apiGet<"/api/v1/auth/me">("/api/v1/auth/me")
      .then((body) => {
        if (!cancelled) setMe(body)
      })
      .catch(() => {
        if (!cancelled) setFailed(true)
      })
    return () => {
      cancelled = true
    }
  }, [])

  async function handleLogout() {
    try {
      await apiPost<"/api/v1/auth/logout">("/api/v1/auth/logout", undefined)
    } catch (error) {
      if (!(error instanceof ApiError && error.status === 401)) {
        toast.error(copy.common.errors.generic)
        return
      }
    }
    router.replace("/login")
  }

  return (
    <main className="flex min-h-screen items-center justify-center p-6">
      <Card className="w-full max-w-md">
        <CardHeader>
          <CardTitle className="text-display-2">{title}</CardTitle>
          <CardDescription>{subtitle}</CardDescription>
        </CardHeader>
        <CardContent className="grid gap-4">
          {failed ? (
            <p className="text-destructive">{copy.auth.errors.sessionExpired}</p>
          ) : me === null ? (
            <Skeleton className="h-5 w-3/4" />
          ) : (
            <div className="grid gap-1">
              <p className="font-medium">{me.name ?? me.email}</p>
              <p className="text-sm text-muted-foreground">
                {me.email} · {me.role}
              </p>
            </div>
          )}
          <div className="flex justify-end">
            <Button
              variant="outline"
              onClick={handleLogout}
              disabled={me === null && !failed}
            >
              {copy.auth.logout}
            </Button>
          </div>
        </CardContent>
      </Card>
    </main>
  )
}

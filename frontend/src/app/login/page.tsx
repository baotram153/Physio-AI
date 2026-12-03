"use client"

import { useQueryClient } from "@tanstack/react-query"
import { useRouter, useSearchParams } from "next/navigation"
import { Suspense, useState } from "react"
import { toast } from "sonner"

import { Button } from "@/components/ui/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { PasswordInput } from "@/components/ui/password-input"
import { apiPost, ApiError } from "@/lib/api-client/client"
import { homeRouteForRole, safeReturnPath, type Role } from "@/lib/auth"
import { copy } from "@/lib/copy"
import { browserStorage, claimDrafts } from "@/lib/feedback-drafts"

function LoginForm() {
  const router = useRouter()
  const queryClient = useQueryClient()
  const searchParams = useSearchParams()
  const [email, setEmail] = useState("")
  const [password, setPassword] = useState("")
  const [submitting, setSubmitting] = useState(false)

  const next = safeReturnPath(searchParams.get("next"))
  const redirectTo = (role: Role) => {
    router.replace(next ?? homeRouteForRole(role))
  }

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSubmitting(true)
    try {
      const user = await apiPost<"/api/v1/auth/login">("/api/v1/auth/login", {
        email,
        password,
      })
      // Nothing cached for a previous session may leak into this one, and
      // feedback drafts left behind by a different user are discarded.
      queryClient.clear()
      const storage = browserStorage()
      if (storage) claimDrafts(storage, user.id)
      redirectTo(user.role)
    } catch (error) {
      if (error instanceof ApiError && error.status === 429) {
        toast.error(copy.auth.login.rateLimited)
      } else {
        toast.error(copy.auth.login.invalidCredentials)
      }
      setSubmitting(false)
    }
  }

  return (
    <main className="flex min-h-screen items-center justify-center p-6">
      <Card className="w-full max-w-sm">
        <CardHeader>
          <CardTitle className="text-display-2">{copy.auth.login.title}</CardTitle>
          <CardDescription>{copy.auth.login.subtitle}</CardDescription>
        </CardHeader>
        <CardContent>
          <form className="grid gap-5" onSubmit={handleSubmit}>
            <div className="grid gap-2">
              <Label htmlFor="email">{copy.auth.login.email}</Label>
              <Input
                id="email"
                type="email"
                autoComplete="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
              />
            </div>
            <div className="grid gap-2">
              <Label htmlFor="password">{copy.auth.login.password}</Label>
              <PasswordInput
                id="password"
                autoComplete="current-password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
            </div>
            <Button type="submit" disabled={submitting}>
              {submitting ? copy.auth.login.submitting : copy.auth.login.submit}
            </Button>
          </form>
        </CardContent>
      </Card>
    </main>
  )
}

export default function LoginPage() {
  return (
    <Suspense>
      <LoginForm />
    </Suspense>
  )
}

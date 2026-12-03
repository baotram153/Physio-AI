"use client"

import { useQuery } from "@tanstack/react-query"
import {
  CalendarCheckIcon,
  ClipboardListIcon,
  HistoryIcon,
  UserRoundIcon,
} from "lucide-react"
import Link from "next/link"
import { usePathname, useRouter } from "next/navigation"
import { useEffect } from "react"

import { FeedbackOutbox } from "@/components/patient/feedback-outbox"
import { SignOutButton } from "@/components/sign-out-button"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import { ApiError } from "@/lib/api-client/client"
import { copy } from "@/lib/copy"
import { fetchOnboarding, patientKeys } from "@/lib/patient-queries"
import { cn } from "@/lib/utils"

const NAV = [
  { href: "/app", label: copy.patientApp.nav.today, icon: CalendarCheckIcon },
  { href: "/app/plan", label: copy.patientApp.nav.plan, icon: ClipboardListIcon },
  { href: "/app/history", label: copy.patientApp.nav.history, icon: HistoryIcon },
  { href: "/app/profile", label: copy.patientApp.nav.profile, icon: UserRoundIcon },
] as const

function isActive(pathname: string, href: string): boolean {
  if (href === "/app") return pathname === "/app" || pathname.startsWith("/app/exercises")
  return pathname === href || pathname.startsWith(`${href}/`)
}

/**
 * Patient app shell (plan §6.2, §6.1 "Mobile"): a top bar on desktop and a
 * glass bottom tab bar (Today / Plan / History / Profile) on mobile.
 *
 * Onboarding gate (plan §5 "mid-onboarding patient"): a patient who has not
 * been through the wizard is routed into it. The flag is computed by the
 * API (`wizard_completed`) — the frontend never makes the decision itself.
 * The wizard renders without this chrome.
 */
export default function PatientAppLayout({ children }: { children: React.ReactNode }) {
  const pathname = usePathname()
  const router = useRouter()
  const inWizard = pathname.startsWith("/app/onboarding")

  const onboarding = useQuery({
    queryKey: patientKeys.onboarding,
    queryFn: fetchOnboarding,
    enabled: !inWizard,
  })
  const wizardDone = onboarding.data?.wizard_completed === true
  // A 401 is redirected to /login by the global query-cache handler.
  const unauthorized =
    onboarding.error instanceof ApiError && onboarding.error.status === 401

  useEffect(() => {
    if (!inWizard && onboarding.data && !onboarding.data.wizard_completed) {
      router.replace("/app/onboarding")
    }
  }, [inWizard, onboarding.data, router])

  if (inWizard) return <>{children}</>

  // A failed *background* refetch keeps the cached data: only a first load
  // that failed replaces the app with the error card.
  if (onboarding.isError && !onboarding.data && !unauthorized) {
    return (
      <main className="flex min-h-screen items-center justify-center p-6">
        <Card className="w-full max-w-md">
          <CardContent className="grid gap-4 pt-6">
            <p>{copy.patientApp.loadFailed}</p>
            <div className="flex justify-between">
              <SignOutButton />
              <Button onClick={() => void onboarding.refetch()}>
                {copy.common.actions.retry}
              </Button>
            </div>
          </CardContent>
        </Card>
      </main>
    )
  }

  if (!wizardDone) {
    return (
      <main className="flex min-h-screen items-center justify-center p-6">
        <p className="text-muted-foreground" aria-live="polite">
          {onboarding.data
            ? copy.portals.patient.onboardingRedirect
            : copy.patientApp.loading}
        </p>
      </main>
    )
  }

  return (
    <div className="min-h-screen">
      <FeedbackOutbox />
      <header className="glass-bar sticky top-0 z-40">
        <div className="mx-auto flex w-full max-w-3xl items-center justify-between gap-4 px-4 py-3">
          <Link
            href="/app"
            className="text-display-3 text-foreground transition-opacity hover:opacity-80"
          >
            {copy.appName}
          </Link>
          <nav aria-label={copy.patientApp.nav.label} className="hidden sm:block">
            <ul className="flex items-center gap-1">
              {NAV.map(({ href, label }) => (
                <li key={href}>
                  <Link
                    href={href}
                    aria-current={isActive(pathname, href) ? "page" : undefined}
                    className={cn(
                      "inline-flex h-11 items-center rounded-lg px-3 text-sm font-medium text-text-secondary transition-colors hover:text-foreground",
                      isActive(pathname, href) && "bg-accent text-foreground",
                    )}
                  >
                    {label}
                  </Link>
                </li>
              ))}
            </ul>
          </nav>
          <SignOutButton className="h-11 px-4" />
        </div>
      </header>

      <div className="mx-auto w-full max-w-3xl px-4 pt-6 pb-32 sm:pb-12">{children}</div>

      <nav
        aria-label={copy.patientApp.nav.label}
        className="glass-bar fixed inset-x-0 bottom-0 z-40 pb-[env(safe-area-inset-bottom)] sm:hidden"
      >
        <ul className="mx-auto grid max-w-md grid-cols-4">
          {NAV.map(({ href, label, icon: Icon }) => {
            const active = isActive(pathname, href)
            return (
              <li key={href}>
                <Link
                  href={href}
                  aria-current={active ? "page" : undefined}
                  className={cn(
                    "flex min-h-14 flex-col items-center justify-center gap-0.5 text-xs font-medium text-text-secondary transition-colors",
                    active && "text-primary",
                  )}
                >
                  <Icon className="size-5" aria-hidden="true" />
                  {label}
                </Link>
              </li>
            )
          })}
        </ul>
      </nav>
    </div>
  )
}

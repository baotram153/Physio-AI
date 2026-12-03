"use client"

import Link from "next/link"

import { SignOutButton } from "@/components/sign-out-button"
import { copy } from "@/lib/copy"

/**
 * Minimal clinician shell (plan §9 task 8): a top bar with a way back to the
 * dashboard and a sign-out control, framing every clinician page. The full
 * app navigation arrives with the later portal polish.
 */
export default function ClinicianLayout({
  children,
}: {
  children: React.ReactNode
}) {
  return (
    <div className="min-h-screen">
      <header className="glass-bar sticky top-0 z-40 flex items-center justify-between px-6 py-3">
        <Link
          href="/clinician"
          className="text-display-3 text-foreground transition-opacity hover:opacity-80"
        >
          {copy.appName}
        </Link>
        <SignOutButton />
      </header>
      {children}
    </div>
  )
}

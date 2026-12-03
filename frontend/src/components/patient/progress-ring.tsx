"use client"

import { motion, useReducedMotion } from "motion/react"

import { copy } from "@/lib/copy"
import { fill } from "@/lib/template"

const RADIUS = 34
const CIRCUMFERENCE = 2 * Math.PI * RADIUS

/** Today's completion ring (plan §6.2): completed / scheduled sessions. */
export function ProgressRing({ done, total }: { done: number; total: number }) {
  const reducedMotion = useReducedMotion()
  const ratio = total > 0 ? Math.min(1, done / total) : 0
  const label = fill(copy.patientApp.today.progress, { done, total })
  return (
    <div
      className="relative size-24 shrink-0"
      role="img"
      aria-label={`${copy.patientApp.today.progressLabel}: ${label}`}
    >
      <svg viewBox="0 0 80 80" className="size-full -rotate-90" aria-hidden="true">
        <circle
          cx={40}
          cy={40}
          r={RADIUS}
          fill="none"
          strokeWidth={7}
          className="stroke-foreground/10"
        />
        <motion.circle
          cx={40}
          cy={40}
          r={RADIUS}
          fill="none"
          strokeWidth={7}
          strokeLinecap="round"
          className={ratio >= 1 ? "stroke-success" : "stroke-primary"}
          strokeDasharray={CIRCUMFERENCE}
          initial={false}
          animate={{ strokeDashoffset: CIRCUMFERENCE * (1 - ratio) }}
          transition={
            reducedMotion ? { duration: 0 } : { type: "spring", stiffness: 120, damping: 20 }
          }
        />
      </svg>
      <span className="absolute inset-0 flex items-center justify-center text-numeral text-xl">
        {done}/{total}
      </span>
    </div>
  )
}

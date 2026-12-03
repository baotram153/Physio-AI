"use client"

import { motion, useReducedMotion } from "motion/react"
import { useEffect, useState } from "react"

import { Button } from "@/components/ui/button"
import { copy } from "@/lib/copy"
import { fill } from "@/lib/template"

function buzz(pattern: number | number[]) {
  // Haptic pulse where the device supports it (most Android browsers).
  if (typeof navigator !== "undefined" && "vibrate" in navigator) {
    navigator.vibrate(pattern)
  }
}

/**
 * Hold timer for isometric dosages (plan §6.2 exercise player): a countdown
 * with a soft pulse each second (a short vibration where supported, a visual
 * pulse that is skipped under prefers-reduced-motion) and a distinct
 * pattern when the hold is complete.
 */
export function HoldTimer({ seconds }: { seconds: number }) {
  const reducedMotion = useReducedMotion()
  const [remaining, setRemaining] = useState<number | null>(null)
  const [finished, setFinished] = useState(false)
  const t = copy.patientApp.player.hold

  useEffect(() => {
    if (remaining === null) return
    const timer = window.setTimeout(() => {
      if (remaining <= 1) {
        buzz([80, 60, 80])
        setFinished(true)
        setRemaining(null)
      } else {
        buzz(15)
        setRemaining(remaining - 1)
      }
    }, 1000)
    return () => window.clearTimeout(timer)
  }, [remaining])

  const running = remaining !== null
  return (
    <div className="grid gap-3">
      <p className="text-sm font-medium">{t.label}</p>
      <div className="flex items-center gap-4">
        <motion.div
          key={remaining ?? "idle"}
          initial={reducedMotion || !running ? false : { scale: 1.06 }}
          animate={{ scale: 1 }}
          transition={{ duration: 0.4, ease: "easeOut" }}
          className="flex size-20 shrink-0 items-center justify-center rounded-full border-4 border-primary/25 bg-primary/8"
        >
          <span className="text-numeral text-2xl">{remaining ?? seconds}</span>
        </motion.div>
        {running ? (
          <Button variant="outline" size="lg" onClick={() => setRemaining(null)}>
            {t.stop}
          </Button>
        ) : (
          <Button
            size="lg"
            onClick={() => {
              setFinished(false)
              buzz(15)
              setRemaining(seconds)
            }}
          >
            {fill(t.start, { seconds })}
          </Button>
        )}
      </div>
      <p className="sr-only" aria-live="polite">
        {finished
          ? t.done
          : running
            ? // The real time at the start, then every 5 seconds — not every tick.
              fill(t.remaining, {
                seconds: Math.min(seconds, Math.ceil(remaining / 5) * 5),
              })
            : ""}
      </p>
      {finished && <p className="text-sm font-medium text-success">{t.done}</p>}
    </div>
  )
}

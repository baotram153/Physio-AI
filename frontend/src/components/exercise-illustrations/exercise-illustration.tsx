"use client"

import { useReducedMotion } from "motion/react"
import { useEffect, useMemo, useState } from "react"

import { cn } from "@/lib/utils"

import {
  GROUND_Y,
  HEAD_RADIUS,
  VIEWBOX,
  lerpPose,
  loopProgress,
  patternFor,
  solveFigure,
} from "./rig"

/**
 * Looping SVG demonstration of an exercise's movement pattern (plan §3, §6.2):
 * the shared stick-figure rig driven by the pattern's joint-angle keyframes.
 *
 * `animate={false}` (list thumbnails) and `prefers-reduced-motion` both render
 * the static end position — the pose that shows what the exercise is.
 */
export function ExerciseIllustration({
  illustrationKey,
  animate = true,
  className,
  title,
}: {
  illustrationKey: string | null | undefined
  animate?: boolean
  className?: string
  /** Accessible name; omit for a decorative thumbnail next to the exercise name. */
  title?: string
}) {
  const reducedMotion = useReducedMotion()
  const pattern = patternFor(illustrationKey)
  const moving = animate && !reducedMotion
  const [progress, setProgress] = useState(1)

  useEffect(() => {
    if (!moving) {
      setProgress(1)
      return
    }
    let frame = 0
    let last = 0
    const start = performance.now()
    const tick = (now: number) => {
      // ~30fps is plenty for a slow demonstration and halves the renders.
      if (now - last >= 33) {
        last = now
        setProgress(loopProgress(now - start, pattern.durationMs))
      }
      frame = requestAnimationFrame(tick)
    }
    frame = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(frame)
  }, [moving, pattern])

  const figure = useMemo(
    () => solveFigure(lerpPose(pattern.from, pattern.to, progress)),
    [pattern, progress],
  )

  return (
    <svg
      viewBox={`0 0 ${VIEWBOX.width} ${VIEWBOX.height}`}
      className={cn("text-foreground", className)}
      role={title ? "img" : undefined}
      aria-hidden={title ? undefined : true}
      aria-label={title}
    >
      <circle cx={60} cy={52} r={44} className="fill-primary/[0.06]" />
      {pattern.wallX !== undefined && (
        <line
          x1={pattern.wallX}
          y1={14}
          x2={pattern.wallX}
          y2={GROUND_Y}
          className="stroke-foreground/25"
          strokeWidth={2}
          strokeLinecap="round"
        />
      )}
      <line
        x1={8}
        y1={GROUND_Y + 2}
        x2={112}
        y2={GROUND_Y + 2}
        className="stroke-foreground/20"
        strokeWidth={1.5}
        strokeLinecap="round"
      />
      <g strokeLinecap="round" strokeLinejoin="round" fill="none">
        {figure.segments.map((segment) => (
          <line
            key={segment.id}
            x1={segment.from.x}
            y1={segment.from.y}
            x2={segment.to.x}
            y2={segment.to.y}
            stroke="currentColor"
            strokeOpacity={segment.far ? 0.3 : 0.9}
            strokeWidth={segment.id === "trunk" ? 4.5 : 3.5}
          />
        ))}
      </g>
      <circle
        cx={figure.head.x}
        cy={figure.head.y}
        r={HEAD_RADIUS}
        className="fill-background"
        stroke="currentColor"
        strokeOpacity={0.9}
        strokeWidth={3}
      />
    </svg>
  )
}

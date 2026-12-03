import { describe, expect, it } from "vitest"

import {
  GROUND_Y,
  ILLUSTRATION_KEYS,
  PATTERNS,
  VIEWBOX,
  figurePoints,
  lerpPose,
  loopProgress,
  patternFor,
  solveFigure,
} from "./rig"

const STEPS = [0, 0.25, 0.5, 0.75, 1]

describe("exercise illustration rig", () => {
  it("has a pattern for every catalogue illustration key", () => {
    for (const key of ILLUSTRATION_KEYS) {
      expect(PATTERNS[key]).toBeDefined()
    }
  })

  it.each(ILLUSTRATION_KEYS)("keeps the %s figure inside the frame", (key) => {
    const pattern = PATTERNS[key]
    for (const t of STEPS) {
      const figure = solveFigure(lerpPose(pattern.from, pattern.to, t))
      for (const point of figurePoints(figure)) {
        expect(point.x).toBeGreaterThanOrEqual(0)
        expect(point.x).toBeLessThanOrEqual(VIEWBOX.width)
        expect(point.y).toBeGreaterThanOrEqual(0)
        // Nothing drawn below the floor line (+ stroke tolerance).
        expect(point.y).toBeLessThanOrEqual(GROUND_Y + 7)
      }
    }
  })

  it("keeps planted feet still through a foot-anchored movement", () => {
    const { from, to } = PATTERNS.hinge
    const feet = STEPS.map((t) => {
      const figure = solveFigure(lerpPose(from, to, t))
      return figure.segments.find((s) => s.id === "near-leg-lower")?.to
    })
    for (const foot of feet) {
      expect(foot?.x).toBeCloseTo(from.at.x, 6)
      expect(foot?.y).toBeCloseTo(from.at.y, 6)
    }
  })

  it("actually moves between keyframes", () => {
    for (const key of ILLUSTRATION_KEYS) {
      const { from, to } = PATTERNS[key]
      const a = figurePoints(solveFigure(from))
      const b = figurePoints(solveFigure(to))
      const moved = a.some(
        (point, i) => Math.hypot(point.x - b[i].x, point.y - b[i].y) > 3,
      )
      expect(moved, key).toBe(true)
    }
  })

  it("clamps interpolation to the keyframes", () => {
    const { from, to } = PATTERNS.pull
    expect(lerpPose(from, to, -1)).toEqual(lerpPose(from, to, 0))
    expect(lerpPose(from, to, 2)).toEqual(lerpPose(from, to, 1))
  })

  it("falls back to the isometric hold for unknown keys", () => {
    expect(patternFor("cartwheel")).toBe(PATTERNS.hold_isometric)
    expect(patternFor(null)).toBe(PATTERNS.hold_isometric)
    expect(patternFor("brace")).toBe(PATTERNS.brace)
  })

  it("loops 0 → 1 → 0 once per cycle", () => {
    expect(loopProgress(0, 1000)).toBeCloseTo(0)
    expect(loopProgress(500, 1000)).toBeCloseTo(1)
    expect(loopProgress(1000, 1000)).toBeCloseTo(0)
    expect(loopProgress(250, 1000)).toBeCloseTo(0.5)
  })
})

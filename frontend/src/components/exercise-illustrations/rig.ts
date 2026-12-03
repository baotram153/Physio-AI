import type { components } from "@/lib/api-client/schema"

/**
 * Parameterized stick-figure rig for exercise demonstrations (plan §3
 * "Illustration approach"): one shared figure + six movement-pattern configs
 * with joint-angle keyframes, instead of bespoke hand-drawn assets.
 *
 * Pure geometry only — no React — so poses and patterns are unit-testable.
 *
 * Angles are absolute, in degrees, for a side view drawn in SVG coordinates
 * (y grows downward): 0 points straight down, 90 points forward (+x),
 * 180 points straight up, -90 points backward (−x).
 */

/** The API's `IllustrationKey` enum (generated) — the backend owns the
 * list, the rig owns the drawings. `PATTERNS` is a `Record` over it, so a key
 * the API adds without a pattern fails to compile. */
export type IllustrationKey = components["schemas"]["IllustrationKey"]

export const VIEWBOX = { width: 120, height: 100 } as const
export const GROUND_Y = 90

const LENGTH = {
  trunk: 26,
  neck: 9,
  upperArm: 13,
  forearm: 13,
  thigh: 17,
  shin: 17,
  foot: 5,
} as const
export const HEAD_RADIUS = 5.5

export type Point = { x: number; y: number }

export type Pose = {
  /** What the pose is pinned to: the hip, or the near foot (planted feet
   * stay put while the body moves above them). */
  anchor: "hip" | "foot"
  at: Point
  trunk: number
  nearUpperArm: number
  nearForearm: number
  farUpperArm: number
  farForearm: number
  nearThigh: number
  nearShin: number
  farThigh: number
  farShin: number
  /** Foot angle relative to the shin: 90 = flat foot when standing (the
   * default); 0 = pointed, continuing the shin (kneeling, extended leg). */
  footOffset?: number
}

type Angles = Omit<Pose, "anchor" | "at" | "footOffset">

export type Pattern = {
  /** Keyframes the demonstration loops between (ping-pong). */
  from: Pose
  to: Pose
  /** One full there-and-back cycle, in milliseconds. */
  durationMs: number
  /** Optional prop drawn behind the figure. */
  wallX?: number
}

export type Segment = {
  id: string
  from: Point
  to: Point
  /** Far-side limbs are drawn lighter, for depth. */
  far: boolean
}

export type Figure = {
  head: Point
  segments: Segment[]
}

function direction(angle: number): Point {
  const radians = (angle * Math.PI) / 180
  return { x: Math.sin(radians), y: Math.cos(radians) }
}

function step(from: Point, angle: number, length: number): Point {
  const d = direction(angle)
  return { x: from.x + d.x * length, y: from.y + d.y * length }
}

function lerp(a: number, b: number, t: number): number {
  return a + (b - a) * t
}

const ANGLE_KEYS: (keyof Angles)[] = [
  "trunk",
  "nearUpperArm",
  "nearForearm",
  "farUpperArm",
  "farForearm",
  "nearThigh",
  "nearShin",
  "farThigh",
  "farShin",
]

/** Linear blend of two keyframes; `t` is clamped to [0, 1]. Keyframes of a
 * pattern share an anchor, so the anchor point blends too. */
export function lerpPose(a: Pose, b: Pose, t: number): Pose {
  const clamped = Math.min(1, Math.max(0, t))
  const pose: Pose = {
    ...a,
    at: { x: lerp(a.at.x, b.at.x, clamped), y: lerp(a.at.y, b.at.y, clamped) },
  }
  for (const key of ANGLE_KEYS) {
    pose[key] = lerp(a[key], b[key], clamped)
  }
  return pose
}

/** Where the hip sits for a pose (solving back from a planted foot). */
export function hipOf(pose: Pose): Point {
  if (pose.anchor === "hip") return pose.at
  const knee = step(pose.at, pose.nearShin + 180, LENGTH.shin)
  return step(knee, pose.nearThigh + 180, LENGTH.thigh)
}

/** Forward kinematics: the joint positions for a pose. */
export function solveFigure(pose: Pose): Figure {
  const hip = hipOf(pose)
  const shoulder = step(hip, pose.trunk, LENGTH.trunk)
  const head = step(shoulder, pose.trunk, LENGTH.neck)

  const limb = (
    id: string,
    root: Point,
    upper: number,
    upperLength: number,
    lower: number,
    lowerLength: number,
    far: boolean,
  ): Segment[] => {
    const joint = step(root, upper, upperLength)
    const end = step(joint, lower, lowerLength)
    return [
      { id: `${id}-upper`, from: root, to: joint, far },
      { id: `${id}-lower`, from: joint, to: end, far },
    ]
  }

  const legWithFoot = (
    id: string,
    thigh: number,
    shin: number,
    far: boolean,
  ): Segment[] => {
    const [upper, lower] = limb(id, hip, thigh, LENGTH.thigh, shin, LENGTH.shin, far)
    const toe = step(lower.to, shin + (pose.footOffset ?? 90), LENGTH.foot)
    return [upper, lower, { id: `${id}-foot`, from: lower.to, to: toe, far }]
  }

  return {
    head,
    segments: [
      // Far side first so the near limbs paint over them.
      ...legWithFoot("far-leg", pose.farThigh, pose.farShin, true),
      ...limb(
        "far-arm",
        shoulder,
        pose.farUpperArm,
        LENGTH.upperArm,
        pose.farForearm,
        LENGTH.forearm,
        true,
      ),
      { id: "trunk", from: hip, to: shoulder, far: false },
      ...legWithFoot("near-leg", pose.nearThigh, pose.nearShin, false),
      ...limb(
        "near-arm",
        shoulder,
        pose.nearUpperArm,
        LENGTH.upperArm,
        pose.nearForearm,
        LENGTH.forearm,
        false,
      ),
    ],
  }
}

/** Every point a figure draws (for bounds checks). */
export function figurePoints(figure: Figure): Point[] {
  return [figure.head, ...figure.segments.flatMap((s) => [s.from, s.to])]
}

const STANDING: Angles = {
  trunk: 180,
  nearUpperArm: 8,
  nearForearm: 14,
  farUpperArm: -6,
  farForearm: -2,
  nearThigh: 0,
  nearShin: 0,
  farThigh: 0,
  farShin: 0,
}

const FOOT_X = 58

/** Six movement patterns covering the seeded catalogue (Appendix B). */
export const PATTERNS: Record<IllustrationKey, Pattern> = {
  // Squats, bridges, step-ups: a hip-and-knee hinge over planted feet.
  hinge: {
    durationMs: 3200,
    from: { anchor: "foot", at: { x: FOOT_X, y: GROUND_Y }, ...STANDING },
    to: {
      anchor: "foot",
      at: { x: FOOT_X, y: GROUND_Y },
      ...STANDING,
      trunk: 150,
      nearUpperArm: 78,
      nearForearm: 84,
      farUpperArm: 72,
      farForearm: 80,
      nearThigh: 62,
      nearShin: -26,
      farThigh: 58,
      farShin: -24,
    },
  },
  // Wall slides, presses, heel raises: arms press from the chest to overhead.
  push: {
    durationMs: 3000,
    from: {
      anchor: "foot",
      at: { x: FOOT_X, y: GROUND_Y },
      ...STANDING,
      nearUpperArm: 95,
      nearForearm: 150,
      farUpperArm: 85,
      farForearm: 140,
    },
    to: {
      anchor: "foot",
      at: { x: FOOT_X, y: GROUND_Y },
      ...STANDING,
      nearUpperArm: 165,
      nearForearm: 170,
      farUpperArm: 158,
      farForearm: 164,
    },
  },
  // Rows, retraction, Y-raises: arms reach forward, then pull back.
  pull: {
    durationMs: 2800,
    from: {
      anchor: "foot",
      at: { x: FOOT_X, y: GROUND_Y },
      ...STANDING,
      nearUpperArm: 88,
      nearForearm: 90,
      farUpperArm: 84,
      farForearm: 88,
    },
    to: {
      anchor: "foot",
      at: { x: FOOT_X, y: GROUND_Y },
      ...STANDING,
      nearUpperArm: -28,
      nearForearm: 62,
      farUpperArm: -34,
      farForearm: 56,
    },
  },
  // Wall sits, quad sets, stretches: a held position with a gentle pulse.
  hold_isometric: {
    durationMs: 4200,
    wallX: 44,
    from: {
      anchor: "foot",
      at: { x: 66, y: GROUND_Y },
      ...STANDING,
      nearUpperArm: 30,
      nearForearm: 70,
      farUpperArm: 24,
      farForearm: 64,
      nearThigh: 88,
      nearShin: 0,
      farThigh: 86,
      farShin: 2,
    },
    to: {
      anchor: "foot",
      at: { x: 66, y: GROUND_Y },
      ...STANDING,
      trunk: 177,
      nearUpperArm: 34,
      nearForearm: 74,
      farUpperArm: 28,
      farForearm: 68,
      nearThigh: 82,
      nearShin: 3,
      farThigh: 80,
      farShin: 4,
    },
  },
  // Rotations, pendulums, mobility: arms swing through in opposition.
  rotate: {
    durationMs: 3400,
    from: {
      anchor: "foot",
      at: { x: FOOT_X, y: GROUND_Y },
      ...STANDING,
      trunk: 176,
      nearUpperArm: 70,
      nearForearm: 84,
      farUpperArm: -60,
      farForearm: -70,
    },
    to: {
      anchor: "foot",
      at: { x: FOOT_X, y: GROUND_Y },
      ...STANDING,
      trunk: 184,
      nearUpperArm: -60,
      nearForearm: -70,
      farUpperArm: 70,
      farForearm: 84,
    },
  },
  // Bird-dog, dead bug, planks: a braced four-point base, opposite arm and
  // leg extending.
  brace: {
    durationMs: 3600,
    from: {
      anchor: "hip",
      at: { x: 50, y: GROUND_Y - 17 },
      footOffset: 0,
      trunk: 110,
      nearUpperArm: 0,
      nearForearm: 0,
      farUpperArm: 2,
      farForearm: 0,
      nearThigh: 0,
      nearShin: -90,
      farThigh: 2,
      farShin: -88,
    },
    to: {
      anchor: "hip",
      at: { x: 50, y: GROUND_Y - 17 },
      footOffset: 0,
      trunk: 107,
      nearUpperArm: 104,
      nearForearm: 100,
      farUpperArm: 2,
      farForearm: 0,
      nearThigh: 0,
      nearShin: -90,
      farThigh: -84,
      farShin: -88,
    },
  },
}

export const ILLUSTRATION_KEYS = Object.keys(PATTERNS) as IllustrationKey[]

export function isIllustrationKey(value: string): value is IllustrationKey {
  return (ILLUSTRATION_KEYS as readonly string[]).includes(value)
}

/** The pattern for a stored key; unknown or missing keys get the calm
 * isometric hold rather than nothing. */
export function patternFor(key: string | null | undefined): Pattern {
  return key && isIllustrationKey(key) ? PATTERNS[key] : PATTERNS.hold_isometric
}

/** Ping-pong progress for a looping demonstration: 0 → 1 → 0 per cycle,
 * eased (cosine) so the figure slows into each end position. */
export function loopProgress(elapsedMs: number, durationMs: number): number {
  const phase = (elapsedMs % durationMs) / durationMs
  return (1 - Math.cos(phase * 2 * Math.PI)) / 2
}

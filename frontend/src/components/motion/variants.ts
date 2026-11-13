import type { Transition, Variants } from "motion/react"

export const revealContainer: Variants = {
  hidden: {},
  visible: { transition: { staggerChildren: 0.06 } },
}

export const revealItem: Variants = {
  hidden: { opacity: 0, y: 12 },
  visible: {
    opacity: 1,
    y: 0,
    transition: { duration: 0.3, ease: "easeOut" },
  },
}

export const hoverLift = { y: -2, scale: 1.01 } as const
export const pressed = { scale: 0.98 } as const

export const springSoft: Transition = {
  type: "spring",
  stiffness: 400,
  damping: 30,
}

export const pageCrossfade = {
  initial: { opacity: 0, filter: "blur(6px)" },
  animate: { opacity: 1, filter: "blur(0px)" },
}

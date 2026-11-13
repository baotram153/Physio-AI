"use client"

import { useEffect, useState } from "react"
import {
  Toaster as Sonner,
  type ToasterProps,
} from "sonner"
import {
  CircleCheckIcon,
  InfoIcon,
  TriangleAlertIcon,
  OctagonXIcon,
  Loader2Icon,
} from "lucide-react"

const Toaster = ({ ...props }: ToasterProps) => {
  const [position, setPosition] = useState<
    NonNullable<ToasterProps["position"]>
  >("top-right")

  useEffect(() => {
    const mq = window.matchMedia("(max-width: 640px)")
    const update = () =>
      setPosition(mq.matches ? "bottom-center" : "top-right")
    update()
    mq.addEventListener("change", update)
    return () => mq.removeEventListener("change", update)
  }, [])

  return (
    <Sonner
      theme="light"
      position={position}
      className="toaster group"
      icons={{
        success: <CircleCheckIcon className="size-4" />,
        info: <InfoIcon className="size-4" />,
        warning: <TriangleAlertIcon className="size-4" />,
        error: <OctagonXIcon className="size-4" />,
        loading: <Loader2Icon className="size-4 animate-spin" />,
      }}
      style={
        {
          "--normal-bg": "var(--glass-bg-strong)",
          "--normal-text": "var(--foreground)",
          "--normal-border": "var(--glass-border-strong)",
          "--border-radius": "var(--radius)",
        } as React.CSSProperties
      }
      toastOptions={{
        classNames: {
          toast: "glass-strong",
        },
      }}
      {...props}
    />
  )
}

export { Toaster }

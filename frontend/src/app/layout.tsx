import type { Metadata } from "next"
import { DM_Sans, Newsreader } from "next/font/google"
import { MotionConfig } from "motion/react"
import { MeshBackground } from "@/components/mesh-background"
import { Providers } from "@/components/providers"
import { Toaster } from "@/components/ui/sonner"
import "./globals.css"

const dmSans = DM_Sans({
  variable: "--font-dm-sans",
  subsets: ["latin"],
  display: "swap",
})

const newsreader = Newsreader({
  variable: "--font-newsreader",
  subsets: ["latin"],
  display: "swap",
})

export const metadata: Metadata = {
  title: {
    default: "Physio-AI",
    template: "%s · Physio-AI",
  },
  description:
    "Clinician-supervised physiotherapy exercise prescription — assess, draft, approve, exercise, improve.",
}

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode
}>) {
  return (
    <html lang="en">
      <body
        className={`${dmSans.variable} ${newsreader.variable} font-sans antialiased`}
      >
        <MotionConfig reducedMotion="user">
          <MeshBackground />
          <Providers>{children}</Providers>
          <Toaster />
        </MotionConfig>
      </body>
    </html>
  )
}

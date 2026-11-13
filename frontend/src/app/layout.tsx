import type { Metadata } from "next"
import { Instrument_Serif, Inter } from "next/font/google"
import { MotionConfig } from "motion/react"
import { MeshBackground } from "@/components/mesh-background"
import { Toaster } from "@/components/ui/sonner"
import "./globals.css"

const inter = Inter({
  variable: "--font-inter",
  subsets: ["latin"],
})

const instrumentSerif = Instrument_Serif({
  variable: "--font-instrument-serif",
  weight: "400",
  subsets: ["latin"],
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
        className={`${inter.variable} ${instrumentSerif.variable} font-sans antialiased`}
      >
        <MotionConfig reducedMotion="user">
          <MeshBackground />
          {children}
          <Toaster />
        </MotionConfig>
      </body>
    </html>
  )
}

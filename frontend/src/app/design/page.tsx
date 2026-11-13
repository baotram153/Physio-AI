"use client"

import { motion } from "motion/react"
import { toast } from "sonner"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Switch } from "@/components/ui/switch"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Skeleton } from "@/components/ui/skeleton"
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog"
import { RevealGroup, RevealItem } from "@/components/motion/reveal"
import { hoverLift, pressed, springSoft } from "@/components/motion/variants"

const swatches = [
  { name: "Cream canvas", token: "--background", value: "#F7F0E6", fill: "#F7F0E6" },
  { name: "Navy ink", token: "--foreground", value: "#17243A", fill: "#17243A" },
  { name: "Brand blue", token: "--primary", value: "#1D4ED8", fill: "#1D4ED8" },
  { name: "Brand hover", token: "--primary-hover", value: "#1A44BE", fill: "#1A44BE" },
  { name: "Success", token: "--success", value: "#0F7B4C", fill: "#0F7B4C" },
  { name: "Warning", token: "--warning", value: "#B45309", fill: "#B45309" },
  { name: "Danger", token: "--destructive", value: "#B42318", fill: "#B42318" },
]

const navyRamp = [
  { label: "Secondary text · 64%", value: "rgba(23,36,58,.64)" },
  { label: "Muted text · 45%", value: "rgba(23,36,58,.45)" },
  { label: "Hairline · 12%", value: "rgba(23,36,58,.12)" },
]

function SectionShell({
  number,
  title,
  description,
  children,
}: {
  number: string
  title: string
  description: string
  children: React.ReactNode
}) {
  return (
    <section className="mx-auto w-full max-w-5xl px-6 py-14">
      <RevealGroup>
        <RevealItem>
          <p className="text-numeral text-sm text-muted-foreground">{number}</p>
          <h2 className="text-display-2 mt-1 mb-2">{title}</h2>
          <p className="mb-8 max-w-2xl text-text-secondary">{description}</p>
        </RevealItem>
        <RevealItem>{children}</RevealItem>
      </RevealGroup>
    </section>
  )
}

export default function DesignPage() {
  return (
    <main className="min-h-screen">
      <header className="mx-auto w-full max-w-5xl px-6 pt-20 pb-4">
        <h1 className="text-display-1">Calm clinical editorial</h1>
        <p className="mt-4 max-w-2xl text-text-secondary">
          The Physio-AI design system: warm cream canvas, deep navy ink, a
          single brand blue, three glass tiers over a slow gradient mesh, and
          Newsreader for headings with DM Sans for the interface. Light mode
          only in Phase 1.
        </p>
      </header>

      <SectionShell
        number="01"
        title="Palette"
        description="A restrained, financial-grade palette. Semantic colors are desaturated to sit calmly on cream; the navy opacity ramp derives every neutral."
      >
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-7">
          {swatches.map((sw) => (
            <div key={sw.token} className="flex flex-col gap-2">
              <div
                className="h-16 rounded-lg border border-border"
                style={{ background: sw.fill }}
              />
              <div className="text-xs font-medium">{sw.name}</div>
              <div className="font-mono text-[10px] text-muted-foreground">
                {sw.value}
              </div>
            </div>
          ))}
        </div>
        <div className="mt-4 flex flex-wrap gap-3">
          {navyRamp.map((r) => (
            <div
              key={r.label}
              className="flex items-center gap-3 rounded-lg border border-border bg-background px-4 py-2"
            >
              <span
                className="size-5 rounded-full border border-border"
                style={{ background: r.value }}
              />
              <span className="text-xs text-text-secondary">
                {r.label}
              </span>
            </div>
          ))}
          <div className="flex items-center gap-3 rounded-lg border border-border bg-background px-4 py-2">
            <span
              className="size-5 rounded-full"
              style={{ background: "rgba(29,78,216,.35)" }}
            />
            <span className="text-xs text-text-secondary">
              Focus ring · brand 35%
            </span>
          </div>
        </div>
      </SectionShell>

      <SectionShell
        number="02"
        title="Typography"
        description="Newsreader carries display and heading moments; DM Sans carries the interface. Base scale 12/14/16 with 1.5 line height, and dosages or counts use DM Sans tabular numerals."
      >
        <div className="space-y-6">
          <div>
            <p className="text-display-1">From assessment to plan</p>
            <p className="mt-1 font-mono text-[10px] text-muted-foreground">
              text-display-1 · Newsreader · clamp(2.75rem, 6vw, 4.5rem)
            </p>
          </div>
          <div>
            <p className="text-display-2">Your clinician approves every step</p>
            <p className="mt-1 font-mono text-[10px] text-muted-foreground">
              text-display-2 · Newsreader · clamp(1.9rem, 3.5vw, 2.75rem)
            </p>
          </div>
          <div>
            <p className="text-display-3">Every step is supervised</p>
            <p className="mt-1 font-mono text-[10px] text-muted-foreground">
              text-display-3 · Newsreader · clamp(1.35rem, 2vw, 1.75rem)
            </p>
          </div>
          <div className="max-w-2xl space-y-2">
            <p className="text-base">
              Body · DM Sans · 16px / 1.5 — the primary reading size for
              instructions and summaries.
            </p>
            <p className="text-sm text-text-secondary">
              Secondary · DM Sans · 14px · 64% navy — supporting detail and
              metadata.
            </p>
            <p className="text-xs text-muted-foreground">
              Muted · DM Sans · 12px · 45% navy — timestamps and captions.
            </p>
            <p className="text-numeral">
              3 × 12 · 30s hold · 6 exercises · day 4 of 28
            </p>
            <p className="mt-1 font-mono text-[10px] text-muted-foreground">
              text-numeral · DM Sans · tabular numerals
            </p>
          </div>
        </div>
      </SectionShell>

      <SectionShell
        number="03"
        title="Headings &amp; titles"
        description="Newsreader owns every heading and title surface. DM Sans owns everything else — navigation, controls, metadata, and numerals."
      >
        <div className="glass space-y-6 rounded-xl p-6">
          <div className="grid gap-2 md:grid-cols-[11rem_1fr] md:items-baseline">
            <p className="font-mono text-[10px] text-muted-foreground">
              h2 · text-display-2
            </p>
            <h2 className="text-display-2">Assess. Draft. Approve.</h2>
          </div>
          <div className="grid gap-2 md:grid-cols-[11rem_1fr] md:items-baseline">
            <p className="font-mono text-[10px] text-muted-foreground">
              h3 · text-display-3
            </p>
            <h3 className="text-display-3">Today&apos;s exercises</h3>
          </div>
          <div className="grid gap-2 md:grid-cols-[11rem_1fr] md:items-baseline">
            <p className="font-mono text-[10px] text-muted-foreground">
              h4–h6 · base heading rule
            </p>
            <div className="space-y-1">
              <h4 className="text-base">Quad sets · 3 × 12</h4>
              <h5 className="text-sm">Precautions</h5>
              <h6 className="text-xs uppercase tracking-wide text-muted-foreground">
                Session notes
              </h6>
            </div>
          </div>
          <div className="grid gap-2 md:grid-cols-[11rem_1fr] md:items-baseline">
            <p className="font-mono text-[10px] text-muted-foreground">
              CardTitle · text-title
            </p>
            <CardTitle>Key numbers</CardTitle>
          </div>
          <div className="grid gap-2 md:grid-cols-[11rem_1fr] md:items-baseline">
            <p className="font-mono text-[10px] text-muted-foreground">
              DialogTitle · font-heading
            </p>
            <span className="font-heading text-base font-medium">
              Approve this plan?
            </span>
          </div>
          <div className="grid gap-2 md:grid-cols-[11rem_1fr] md:items-baseline">
            <p className="font-mono text-[10px] text-muted-foreground">
              th · base heading rule
            </p>
            <table className="w-full text-left text-sm">
              <thead className="border-b border-border">
                <tr>
                  <th className="py-2 pr-4 font-medium">Exercise</th>
                  <th className="py-2 pr-4 font-medium">Dosage</th>
                  <th className="py-2 font-medium">Day</th>
                </tr>
              </thead>
              <tbody className="text-text-secondary">
                <tr>
                  <td className="py-2 pr-4">Quad sets</td>
                  <td className="py-2 pr-4">3 × 12</td>
                  <td className="py-2">Mon · Thu</td>
                </tr>
              </tbody>
            </table>
          </div>
          <div className="grid gap-2 md:grid-cols-[11rem_1fr] md:items-baseline">
            <p className="font-mono text-[10px] text-muted-foreground">
              body · DM Sans
            </p>
            <p className="max-w-2xl text-sm text-text-secondary">
              Navigation links, buttons, labels, inputs, tabs, badges, table
              cells, metadata, and toasts all inherit DM Sans from the page.
            </p>
          </div>
          <fieldset className="rounded-lg border border-border p-4">
            <legend className="px-1 text-sm">Grouped fields · legend</legend>
            <p className="text-sm text-text-secondary">
              Legends use the same Newsreader rule as table headers.
            </p>
          </fieldset>
        </div>
      </SectionShell>

      <SectionShell
        number="04"
        title="Glass on mesh"
        description="Three glass tiers over the live gradient mesh: subtle for compact chrome, default for content cards, strong for sticky bars and floating toasts. Modals use a solid 97% cream panel — never glass-on-glass."
      >
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="glass-subtle rounded-xl p-5">
            <p className="text-title">glass-subtle</p>
            <p className="mt-1 font-mono text-[10px] text-muted-foreground">
              white 38% · blur 12px
            </p>
            <p className="mt-3 text-sm text-text-secondary">
              Chips, tab rails, inline toolbars, and compact panels.
            </p>
          </div>
          <div className="glass rounded-xl p-5">
            <p className="text-title">glass</p>
            <p className="mt-1 font-mono text-[10px] text-muted-foreground">
              white 55% · blur 18px
            </p>
            <p className="mt-3 text-sm text-text-secondary">
              The default for cards and content panels across both apps.
            </p>
          </div>
          <div className="glass-strong rounded-xl p-5">
            <p className="text-title">glass-strong</p>
            <p className="mt-1 font-mono text-[10px] text-muted-foreground">
              white 72% · blur 24px
            </p>
            <p className="mt-3 text-sm text-text-secondary">
              Sticky headers, bottom tab bars, and floating toasts.
            </p>
          </div>
          <div className="solid-panel rounded-xl p-5">
            <p className="text-title">solid-panel</p>
            <p className="mt-1 font-mono text-[10px] text-muted-foreground">
              97% cream · no blur
            </p>
            <p className="mt-3 text-sm text-text-secondary">
              Dialogs, sheets, and popovers stay opaque over the blurred
              backdrop.
            </p>
          </div>
        </div>
        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          <div className="glass glass-interactive rounded-xl p-5">
            <p className="text-title">glass-interactive</p>
            <p className="mt-1 font-mono text-[10px] text-muted-foreground">
              hover fill + shadow only
            </p>
            <p className="mt-3 text-sm text-text-secondary">
              An add-on for clickable surfaces. It never animates the blur and
              goes still under reduced motion.
            </p>
          </div>
          <div className="glass-bar rounded-xl px-5 py-4">
            <p className="text-title">glass-bar</p>
            <p className="mt-1 font-mono text-[10px] text-muted-foreground">
              strong tier + bottom hairline
            </p>
            <p className="mt-3 text-sm text-text-secondary">
              Reserved for app headers and the patient bottom tab bar.
            </p>
          </div>
        </div>
        <p className="mt-4 max-w-3xl text-xs text-muted-foreground">
          With no backdrop-filter, reduced transparency, or increased contrast,
          every tier falls back to a readable opaque cream surface. The mesh is
          tuned slightly stronger so the glass visibly refracts color.
        </p>
      </SectionShell>

      <SectionShell
        number="05"
        title="Motion"
        description="Restrained springs, 150–400ms: fade + 12px rise reveals with 60ms stagger, hover lift (−2px, 1.01), pressed scale (0.98), and a 150ms page crossfade on navigation. Everything is disabled under prefers-reduced-motion."
      >
        <div className="grid gap-4 sm:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle>Hover &amp; press</CardTitle>
              <CardDescription>Motion spring physics</CardDescription>
            </CardHeader>
            <CardContent>
              <motion.div
                whileHover={hoverLift}
                whileTap={pressed}
                transition={springSoft}
                className="flex h-24 cursor-default items-center justify-center rounded-lg border border-border bg-background text-sm text-text-secondary"
              >
                Hover, then press me
              </motion.div>
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>Staggered reveal</CardTitle>
              <CardDescription>
                Each section on this page used it — scroll up and back
              </CardDescription>
            </CardHeader>
            <CardContent className="flex gap-3">
              {[0, 1, 2, 3].map((i) => (
                <motion.div
                  key={i}
                  initial={{ opacity: 0, y: 12 }}
                  whileInView={{ opacity: 1, y: 0 }}
                  viewport={{ once: false }}
                  transition={{ duration: 0.3, delay: i * 0.06 }}
                  className="h-16 flex-1 rounded-lg bg-primary/15"
                />
              ))}
            </CardContent>
          </Card>
        </div>
      </SectionShell>

      <SectionShell
        number="06"
        title="Components"
        description="shadcn/ui primitives, fully owned and restyled to the system. Interactive elements default to a 44px touch target."
      >
        <div className="space-y-6">
          <div className="flex flex-wrap items-center gap-3">
            <Button>Primary</Button>
            <Button variant="secondary">Secondary</Button>
            <Button variant="outline">Outline</Button>
            <Button variant="ghost">Ghost</Button>
            <Button variant="destructive">Destructive</Button>
            <Button variant="link">Link</Button>
            <Button size="sm">Small</Button>
            <Button size="lg">Large</Button>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <Badge>Neutral</Badge>
            <Badge variant="secondary">Draft</Badge>
            <Badge className="bg-success/15 text-success border-success/25">
              Verified
            </Badge>
            <Badge className="bg-warning/15 text-warning border-warning/25">
              Needs review
            </Badge>
            <Badge className="bg-destructive/10 text-destructive border-destructive/25">
              Failed
            </Badge>
            <Badge className="bg-primary/10 text-primary border-primary/25">
              AI · mock mode
            </Badge>
          </div>
          <div className="grid gap-6 sm:grid-cols-2">
            <div className="space-y-3">
              <div className="space-y-2">
                <Label htmlFor="design-input">Input · 44px</Label>
                <Input id="design-input" placeholder="e.g. increase quad strength" />
              </div>
              <div className="flex items-center gap-3">
                <Switch id="design-switch" />
                <Label htmlFor="design-switch">Notify clinician on skip</Label>
              </div>
            </div>
            <Tabs defaultValue="today">
              <TabsList className="w-full">
                <TabsTrigger value="today" className="flex-1">Today</TabsTrigger>
                <TabsTrigger value="plan" className="flex-1">Plan</TabsTrigger>
                <TabsTrigger value="history" className="flex-1">History</TabsTrigger>
              </TabsList>
              <TabsContent value="today" className="mt-3 text-sm text-text-secondary">
                Today view exercises grouped by the patient&apos;s schedule.
              </TabsContent>
              <TabsContent value="plan" className="mt-3 text-sm text-text-secondary">
                The full approved plan, grouped by day.
              </TabsContent>
              <TabsContent value="history" className="mt-3 text-sm text-text-secondary">
                Feedback timeline and calendar heat-strip.
              </TabsContent>
            </Tabs>
          </div>
        </div>
      </SectionShell>

      <SectionShell
        number="07"
        title="Feedback &amp; placeholders"
        description="Toasts are glass-strong pills — bottom-center on mobile, top-right on desktop. Modals use a solid 97% cream panel, never glass-on-glass. Job processing shows a shimmer placeholder."
      >
        <div className="grid gap-4 sm:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle>Toasts</CardTitle>
              <CardDescription>Sonner, restyled as glass pills</CardDescription>
            </CardHeader>
            <CardContent className="flex flex-wrap gap-3">
              <Button
                size="sm"
                onClick={() =>
                  toast.success("Plan approved", {
                    description: "The patient can now see their program.",
                  })
                }
              >
                Success
              </Button>
              <Button
                size="sm"
                variant="outline"
                onClick={() => toast.info("Draft generating…")}
              >
                Info
              </Button>
              <Button
                size="sm"
                variant="outline"
                onClick={() =>
                  toast.warning("2 fields need manual input", {
                    description: "Restrictions and stage were left blank.",
                  })
                }
              >
                Warning
              </Button>
              <Button
                size="sm"
                variant="destructive"
                onClick={() => toast.error("Transcription failed")}
              >
                Error
              </Button>
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>Dialog &amp; shimmer</CardTitle>
              <CardDescription>Solid panel modal · AI job placeholder</CardDescription>
            </CardHeader>
            <CardContent className="flex flex-col gap-4">
              <Dialog>
                <DialogTrigger render={<Button variant="outline" />}>
                  Open confirmation sheet
                </DialogTrigger>
                <DialogContent>
                  <DialogHeader>
                    <DialogTitle>Approve this plan?</DialogTitle>
                    <DialogDescription>
                      The patient will see the program immediately. A review
                      date four weeks out is suggested by default.
                    </DialogDescription>
                  </DialogHeader>
                  <DialogFooter>
                    <DialogClose render={<Button variant="outline" />}>
                      Cancel
                    </DialogClose>
                    <DialogClose render={<Button />}>Approve plan</DialogClose>
                  </DialogFooter>
                </DialogContent>
              </Dialog>
              <div className="space-y-2">
                <Skeleton className="h-4 w-2/3" />
                <Skeleton className="h-4 w-full" />
                <div className="shimmer h-4 w-full rounded-md" />
                <p className="text-xs text-muted-foreground">
                  Shimmer = AI job in progress (aria-live announced)
                </p>
              </div>
            </CardContent>
          </Card>
        </div>
      </SectionShell>

      <footer className="mx-auto w-full max-w-5xl px-6 pb-16 text-xs text-muted-foreground">
        Verify with your OS reduced-motion setting enabled: every animation on
        this page goes still — mesh blobs, reveals, lifts, and shimmer.
      </footer>
    </main>
  )
}

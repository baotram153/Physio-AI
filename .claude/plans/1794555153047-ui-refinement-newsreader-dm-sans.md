# UI Refinement Plan — Newsreader, DM Sans, and a Deeper Glass System

**Status:** Proposed
**Date:** 2026-11-13
**Scope:** `frontend/` design system only — no backend, API, data-model, or route changes
**Supersedes:** the **Typography** and **Glass theme** bullets of `.claude/plans/1794474763978-physio-ai-phase1.md` §6.1 only. All other Phase 1 decisions stand.

---

## 1. Objective

Refine the existing "calm clinical editorial" UI on three axes:

1. **Headings and titles use Newsreader** — every semantic heading (`h1`–`h6`), display title, card/dialog title, table header cell, and title-like component slot.
2. **Everything else uses DM Sans** — body copy, navigation links, buttons, labels, inputs, tabs, badges, table cells, metadata, captions, tooltips, toasts, dosages, counts.
3. **Glass becomes a first-class surface system** — three deliberate tiers (subtle / default / strong), an explicit solid-panel exception for modals, real fallbacks for unsupported or reduced-transparency environments, and enough mesh contrast for the effect to read.

The palette, layout, motion language, and screen structure do not change. This is a typography-and-surface refinement, not a redesign.

### Non-goals

- Dark mode, palette changes, new screens, or information-architecture changes
- Backend, API, database, auth, or AI changes
- New runtime dependencies (both fonts load through the already-installed `next/font/google`)
- Glass applied to long data tables or glass-inside-glass nesting
- Replacing shadcn/ui primitives or changing interaction patterns

---

## 2. Current state (verified)

| Area | Current implementation | Gap vs target |
|---|---|---|
| Font loading | `frontend/src/app/layout.tsx:2` imports `Instrument_Serif` and `Inter`; body applies `--font-inter` and `--font-instrument-serif` | Newsreader and DM Sans are absent |
| Font tokens | `frontend/src/app/globals.css:116-119` maps `--font-sans` → Inter, `--font-serif` / `--font-heading` → Instrument Serif | Tokens must point at the new families |
| Display utilities | `globals.css:162-181` hardcode `var(--font-instrument-serif)` | Must use `var(--font-heading)` so future swaps are one-line |
| Numeral utility | `globals.css:178-181` makes `text-numeral` a serif utility | Target says non-heading text is DM Sans; numerals should be DM Sans `tabular-nums` |
| Heading coverage | Only `CardTitle` (`card.tsx:40`) and `DialogTitle` (`dialog.tsx:125`) use `font-heading`; page `<h1>`s rely on ad-hoc Tailwind classes | No global heading rule; future headings will drift |
| Glass | One `glass` utility (`globals.css:143-149`) used by Card and Toaster; dialogs use `bg-popover` | No tiers, no sheen, no app-bar utility, no fallback strategy |
| Mesh | `MeshBackground` + blobs at 8–10% brand alpha (`globals.css:240-329`) | Glass reads faintly; mesh may need slightly more contrast behind glass surfaces |
| Showcase | `/design` documents Instrument Serif/Inter and one glass card | Must document and visually prove the new system |
| Docs | `AGENTS.md` design-system line says "serif display + Inter body" | Must be updated to Newsreader + DM Sans and the glass tiers |

---

## 3. Target design decisions

### 3.1 Typography roles

**Heading taxonomy — Newsreader**

| Surface | Why it is a heading/title |
|---|---|
| `h1`–`h6` | Semantic headings |
| `th`, `legend` | Literal headers/titles of tabular and grouped content |
| `.text-display-1/2/3`, `.text-title` | Display and section-title utilities |
| `CardTitle`, `DialogTitle`, and future `SheetTitle` / `AlertDialogTitle` | Component title slots |
| Page headers, section headers, hero headline, app wordmark | Title-bearing chrome |
| Pull quotes and editorial standfirsts | Display voice, not body copy |

**DM Sans — everything else**

Body copy, inline links, nav links, buttons, form labels, inputs, selects, textareas, tabs, badges, table cells, metadata, timestamps, captions, helper text, tooltips, toasts, keyboard hints, dosage values, counts, and progress labels.

**Literal interpretation note:** structural `<header>` elements and navigation links inside them are chrome, not headings — they stay DM Sans. Table `<th>` and `<legend>` are treated as headers and use Newsreader. If the product later wants data-table headers in DM Sans, remove only `th` from the base heading rule; the rest of the system is unaffected.

**Font loading** — `frontend/src/app/layout.tsx`

```tsx
import { DM_Sans, Newsreader } from "next/font/google"

const dmSans = DM_Sans({
  subsets: ["latin"],
  variable: "--font-dm-sans",
  display: "swap",
})

const newsreader = Newsreader({
  subsets: ["latin"],
  variable: "--font-newsreader",
  style: ["normal", "italic"],
  display: "swap",
})
```

- Self-hosted by `next/font`, so no runtime request to Google and no CSP change.
- Load only the normal variable faces actually used; include Newsreader italic only if pull quotes or italic editorial accents ship. Do not load DM Sans italic until a real use exists.
- Keep `display: "swap"` and the generated size-adjust fallback to minimize layout shift.

**Tokens** — `frontend/src/app/globals.css`

```css
@theme inline {
  --font-sans: var(--font-dm-sans), "DM Sans", ui-sans-serif, system-ui, sans-serif;
  --font-serif: var(--font-newsreader), "Newsreader", ui-serif, Georgia, serif;
  --font-heading: var(--font-newsreader), "Newsreader", ui-serif, Georgia, serif;
}
```

**Global base rule**

```css
@layer base {
  h1, h2, h3, h4, h5, h6, th, legend {
    font-family: var(--font-heading);
    font-weight: 500;
    letter-spacing: -0.01em;
  }

  h1, h2, h3 {
    text-wrap: balance;
  }
}
```

- Display utilities keep `font-weight: 400`; utilities override the base weight because utilities layer after base. Small titles stay at 500 because Newsreader at 16px reads too light at 400.
- Add `.text-display-3` (clamp `1.35rem → 1.75rem`, line-height `1.2`, weight `500`) for section headings.
- Add `.text-title` (Newsreader, weight `500`, line-height `1.35`, letter-spacing `-0.005em`) for reusable non-`<h*>` title text.
- Change `.text-numeral` to `font-family: var(--font-sans); font-variant-numeric: tabular-nums;` — dosages and counts are data, not titles.
- Keep `--font-serif` as an alias of Newsreader for prose/pull quotes; do not introduce a third family.

**Typography scale** (family change only; sizes stay as today)

| Utility | Family | Size / line | Weight |
|---|---|---|---|
| `text-display-1` | Newsreader | `clamp(2.75rem, 6vw, 4.5rem)` / `1.04` | 400 |
| `text-display-2` | Newsreader | `clamp(1.9rem, 3.5vw, 2.75rem)` / `1.1` | 400 |
| `text-display-3` (new) | Newsreader | `clamp(1.35rem, 2vw, 1.75rem)` / `1.2` | 500 |
| `text-title` (new) | Newsreader | inherits / `1.35` | 500 |
| body | DM Sans | `1rem` / `1.5` | 400 |
| secondary / muted | DM Sans | `0.875rem` / `0.75rem` | 400 |
| `text-numeral` | DM Sans | inherits | 400, tabular |

### 3.2 Glass system

Replace the single `glass` utility with four explicit surfaces. Every surface must be readable over the busiest point of the mesh.

| Utility | Fill | Blur / saturation | Border / shadow | Intended use |
|---|---|---|---|---|
| `glass-subtle` | `rgba(255,255,255,.38)` | `blur(12px) saturate(1.3)` | hairline `rgba(23,36,58,.06)`; light shadow | Chips, tab rail, inline toolbars, compact panels |
| `glass` (default) | `rgba(255,255,255,.55)` + sheen | `blur(18px) saturate(1.5)` | hairline `.08`; inset top highlight; current layered shadow | Cards, content panels, default surfaces |
| `glass-strong` | `rgba(255,255,255,.72)` | `blur(24px) saturate(1.6)` | hairline `.10`; inset top highlight; deeper shadow | Sticky app header, bottom tab bar, toasts, floating filter bars |
| `solid-panel` | 97% cream | no blur on itself; overlay blurs underneath | hairline `.12`; glass shadow | Dialogs, sheets, popovers — never glass-on-glass |

**Default glass recipe**

```css
@utility glass {
  position: relative;
  background:
    linear-gradient(135deg, rgba(255, 255, 255, 0.5), rgba(255, 255, 255, 0.04) 45%),
    radial-gradient(120% 140% at 100% 0%, rgba(29, 78, 216, 0.035), transparent 55%),
    var(--glass-bg);
  -webkit-backdrop-filter: blur(18px) saturate(1.5);
  backdrop-filter: blur(18px) saturate(1.5);
  border: 1px solid var(--glass-border);
  box-shadow:
    inset 0 1px 0 var(--glass-highlight),
    var(--glass-shadow);
}
```

- The sheen is background layers, not a pseudo-element, so children need no z-index management and focus rings are unaffected.
- Add `glass-bar`: `glass-strong` plus a bottom hairline and safe-area padding; the future clinician/patient app shells use it.
- Add `glass-interactive`: hover raises fill by ~0.06 alpha and deepens the shadow; it transitions color/shadow only, never `backdrop-filter`. Pair with the existing `.lift` utility for motion.
- **No glass-on-glass:** nested regions inside a card use `bg-foreground/[0.04]`, `bg-muted`, or transparency. Dialogs and popovers use `solid-panel` and blur only the backdrop.
- **Mesh tuning:** raise the navy/brand blob alphas from 8–10% to roughly 10–14% and keep the 40–60s drift; the glass must visibly refract color rather than sit on flat cream. Preserve the grain and all `prefers-reduced-motion` overrides.
- **Fallbacks:**
  - Always emit both `-webkit-backdrop-filter` and standard `backdrop-filter`.
  - `@supports not ((backdrop-filter: blur(1px)) or (-webkit-backdrop-filter: blur(1px)))` → opaque `color-mix(in srgb, var(--background) 94%, white)` background, no blur.
  - `@media (prefers-reduced-transparency: reduce)` → the same opaque fallback.
  - `@media (prefers-contrast: more)` → solid background, border at 24% navy, no translucency.
- **Performance:** cap blur at 24px; never animate `backdrop-filter`; avoid glass on long virtualized tables (use a glass wrapper and solid rows); assume no more than ~8 blurred layers in one viewport.
- **Accessibility:** body/secondary text must stay at WCAG AA contrast over the worst-case mesh overlap; glass is never the only affordance (borders and focus rings remain); existing brand-blue focus treatment is unchanged.

### 3.3 Motion

No new motion primitives. `glass-interactive` reuses the existing spring hover/press language and must remain inert under `prefers-reduced-motion` (no transform or filter transitions).

---

## 4. Implementation tasks (ordered)

### T1 — Font foundation

**Files:** `frontend/src/app/layout.tsx`, `frontend/src/app/globals.css`

1. Replace the `Instrument_Serif` / `Inter` imports and instances with `Newsreader` / `DM_Sans`.
2. Apply `--font-newsreader` and `--font-dm-sans` variables on `<body>`; keep `font-sans antialiased`.
3. Remap `--font-sans`, `--font-serif`, and `--font-heading`; remove every `instrument-serif` and `font-inter` reference.
4. Point all display utilities at `var(--font-heading)` instead of a hardcoded family.

**Done when:** a production build serves only Newsreader/DM Sans font files, `document.fonts` resolves both, and no old family name exists in `frontend/src`.

### T2 — Heading and title application

**Files:** `globals.css`, `frontend/src/app/page.tsx`, `frontend/src/app/design/page.tsx`, `frontend/src/components/ui/card.tsx`, `frontend/src/components/ui/dialog.tsx`

1. Add the global heading rule and `text-wrap: balance` for `h1`–`h3`.
2. Add `text-display-3` and `text-title`; convert `CardTitle`/`DialogTitle` to the title utility only if it does not change their rendered size.
3. Change `.text-numeral` to DM Sans tabular numerals.
4. Replace the landing placeholder's `text-4xl font-semibold tracking-tight` with a display utility so it inherits the editorial scale.
5. Audit every `<h1>`–`<h6>`, `CardTitle`, `DialogTitle`, `th`, and `legend`; confirm no explicit sans override wins.

**Done when:** computed styles show Newsreader for every heading/title and DM Sans for all non-heading text on `/` and `/design`.

### T3 — Glass tokens and utilities

**Files:** `globals.css`

1. Add tokens: `--glass-bg-subtle`, `--glass-bg`, `--glass-bg-strong`, `--glass-border`, `--glass-border-strong`, `--glass-highlight`, `--glass-shadow`, `--glass-shadow-strong`, `--glass-fallback`.
2. Implement `glass-subtle`, refined `glass`, `glass-strong`, `glass-bar`, and `glass-interactive`; keep `solid-panel`.
3. Add the `@supports`, reduced-transparency, and increased-contrast fallback blocks.
4. Tune the mesh blob alphas for perceptible refraction while leaving the palette unchanged.
5. Keep `--card` pointed at `var(--glass-bg)` so shadcn Card stays the default glass surface.

**Done when:** `/design` shows three visually distinct tiers over the live mesh; disabling `backdrop-filter` in DevTools yields readable opaque surfaces; no nested glass surface is introduced.

### T4 — Component integration

**Files:** `frontend/src/components/ui/{card,dialog,sonner,tabs,button,badge,input,textarea}.tsx`

1. **Card:** continues to use `.glass`; confirm header/footer dividers remain visible (use translucent navy, not a second glass layer).
2. **Dialog:** apply `.solid-panel` to `DialogContent`; keep the blurred overlay; title remains Newsreader.
3. **Toaster:** switch toast class from `glass` to `glass-strong`; ensure toast text is DM Sans and long messages wrap.
4. **Tabs:** keep functional labels DM Sans; keep the rail `bg-muted` inside cards; use `glass-subtle` only for page-level tab bars. Do not add glass inside a glass card.
5. **Button / Badge / Input / Textarea:** verify DM Sans inheritance; no typography or glass changes required beyond the global tokens. Do not make inputs translucent enough to hurt readability.
6. **Future surface rule:** any new sticky header, sidebar, sheet, or bottom tab bar must pick an existing tier from §3.2 rather than inventing a new alpha/blur.

**Done when:** every existing primitive renders with the intended tier, and the `/design` component gallery shows no glass-on-glass or serif body text.

### T5 — `/design` showcase update

**File:** `frontend/src/app/design/page.tsx`

1. Update the typography copy: Newsreader for headings/titles, DM Sans for body/UI, tabular DM Sans numerals for dosages.
2. Add a heading taxonomy specimen: `h1`/`h2`/`h3`, `CardTitle`, `DialogTitle`, and a `th` row, each labelled with its resolved family.
3. Expand "Glass on mesh" into a tier comparison: `glass-subtle`, `glass`, `glass-strong`, plus `glass-interactive` and a `solid-panel` note explaining why modals stay opaque.
4. Add a short fallback/reduced-transparency note and a contrast reminder.
5. Renumber sections and keep the existing motion/component/feedback sections.

**Done when:** the page is the single source of truth for the refined system and a reviewer can approve typography and glass without reading CSS.

### T6 — Guards, docs, and validation

**Files:** `AGENTS.md`, `frontend/src/app/design-tokens.test.ts` (new)

1. Update the `AGENTS.md` design-system line from "serif display + Inter body" to "Newsreader display + DM Sans body, three-tier glass system"; mention reduced-transparency fallbacks.
2. Add a Vitest static guard that reads `globals.css` and `layout.tsx` and asserts:
   - `--font-dm-sans`, `--font-newsreader`, and `--font-heading` exist;
   - no `Instrument_Serif`, `Inter`, `instrument-serif`, or `font-inter` remains in those files;
   - `glass-subtle`, `glass-strong`, and `solid-panel` utilities exist.
3. Run the validation suite in §7.
4. Manually verify at 360px, 768px, 1280px, and 1440px widths, at 200% zoom, with long card titles, with reduced motion, and with reduced transparency.

**Done when:** `make lint`, `make typecheck`, `make test`, and `make gen-api-check` pass; the guard test fails if the old fonts are reintroduced.

---

## 5. File change map

| File | Change | Risk |
|---|---|---|
| `frontend/src/app/layout.tsx` | Swap font imports/variables | Low — isolated |
| `frontend/src/app/globals.css` | Font tokens, heading base, glass tiers, fallbacks, mesh tuning | Medium — affects every surface |
| `frontend/src/app/page.tsx` | Use display utility for the placeholder title | Low |
| `frontend/src/app/design/page.tsx` | Typography copy + glass tier showcase | Low |
| `frontend/src/components/ui/card.tsx` | Title utility confirmation; no structural change | Low |
| `frontend/src/components/ui/dialog.tsx` | `solid-panel`; title confirmation | Low |
| `frontend/src/components/ui/sonner.tsx` | `glass-strong` toast class | Low |
| `frontend/src/components/ui/tabs.tsx` | Verify DM Sans; no glass nesting | Low |
| `frontend/src/components/ui/{button,badge,input,textarea}.tsx` | Verify inherited family; no functional change | Low |
| `frontend/src/app/design-tokens.test.ts` | Static regression guard | Low |
| `AGENTS.md` | Design-system documentation update | Low |

No backend files, generated API types, migrations, env vars, or dependencies change.

---

## 6. Acceptance criteria

- [ ] Newsreader is the computed family for every `h1`–`h6`, `th`, `legend`, display utility, `CardTitle`, `DialogTitle`, page title, and app wordmark.
- [ ] DM Sans is the computed family for all other text, including nav links, buttons, labels, inputs, tabs, badges, table cells, metadata, toasts, and numerals.
- [ ] `text-numeral` uses DM Sans with tabular figures.
- [ ] `rg "Instrument_Serif|instrument-serif|font-inter|Inter" frontend/src` returns no font-related matches.
- [ ] Three glass tiers are visually distinguishable over the mesh, and `solid-panel` is used for dialogs/popovers.
- [ ] No glass-on-glass nesting exists in the current UI; nested content uses tinted/solid surfaces.
- [ ] With `backdrop-filter` unsupported and with `prefers-reduced-transparency: reduce`, surfaces remain opaque and readable.
- [ ] Body/secondary text meets AA contrast over the busiest mesh area.
- [ ] Long titles wrap without clipping at 360px and 200% zoom.
- [ ] `prefers-reduced-motion` still disables mesh drift, reveals, lifts, shimmer, and page transitions.
- [ ] `make lint`, `make typecheck`, `make test`, `make gen-api-check`, and `cd frontend && npm run build` pass.
- [ ] `/design` documents the new typography roles and glass tiers.

---

## 7. Validation

```bash
make lint
make typecheck
make test
make gen-api-check
cd frontend && npm run build
make dev-web   # manual review of / and /design
```

Playwright e2e is not required for this change because no route, flow, or data contract changes. Run `make test-e2e` only if the shared layout change reveals a regression in an existing flow and the Docker Compose stack is available.

**Manual QA checklist**

1. `/design` — computed styles for each specimen; glass tiers over the moving mesh.
2. DevTools → rendering → disable backdrop-filter; confirm opaque fallback.
3. OS reduced-transparency and reduced-motion settings; confirm the documented behavior.
4. Contrast check on the darkest/largest blob intersection behind a card.
5. Responsive sweep at 360/768/1280/1440 and 200% zoom.
6. Network panel — font files are self-hosted `.woff2`, no Google Fonts request, no new CSP entries.

---

## 8. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Newsreader has different metrics from Instrument Serif; small titles may look thin or reflow | Use 500 at title sizes (400 only for display), `text-wrap: balance`, long-title checks at 360px, Georgia fallback |
| Two font families increase payload | Latin subset only, variable faces, self-hosted by `next/font`, load italic only when used |
| Glass reduces text contrast over the mesh | Tune white alpha and text ramp against worst-case blob overlap; AA check in manual QA |
| Backdrop blur affects scroll performance | Cap at 24px, never animate the filter, limit blurred layers per viewport, keep data rows solid |
| Browser support gaps (Safari/Firefox) | Dual `-webkit-`/standard properties, opaque `@supports` fallback, reduced-transparency and increased-contrast modes |
| Future components reintroduce serif body text or invent glass values | Global heading base + `font-heading`/tokens only + static Vitest guard + `AGENTS.md` rule |
| "All headers" ambiguity (table headers vs. nav labels) | Documented taxonomy: `th`/`legend` are headers (Newsreader); nav links/buttons are UI (DM Sans); one-line override if the product disagrees |

---

## 9. Out of scope / follow-ups

- Dark-mode token set (still deferred, not rejected)
- Marketing landing-page build (§9 task 12) and app-shell headers/sidebars (§9 tasks 8–10); they will consume `glass-bar`/`glass-strong` when built
- Visual regression tooling and additional Playwright coverage (Phase 1 e2e scope stays at the two specified flows)
- Any change to the palette, spacing scale, radius scale, or motion variants beyond what is listed here

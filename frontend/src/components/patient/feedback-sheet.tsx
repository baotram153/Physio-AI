"use client"

import { useMutation, useQueryClient } from "@tanstack/react-query"
import { XIcon } from "lucide-react"
import { useEffect, useMemo, useState } from "react"
import { toast } from "sonner"

import { ChoiceChips, Stepper, ToggleChips } from "@/components/patient/choice-chips"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import { apiPut, ApiError } from "@/lib/api-client/client"
import type { components } from "@/lib/api-client/schema"
import { copy } from "@/lib/copy"
import {
  browserStorage,
  clearDraft,
  isNetworkFailure,
  loadDraft,
  saveDraft,
  type FeedbackBody,
} from "@/lib/feedback-drafts"
import { patientKeys } from "@/lib/patient-queries"

type Completion = components["schemas"]["FeedbackCompletion"]
type SymptomResponse = components["schemas"]["SymptomResponse"]
type SymptomOnset = components["schemas"]["SymptomOnset"]
type SymptomDuration = components["schemas"]["SymptomDuration"]
type BarrierType = components["schemas"]["FeedbackBarrierType"]
type Feedback = components["schemas"]["PatientFeedbackOut"]
type Dosage = components["schemas"]["PlanDosage"]

const labels = copy.feedbackTimeline
const sheet = copy.patientApp.feedback

// Option lists are keyed by the API enums (generated types) — each label
// map's `Record<Enum, …>` type makes the compiler flag a missing value.
function options<T extends string>(map: Record<T, string>) {
  return (Object.keys(map) as T[]).map((value) => ({ value, label: map[value] }))
}
const COMPLETIONS = options<Completion>({
  FULL: copy.patientApp.player.full,
  PARTIAL: copy.patientApp.player.partial,
  SKIPPED: copy.patientApp.player.skip,
})
const SYMPTOMS = options<SymptomResponse>(labels.symptomLabels)
const ONSETS = options<SymptomOnset>(labels.onsetLabels)
const DURATIONS = options<SymptomDuration>(labels.durationLabels)
const BARRIERS = options<BarrierType>(labels.barrierLabels)
const DIFFICULTY = sheet.difficultyScale.map((label, index) => ({
  value: index + 1,
  label: `${index + 1} · ${label}`,
}))

function initialBody({
  completion,
  dosage,
  completedSets,
  existing,
}: {
  completion: Completion
  dosage: Dosage | null | undefined
  completedSets: number
  existing: Feedback | null | undefined
}): FeedbackBody {
  const multiSession = (dosage?.sessions_per_day ?? 1) > 1
  if (existing) {
    return {
      completion,
      sessions_done: multiSession ? (existing.sessions_done ?? 1) : null,
      sets_done: existing.sets_done,
      reps_done: existing.reps_done,
      difficulty: existing.difficulty,
      symptom_response: existing.symptom_response,
      symptom_onset: existing.symptom_onset,
      symptom_duration: existing.symptom_duration,
      barriers: existing.barriers,
      note: existing.note,
    }
  }
  const sets = dosage?.sets ?? 0
  return {
    completion,
    sessions_done: multiSession ? 1 : null,
    sets_done:
      completion === "FULL" ? sets : Math.min(completedSets, Math.max(sets - 1, 0)),
    reps_done: dosage?.reps ?? null,
    difficulty: null,
    symptom_response: null,
    barriers: [],
    note: null,
  }
}

/**
 * The feedback sheet (plan §6.2): difficulty 1–5, symptom response + timing,
 * barrier chips, optional note. A bottom sheet on mobile, a dialog on
 * desktop. Answers are kept as a local draft while the sheet is open, and a
 * Save that can't reach the server is queued for when the patient is back
 * online (plan §5 "Offline patient").
 */
export function FeedbackSheet({
  open,
  onOpenChange,
  planItemId,
  today,
  completion,
  dosage,
  completedSets,
  existing,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
  planItemId: string
  /** The server's patient-local date; drafts are scoped to it. */
  today: string
  completion: Completion
  dosage: Dosage | null | undefined
  completedSets: number
  existing: Feedback | null | undefined
}) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent
        showCloseButton={false}
        className="max-h-[92dvh] overflow-y-auto sm:max-w-lg max-sm:top-auto max-sm:bottom-0 max-sm:left-0 max-sm:max-w-full max-sm:translate-x-0 max-sm:translate-y-0 max-sm:rounded-b-none max-sm:pb-[calc(1rem+env(safe-area-inset-bottom))]"
      >
        <DialogClose
          render={
            <Button
              variant="ghost"
              size="icon"
              className="absolute top-2 right-2"
              aria-label={copy.common.actions.close}
            />
          }
        >
          <XIcon aria-hidden="true" />
        </DialogClose>
        {open && (
          <FeedbackForm
            key={`${planItemId}-${completion}`}
            planItemId={planItemId}
            today={today}
            seed={{ completion, dosage, completedSets, existing }}
            onDone={() => onOpenChange(false)}
          />
        )}
      </DialogContent>
    </Dialog>
  )
}

function FeedbackForm({
  planItemId,
  today,
  seed,
  onDone,
}: {
  planItemId: string
  today: string
  seed: Parameters<typeof initialBody>[0]
  onDone: () => void
}) {
  const queryClient = useQueryClient()
  const storage = useMemo(() => browserStorage(), [])
  // Any same-day draft is restored — answers the patient hadn't saved, or a
  // log already queued offline. The button they just tapped (Done/Partial/
  // Skip) still sets the completion.
  const [restored] = useState(() =>
    storage ? loadDraft(storage, planItemId, today) : null,
  )
  const [body, setBody] = useState<FeedbackBody>(() =>
    restored ? { ...restored.body, completion: seed.completion } : initialBody(seed),
  )
  const [touched, setTouched] = useState(false)
  // A queued log stays queued while it is edited: the edits are sent with it.
  const queued = restored?.pending === true

  // Every change the patient makes is kept on this device until it is saved.
  useEffect(() => {
    if (!storage || !touched) return
    saveDraft(storage, {
      planItemId,
      date: today,
      body,
      pending: queued,
      savedAt: Date.now(),
    })
  }, [storage, touched, queued, planItemId, today, body])

  const update = (patch: Partial<FeedbackBody>) => {
    setTouched(true)
    setBody((current) => ({ ...current, ...patch }))
  }

  const save = useMutation({
    // Always attempt the request: under the default "online" mode TanStack
    // pauses mutations while the browser reports offline, so the request
    // would never fail and the log would never be queued on the device.
    networkMode: "always",
    mutationFn: () =>
      apiPut<"/api/v1/patients/me/feedback/{plan_item_id}">(
        `/api/v1/patients/me/feedback/${planItemId}`,
        body,
      ),
    onSuccess: () => {
      if (storage) clearDraft(storage, planItemId)
      toast.success(sheet.saved)
      void queryClient.invalidateQueries({ queryKey: patientKeys.today })
      void queryClient.invalidateQueries({ queryKey: patientKeys.history })
      onDone()
    },
    onError: (error) => {
      if (isNetworkFailure(error, navigator.onLine) && storage) {
        saveDraft(storage, {
          planItemId,
          date: today,
          body,
          pending: true,
          savedAt: Date.now(),
        })
        toast.info(sheet.savedOffline)
        onDone()
        return
      }
      const code =
        error instanceof ApiError ? error.detailPayload?.code : undefined
      if (code === "plan_paused") {
        if (storage) clearDraft(storage, planItemId)
        toast.error(sheet.errors.paused)
        void queryClient.invalidateQueries({ queryKey: patientKeys.today })
        onDone()
      } else if (code === "plan_superseded") {
        if (storage) clearDraft(storage, planItemId)
        toast.error(sheet.errors.superseded, {
          action: { label: sheet.errors.reload, onClick: () => window.location.reload() },
        })
        onDone()
      } else {
        toast.error(copy.common.errors.generic)
      }
    },
  })

  const skipped = body.completion === "SKIPPED"
  const hadSymptoms = body.symptom_response != null && body.symptom_response !== "NONE"
  const barrierTypes = (body.barriers ?? []).map((barrier) => barrier.type)
  const otherNote =
    (body.barriers ?? []).find((barrier) => barrier.type === "OTHER")?.note ?? ""
  const maxSets = Math.max(seed.dosage?.sets ?? 0, 1) + 2

  return (
    <form
      className="grid gap-5"
      onSubmit={(event) => {
        event.preventDefault()
        save.mutate()
      }}
    >
      <DialogHeader className="pr-10">
        <DialogTitle className="text-display-3">{sheet.title[body.completion]}</DialogTitle>
        <DialogDescription>{sheet.description}</DialogDescription>
      </DialogHeader>

      {restored && (
        <p role="status" className="rounded-lg bg-accent px-3 py-2 text-sm">
          {queued ? sheet.pendingRestored : sheet.draftRestored}
        </p>
      )}

      <ChoiceChips
        label={copy.patientApp.player.finish}
        options={COMPLETIONS}
        value={body.completion}
        onChange={(value) => value && update({ completion: value })}
      />

      {!skipped && (
        <fieldset className="grid gap-3">
          {(seed.dosage?.sessions_per_day ?? 1) > 1 && (
            <Stepper
              label={sheet.sessionsDone}
              value={body.sessions_done ?? 1}
              min={1}
              max={seed.dosage?.sessions_per_day ?? 1}
              onChange={(value) => update({ sessions_done: value })}
            />
          )}
          <Stepper
            label={sheet.setsDone}
            value={body.sets_done ?? 0}
            min={0}
            max={Math.min(maxSets, 20)}
            onChange={(value) => update({ sets_done: value })}
          />
          <Stepper
            label={sheet.repsDone}
            value={body.reps_done ?? 0}
            min={0}
            max={100}
            onChange={(value) => update({ reps_done: value })}
          />
        </fieldset>
      )}

      {!skipped && (
        <div className="grid gap-2">
          <Label>{sheet.difficulty}</Label>
          <ChoiceChips
            label={sheet.difficulty}
            options={DIFFICULTY}
            value={body.difficulty}
            allowDeselect
            onChange={(value) => update({ difficulty: value })}
          />
        </div>
      )}

      <div className="grid gap-2">
        <Label>{sheet.symptoms}</Label>
        <ChoiceChips
          label={sheet.symptoms}
          options={SYMPTOMS}
          value={body.symptom_response}
          allowDeselect
          onChange={(value) => update({ symptom_response: value })}
        />
      </div>

      {hadSymptoms && (
        <>
          <div className="grid gap-2">
            <Label>{sheet.onset}</Label>
            <ChoiceChips
              label={sheet.onset}
              options={ONSETS}
              value={body.symptom_onset}
              allowDeselect
              onChange={(value) => update({ symptom_onset: value })}
            />
          </div>
          <div className="grid gap-2">
            <Label>{sheet.duration}</Label>
            <ChoiceChips
              label={sheet.duration}
              options={DURATIONS}
              value={body.symptom_duration}
              allowDeselect
              onChange={(value) => update({ symptom_duration: value })}
            />
          </div>
        </>
      )}

      <div className="grid gap-2">
        <Label>{sheet.barriers}</Label>
        <ToggleChips
          label={sheet.barriers}
          options={BARRIERS}
          values={barrierTypes}
          onChange={(types) =>
            update({
              barriers: types.map((type) => ({
                type,
                note: type === "OTHER" ? otherNote || null : null,
              })),
            })
          }
        />
        {barrierTypes.includes("OTHER") && (
          <Input
            aria-label={sheet.barrierNote}
            placeholder={sheet.barrierNote}
            maxLength={500}
            value={otherNote}
            onChange={(event) =>
              update({
                barriers: (body.barriers ?? []).map((barrier) =>
                  barrier.type === "OTHER"
                    ? { ...barrier, note: event.target.value || null }
                    : barrier,
                ),
              })
            }
          />
        )}
      </div>

      <div className="grid gap-2">
        <Label htmlFor="feedback-note">{sheet.note}</Label>
        <Textarea
          id="feedback-note"
          maxLength={2000}
          value={body.note ?? ""}
          onChange={(event) => update({ note: event.target.value || null })}
        />
      </div>

      <Button type="submit" size="lg" disabled={save.isPending}>
        {save.isPending ? sheet.submitting : sheet.submit}
      </Button>
    </form>
  )
}

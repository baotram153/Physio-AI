"use client"

import { useMemo, useState } from "react"
import { toast } from "sonner"

import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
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
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { apiPost, apiPut, ApiError } from "@/lib/api-client/client"
import type { components } from "@/lib/api-client/schema"
import { copy } from "@/lib/copy"
import { missingFieldLabel } from "@/lib/missing-fields"

export type AssessmentDetail = components["schemas"]["AssessmentDetail"]
export type PathwayPublic = components["schemas"]["PathwayPublic"]

type SoapField = {
  content: string
  source?: string
  confidence?: number
  needsManualInput?: boolean
  notAvailable?: boolean
}

type RestrictionRow = { kind: string; detail: string }

const SOAP_KEYS = ["subjective", "objective", "assessment", "plan"] as const
type SoapKey = (typeof SOAP_KEYS)[number]

const SOAP_TITLES: Record<SoapKey, string> = {
  subjective: copy.assessments.editor.soap.subjective,
  objective: copy.assessments.editor.soap.objective,
  assessment: copy.assessments.editor.soap.assessment,
  plan: copy.assessments.editor.soap.plan,
}

function readField(raw: object | undefined): SoapField {
  const field = (raw ?? {}) as SoapField
  return {
    content: typeof field.content === "string" ? field.content : "",
    source: field.source,
    confidence: field.confidence,
    needsManualInput: field.needsManualInput,
    notAvailable: field.notAvailable,
  }
}

function readFields(assessment: AssessmentDetail): Record<SoapKey, SoapField> {
  return Object.fromEntries(
    SOAP_KEYS.map((key) => [key, readField(assessment[key] as object)]),
  ) as Record<SoapKey, SoapField>
}

/**
 * The SOAP editor (plan §6.2): four panels; AI-extracted fields show a
 * confidence chip and the subtle blue AI tag; missing / low-confidence
 * fields are highlighted amber for manual entry. Pathway/stage selectors
 * + restriction list. The Verify action gates the audio purge.
 */
export function SoapEditor({
  assessment,
  pathways,
  onVerified,
}: {
  assessment: AssessmentDetail
  pathways: PathwayPublic[]
  onVerified: () => void
}) {
  const queryClient = useQueryClient()
  const verified = assessment.status === "VERIFIED"

  const initial = useMemo(() => readFields(assessment), [assessment])

  const [fields, setFields] = useState(initial)
  const [pathwayId, setPathwayId] = useState(
    assessment.pathway_id ? String(assessment.pathway_id) : "",
  )
  const [stageId, setStageId] = useState(
    assessment.stage_id ? String(assessment.stage_id) : "",
  )
  const [restrictions, setRestrictions] = useState<RestrictionRow[]>(
    (assessment.restrictions as RestrictionRow[]).map((row) => ({
      kind: row.kind,
      detail: row.detail ?? "",
    })),
  )
  const [dirty, setDirty] = useState(false)

  const stages = useMemo(() => {
    if (pathwayId === "") return []
    const pathway = pathways.find((p) => p.id === pathwayId)
    return pathway ? pathway.stages : []
  }, [pathwayId, pathways])

  const save = useMutation({
    mutationFn: async () => {
      const payload: Record<string, unknown> = {}
      for (const key of SOAP_KEYS) {
        const before = initial[key]
        const after = fields[key]
        if (
          before.content !== after.content ||
          before.notAvailable !== after.notAvailable
        ) {
          payload[key] = {
            content: after.notAvailable ? "" : after.content,
            not_available: after.notAvailable,
          }
        }
      }
      if (pathwayId !== (assessment.pathway_id ? String(assessment.pathway_id) : "")) {
        payload.pathway_id = pathwayId === "" ? null : pathwayId
      }
      if (stageId !== (assessment.stage_id ? String(assessment.stage_id) : "")) {
        payload.stage_id = stageId === "" ? null : stageId
      }
      payload.restrictions = restrictions
        .filter((row) => row.kind.trim().length > 0)
        .map((row) => ({ kind: row.kind.trim(), detail: row.detail || null }))
      return apiPut<"/api/v1/assessments/{assessment_id}">(
        `/api/v1/assessments/${assessment.id}`,
        payload as components["schemas"]["AssessmentUpdateRequest"],
      )
    },
    onSuccess: (updated) => {
      // Resync from the server: saved fields become `manual` and lose their
      // AI confidence / needs-manual-input chips.
      setFields(readFields(updated))
      setDirty(false)
      queryClient.setQueryData(["assessment", assessment.id], updated)
      void queryClient.invalidateQueries({ queryKey: ["assessment", assessment.id] })
    },
    onError: (error) => {
      if (!(error instanceof ApiError && error.status === 401)) {
        toast.error(copy.common.errors.generic)
      }
    },
  })

  const verify = useMutation({
    // Unsaved edits are saved first — verifying remounts the editor from the
    // server copy, which would otherwise discard them.
    mutationFn: async () => {
      if (dirty) await save.mutateAsync()
      return apiPost<"/api/v1/assessments/{assessment_id}/verify">(
        `/api/v1/assessments/${assessment.id}/verify`,
        undefined,
      )
    },
    onSuccess: () => {
      toast.success(
        assessment.transcript?.has_audio
          ? copy.assessments.verify.done
          : copy.assessments.verify.doneNoAudio,
      )
      void queryClient.invalidateQueries({ queryKey: ["assessment", assessment.id] })
      onVerified()
    },
    onError: (error) => {
      if (!(error instanceof ApiError && error.status === 401)) {
        toast.error(copy.common.errors.generic)
      }
    },
  })

  function updateField(key: SoapKey, patch: Partial<SoapField>) {
    setFields((current) => ({ ...current, [key]: { ...current[key], ...patch } }))
    setDirty(true)
  }

  return (
    <div className="grid gap-4">
      {assessment.missing_fields.length > 0 && (
        <Card className="border-warning/40">
          <CardHeader>
            <CardTitle className="text-display-3 text-warning">
              {copy.assessments.editor.missingBanner.title}
            </CardTitle>
            <CardDescription>
              {copy.assessments.editor.missingBanner.hint}
            </CardDescription>
          </CardHeader>
          <CardContent>
            <ul className="flex flex-wrap gap-1.5">
              {assessment.missing_fields.map((field) => (
                <li key={field}>
                  <Badge variant="outline" className="text-warning">
                    {missingFieldLabel(field)}
                  </Badge>
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>
      )}

      <div className="grid gap-4 md:grid-cols-2">
        {SOAP_KEYS.map((key) => {
          const field = fields[key]
          const isAi = field.source === "ai" && field.content !== ""
          const needsInput = Boolean(field.needsManualInput) && !field.notAvailable
          return (
            <Card
              key={key}
              className={needsInput ? "border-warning/50" : undefined}
            >
              <CardHeader>
                <div className="flex flex-wrap items-center gap-2">
                  <CardTitle className="text-display-3">
                    {SOAP_TITLES[key]}
                  </CardTitle>
                  {isAi && (
                    <span className="flex items-center gap-1.5">
                      <Badge className="bg-primary/10 text-primary">
                        {copy.assessments.editor.soap.aiTag}
                      </Badge>
                      {typeof field.confidence === "number" && (
                        <Badge variant="outline" className="text-xs">
                          {Math.round(field.confidence * 100)}%{" "}
                          {copy.assessments.editor.soap.confidence}
                        </Badge>
                      )}
                    </span>
                  )}
                  {needsInput && (
                    <Badge variant="outline" className="text-warning">
                      {copy.assessments.editor.soap.needsManualInput}
                    </Badge>
                  )}
                  {field.notAvailable && (
                    <Badge variant="outline">
                      {copy.assessments.editor.soap.notAvailable}
                    </Badge>
                  )}
                </div>
              </CardHeader>
              <CardContent className="grid gap-2">
                <div className="grid">
                  <Textarea
                    rows={4}
                    value={field.notAvailable ? "" : field.content}
                    disabled={field.notAvailable}
                    placeholder={copy.assessments.editor.soap.placeholder}
                    aria-label={SOAP_TITLES[key]}
                    onChange={(event) =>
                      updateField(key, { content: event.target.value })
                    }
                    className={
                      isAi ? "border-l-2 border-l-primary/50" : undefined
                    }
                  />
                </div>
                <label className="flex items-center gap-2 text-sm text-text-secondary">
                  <input
                    type="checkbox"
                    checked={field.notAvailable}
                    onChange={(event) =>
                      updateField(key, { notAvailable: event.target.checked })
                    }
                    className="size-4 accent-[#1d4ed8]"
                  />
                  {copy.assessments.editor.soap.markNotAvailable}
                </label>
              </CardContent>
            </Card>
          )
        })}
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="text-display-3">
            {copy.assessments.editor.restrictions.title}
          </CardTitle>
          <CardDescription>
            {copy.assessments.editor.restrictions.hint}
          </CardDescription>
        </CardHeader>
        <CardContent className="grid gap-2">
          {restrictions.length === 0 && (
            <p className="text-sm text-text-secondary">
              {copy.assessments.editor.restrictions.none}
            </p>
          )}
          {restrictions.map((row, index) => (
            <div key={index} className="flex flex-wrap items-end gap-2">
              <div className="grid gap-1">
                <Label htmlFor={`restriction-kind-${index}`}>
                  {copy.assessments.editor.restrictions.kind}
                </Label>
                <Input
                  id={`restriction-kind-${index}`}
                  value={row.kind}
                  onChange={(event) => {
                    const next = [...restrictions]
                    next[index] = { ...row, kind: event.target.value }
                    setRestrictions(next)
                    setDirty(true)
                  }}
                  className="w-56"
                />
              </div>
              <div className="grid flex-1 gap-1">
                <Label htmlFor={`restriction-detail-${index}`}>
                  {copy.assessments.editor.restrictions.detail}
                </Label>
                <Input
                  id={`restriction-detail-${index}`}
                  value={row.detail}
                  onChange={(event) => {
                    const next = [...restrictions]
                    next[index] = { ...row, detail: event.target.value }
                    setRestrictions(next)
                    setDirty(true)
                  }}
                />
              </div>
              <Button
                type="button"
                variant="ghost"
                onClick={() => {
                  setRestrictions(restrictions.filter((_, i) => i !== index))
                  setDirty(true)
                }}
              >
                {copy.assessments.editor.restrictions.remove}
              </Button>
            </div>
          ))}
          <Button
            type="button"
            variant="outline"
            className="justify-self-start"
            onClick={() => {
              setRestrictions([...restrictions, { kind: "", detail: "" }])
              setDirty(true)
            }}
          >
            {copy.assessments.editor.restrictions.add}
          </Button>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-display-3">
            {copy.assessments.editor.pathway}
          </CardTitle>
        </CardHeader>
        <CardContent className="grid gap-3 sm:grid-cols-2">
          <div className="grid gap-1">
            <Label htmlFor="pathway-select">
              {copy.assessments.editor.pathway}
            </Label>
            <select
              id="pathway-select"
              value={pathwayId}
              onChange={(event) => {
                setPathwayId(event.target.value)
                setStageId("")
                setDirty(true)
              }}
              className="h-9 rounded-lg border border-input bg-card px-3 text-sm"
            >
              <option value="">{copy.assessments.editor.selectPathway}</option>
              {pathways.map((pathway) => (
                <option key={pathway.id} value={pathway.id}>
                  {pathway.name}
                </option>
              ))}
            </select>
          </div>
          <div className="grid gap-1">
            <Label htmlFor="stage-select">{copy.assessments.editor.stage}</Label>
            <select
              id="stage-select"
              value={stageId}
              disabled={pathwayId === ""}
              onChange={(event) => {
                setStageId(event.target.value)
                setDirty(true)
              }}
              className="h-9 rounded-lg border border-input bg-card px-3 text-sm disabled:opacity-50"
            >
              <option value="">{copy.assessments.editor.selectStage}</option>
              {stages.map((stage) => (
                <option key={stage.id} value={stage.id}>
                  {stage.name}
                </option>
              ))}
            </select>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-display-3">
            {copy.assessments.editor.transcript.title}
          </CardTitle>
        </CardHeader>
        <CardContent className="grid gap-2">
          <p className="text-sm text-text-secondary">
            {assessment.transcript?.text ??
              copy.assessments.editor.transcript.empty}
          </p>
          <p className="text-xs text-muted-foreground">
            {assessment.transcript?.has_audio
              ? copy.assessments.editor.transcript.hasAudio
              : assessment.transcript?.source === "PASTE"
                ? copy.assessments.editor.transcript.pasted
                : copy.assessments.editor.transcript.audioPurged}
          </p>
        </CardContent>
      </Card>

      <div className="flex flex-wrap items-center gap-2">
        <Button
          variant="outline"
          onClick={() => save.mutate()}
          disabled={!dirty || save.isPending}
        >
          {save.isPending ? copy.plans.review.saving : copy.common.actions.save}
        </Button>
        {assessment.status === "AWAITING_VERIFICATION" ? (
          <Dialog>
            <DialogTrigger
              render={
                <Button>{copy.assessments.verify.action}</Button>
              }
            />
            <DialogContent>
              <DialogHeader>
                <DialogTitle>{copy.assessments.verify.confirmTitle}</DialogTitle>
                <DialogDescription>
                  {assessment.transcript?.has_audio
                    ? copy.assessments.verify.confirmBody
                    : copy.assessments.verify.confirmBodyNoAudio}
                </DialogDescription>
              </DialogHeader>
              <DialogFooter>
                <DialogClose render={<Button variant="outline" />}>
                  {copy.common.actions.cancel}
                </DialogClose>
                <Button
                  onClick={() => verify.mutate()}
                  disabled={verify.isPending}
                >
                  {copy.assessments.verify.confirmOk}
                </Button>
              </DialogFooter>
            </DialogContent>
          </Dialog>
        ) : (
          <span aria-live="polite">
            {verified ? (
              <Badge variant="outline" className="text-success">
                {copy.assessments.statuses.VERIFIED}
              </Badge>
            ) : (
              <span className="text-sm text-text-secondary">
                {copy.assessments.verify.blocked}
              </span>
            )}
          </span>
        )}
      </div>
    </div>
  )
}

"use client"

import { useCallback, useEffect, useRef, useState } from "react"
import { toast } from "sonner"

import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import { Textarea } from "@/components/ui/textarea"
import { apiPost, apiPostForm, ApiError } from "@/lib/api-client/client"
import type { components } from "@/lib/api-client/schema"
import { copy } from "@/lib/copy"

const MAX_AUDIO_BYTES = 25 * 1024 * 1024

type AudioUploadResult = components["schemas"]["AudioUploadResponse"]

function formatElapsed(seconds: number): string {
  const m = Math.floor(seconds / 60)
  const s = seconds % 60
  return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`
}

/**
 * Assessment capture surface (plan §6.2): live waveform recorder
 * (AnalyserNode, blue-on-cream), drag-and-drop upload, or pasted transcript.
 * Audio never leaves the server unverified — it is deleted once the
 * clinician verifies the assessment.
 */
export function AssessmentCapture({
  patientId,
  onCreated,
}: {
  patientId: string
  onCreated: (assessmentId: string) => void
}) {
  const [recording, setRecording] = useState(false)
  const [paused, setPaused] = useState(false)
  const [elapsed, setElapsed] = useState(0)
  const [permissionError, setPermissionError] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [pasteText, setPasteText] = useState("")
  const [file, setFile] = useState<File | null>(null)
  const [dragOver, setDragOver] = useState(false)

  const mediaRecorder = useRef<MediaRecorder | null>(null)
  const chunks = useRef<Blob[]>([])
  const canvasRef = useRef<HTMLCanvasElement | null>(null)
  const rafId = useRef<number | null>(null)
  const timerId = useRef<ReturnType<typeof setInterval> | null>(null)
  const streamRef = useRef<MediaStream | null>(null)

  const stopCanvas = useCallback(() => {
    if (rafId.current !== null) {
      cancelAnimationFrame(rafId.current)
      rafId.current = null
    }
  }, [])

  const teardown = useCallback(() => {
    stopCanvas()
    if (timerId.current !== null) {
      clearInterval(timerId.current)
      timerId.current = null
    }
    streamRef.current?.getTracks().forEach((track) => track.stop())
    streamRef.current = null
    mediaRecorder.current = null
  }, [stopCanvas])

  useEffect(() => teardown, [teardown])

  const drawWaveform = useCallback((analyser: AnalyserNode, ctx: CanvasRenderingContext2D) => {
    const data = new Uint8Array(analyser.frequencyBinCount)
    const render = () => {
      analyser.getByteTimeDomainData(data)
      const canvas = canvasRef.current
      if (canvas === null) return
      const { width, height } = canvas
      ctx.clearRect(0, 0, width, height)
      ctx.lineWidth = 2
      ctx.strokeStyle = "#1D4ED8"
      ctx.beginPath()
      const slice = width / data.length
      for (let i = 0; i < data.length; i += 1) {
        const v = data[i] / 128
        const y = (v * height) / 2
        if (i === 0) ctx.moveTo(0, y)
        else ctx.lineTo(i * slice, y)
      }
      ctx.stroke()
      rafId.current = requestAnimationFrame(render)
    }
    render()
  }, [])

  async function startRecording() {
    setPermissionError(false)
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      streamRef.current = stream
      const audioCtx = new AudioContext()
      const source = audioCtx.createMediaStreamSource(stream)
      const analyser = audioCtx.createAnalyser()
      analyser.fftSize = 1024
      source.connect(analyser)

      const mimeType = MediaRecorder.isTypeSupported("audio/webm")
        ? "audio/webm"
        : undefined
      const recorder = mimeType
        ? new MediaRecorder(stream, { mimeType })
        : new MediaRecorder(stream)
      mediaRecorder.current = recorder
      chunks.current = []
      recorder.ondataavailable = (event) => {
        if (event.data.size > 0) chunks.current.push(event.data)
      }
      recorder.onstop = () => {
        audioCtx.close().catch(() => undefined)
      }
      recorder.start(500)

      const canvas = canvasRef.current
      const ctx = canvas?.getContext("2d")
      if (canvas != null && ctx != null) {
        const resize = () => {
          canvas.width = canvas.clientWidth * window.devicePixelRatio
          canvas.height = canvas.clientHeight * window.devicePixelRatio
        }
        resize()
        window.addEventListener("resize", resize)
        drawWaveform(analyser, ctx)
      }

      setRecording(true)
      setPaused(false)
      setElapsed(0)
      timerId.current = setInterval(() => setElapsed((s) => s + 1), 1000)
    } catch {
      setPermissionError(true)
    }
  }

  function togglePause() {
    const recorder = mediaRecorder.current
    if (recorder === null) return
    if (paused) {
      recorder.resume()
      timerId.current = setInterval(() => setElapsed((s) => s + 1), 1000)
      setPaused(false)
    } else {
      recorder.pause()
      if (timerId.current !== null) clearInterval(timerId.current)
      setPaused(true)
    }
  }

  async function stopRecording() {
    const recorder = mediaRecorder.current
    if (recorder === null) return
    const finished = new Promise<void>((resolve) => {
      recorder.onstop = () => resolve()
    })
    recorder.stop()
    await finished
    teardown()
    setRecording(false)
    setPaused(false)

    const blob = new Blob(chunks.current, {
      type: recorder.mimeType || "audio/webm",
    })
    chunks.current = []
    if (blob.size === 0) return
    await uploadBlob(blob, "recording")
  }

  async function uploadBlob(blob: Blob, source: "recording" | "upload") {
    setSubmitting(true)
    try {
      const form = new FormData()
      const name = source === "recording" ? "consultation.webm" : "upload"
      form.append("file", blob, name)
      form.append("purpose", "assessment")
      form.append("source", source)
      form.append("patient_id", patientId)
      const result = await apiPostForm<AudioUploadResult>(
        "/api/v1/audio",
        form,
      )
      // The schema allows a null id (prompt uploads have no assessment);
      // purpose=assessment always sets it, but don't navigate on a bad reply.
      if (result.assessment_id == null) {
        toast.error(copy.common.errors.generic)
        return
      }
      onCreated(result.assessment_id)
    } catch (error) {
      if (error instanceof ApiError && error.status === 413) {
        toast.error(copy.assessments.capture.upload.tooLarge)
      } else if (error instanceof ApiError && error.status === 415) {
        toast.error(copy.assessments.capture.upload.wrongType)
      } else if (!(error instanceof ApiError && error.status === 401)) {
        toast.error(copy.common.errors.generic)
      }
    } finally {
      setSubmitting(false)
    }
  }

  function pickFile(next: File | null) {
    if (next === null) return
    if (!next.type.startsWith("audio/")) {
      toast.error(copy.assessments.capture.upload.wrongType)
      return
    }
    if (next.size > MAX_AUDIO_BYTES) {
      toast.error(copy.assessments.capture.upload.tooLarge)
      return
    }
    setFile(next)
  }

  async function submitUpload() {
    if (file === null) return
    await uploadBlob(file, "upload")
  }

  async function submitPaste() {
    if (!pasteText.trim()) return
    setSubmitting(true)
    try {
      const result = await apiPost<"/api/v1/assessments">("/api/v1/assessments", {
        patient_id: patientId,
        text: pasteText,
      })
      onCreated(result.assessment_id)
    } catch (error) {
      if (!(error instanceof ApiError && error.status === 401)) {
        toast.error(copy.common.errors.generic)
      }
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="grid gap-4">
      <Card>
        <CardContent className="grid gap-4 pt-6">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <h2 className="text-display-3">
                {recording
                  ? copy.assessments.capture.record.recording
                  : copy.assessments.capture.title}
              </h2>
              {recording && (
                <Badge variant="destructive" aria-live="polite">
                  {formatElapsed(elapsed)}
                </Badge>
              )}
            </div>
            {recording ? (
              <div className="flex gap-2">
                <Button
                  type="button"
                  variant="outline"
                  onClick={togglePause}
                  disabled={submitting}
                >
                  {paused
                    ? copy.assessments.capture.record.resume
                    : copy.assessments.capture.record.pause}
                </Button>
                <Button
                  type="button"
                  variant="destructive"
                  onClick={stopRecording}
                  disabled={submitting}
                >
                  {copy.assessments.capture.record.stop}
                </Button>
              </div>
            ) : (
              <Button type="button" onClick={startRecording} disabled={submitting}>
                {copy.assessments.capture.record.start}
              </Button>
            )}
          </div>

          <canvas
            ref={canvasRef}
            aria-hidden="true"
            className="h-24 w-full rounded-lg border border-border bg-card"
          />
          <p className="text-sm text-text-secondary">
            {copy.assessments.capture.record.hint}
          </p>
          {permissionError && (
            <p className="text-sm text-destructive">
              {copy.assessments.capture.record.permissionDenied}
            </p>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardContent className="grid gap-3 pt-6">
          <h2 className="text-display-3">{copy.assessments.capture.upload.title}</h2>
          <div
            role="button"
            tabIndex={0}
            aria-label={copy.assessments.capture.upload.button}
            onKeyDown={(event) => {
              if (event.key === "Enter" || event.key === " ") {
                document.getElementById("assessment-audio-input")?.click()
              }
            }}
            onClick={() =>
              document.getElementById("assessment-audio-input")?.click()
            }
            onDragOver={(event) => {
              event.preventDefault()
              setDragOver(true)
            }}
            onDragLeave={() => setDragOver(false)}
            onDrop={(event) => {
              event.preventDefault()
              setDragOver(false)
              pickFile(event.dataTransfer.files.item(0))
            }}
            className={`flex min-h-24 cursor-pointer flex-col items-center justify-center gap-1 rounded-lg border border-dashed px-4 py-6 text-center text-sm transition-colors ${
              dragOver ? "border-primary bg-accent" : "border-border"
            }`}
          >
            <span className="font-medium">
              {file ? file.name : copy.assessments.capture.upload.button}
            </span>
            <span className="text-muted-foreground">
              {file
                ? `${(file.size / (1024 * 1024)).toFixed(1)} MB`
                : copy.assessments.capture.upload.hint}
            </span>
          </div>
          <input
            id="assessment-audio-input"
            type="file"
            accept="audio/*"
            className="sr-only"
            onChange={(event) => pickFile(event.target.files?.item(0) ?? null)}
          />
          <Button
            type="button"
            variant="outline"
            disabled={file === null || submitting}
            onClick={submitUpload}
            className="justify-self-start"
          >
            {submitting
              ? copy.assessments.capture.submitting
              : copy.assessments.capture.upload.title}
          </Button>
        </CardContent>
      </Card>

      <Card>
        <CardContent className="grid gap-3 pt-6">
          <h2 className="text-display-3">{copy.assessments.capture.paste.title}</h2>
          <Textarea
            rows={6}
            value={pasteText}
            onChange={(event) => setPasteText(event.target.value)}
            placeholder={copy.assessments.capture.paste.hint}
            aria-label={copy.assessments.capture.paste.title}
          />
          <Button
            type="button"
            variant="outline"
            className="justify-self-start"
            disabled={!pasteText.trim() || submitting}
            onClick={submitPaste}
          >
            {copy.assessments.capture.paste.button}
          </Button>
        </CardContent>
      </Card>
    </div>
  )
}

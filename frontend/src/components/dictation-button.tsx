"use client"

import { useCallback, useEffect, useRef, useState } from "react"
import { toast } from "sonner"

import { Button } from "@/components/ui/button"
import { apiPostForm, ApiError } from "@/lib/api-client/client"
import type { components } from "@/lib/api-client/schema"
import { useJob } from "@/lib/jobs"
import { copy } from "@/lib/copy"

type UploadResult = components["schemas"]["AudioUploadResponse"]

/**
 * The Request-changes mic button (plan §6.2): records a short instruction,
 * uploads it with `purpose=prompt`, and fills the prompt box with the
 * transcribed text via the job result — the same STT pipeline, no second
 * config.
 */
export function DictationButton({
  onTranscribed,
}: {
  onTranscribed: (text: string) => void
}) {
  const [recording, setRecording] = useState(false)
  const [jobId, setJobId] = useState<string | null>(null)
  const recorder = useRef<MediaRecorder | null>(null)
  const chunks = useRef<Blob[]>([])
  const streamRef = useRef<MediaStream | null>(null)
  const job = useJob(jobId)

  const teardown = useCallback(() => {
    streamRef.current?.getTracks().forEach((track) => track.stop())
    streamRef.current = null
    recorder.current = null
  }, [])

  useEffect(() => teardown, [teardown])

  // Feed the transcribed text back into the prompt box once.
  const text = job.data?.result?.text
  useEffect(() => {
    if (job.data?.status === "SUCCEEDED" && typeof text === "string" && text) {
      onTranscribed(text)
      setJobId(null)
    }
  }, [job.data?.status, text, onTranscribed])

  useEffect(() => {
    if (
      job.data?.status === "FAILED" &&
      jobId !== null &&
      job.data.id === jobId
    ) {
      toast.error(copy.plans.review.requestChanges.dictationFailed)
      setJobId(null)
    }
  }, [job.data?.status, job.data?.id, jobId])

  async function start() {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      streamRef.current = stream
      const mimeType = MediaRecorder.isTypeSupported("audio/webm")
        ? "audio/webm"
        : undefined
      const mr = mimeType
        ? new MediaRecorder(stream, { mimeType })
        : new MediaRecorder(stream)
      recorder.current = mr
      chunks.current = []
      mr.ondataavailable = (event) => {
        if (event.data.size > 0) chunks.current.push(event.data)
      }
      mr.start(500)
      setRecording(true)
    } catch {
      toast.error(copy.assessments.capture.record.permissionDenied)
    }
  }

  async function stop() {
    const mr = recorder.current
    if (mr === null) return
    const finished = new Promise<void>((resolve) => {
      mr.onstop = () => resolve()
    })
    mr.stop()
    await finished
    teardown()
    setRecording(false)

    const blob = new Blob(chunks.current, { type: mr.mimeType || "audio/webm" })
    chunks.current = []
    if (blob.size === 0) return
    const form = new FormData()
    form.append("file", blob, "prompt.webm")
    form.append("purpose", "prompt")
    form.append("source", "recording")
    try {
      const result = await apiPostForm<UploadResult>("/api/v1/audio", form)
      setJobId(result.job_id)
    } catch (error) {
      if (!(error instanceof ApiError && error.status === 401)) {
        toast.error(copy.common.errors.generic)
      }
    }
  }

  return (
    <Button
      type="button"
      variant="outline"
      size="icon"
      aria-label={
        recording
          ? copy.plans.review.requestChanges.listening
          : copy.plans.review.requestChanges.mic
      }
      onClick={() => (recording ? stop() : start())}
      disabled={job.isLoading}
    >
      {recording ? "●" : "🎙"}
    </Button>
  )
}

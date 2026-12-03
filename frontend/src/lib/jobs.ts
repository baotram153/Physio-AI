"use client"

import { useQuery } from "@tanstack/react-query"

import { apiGet } from "@/lib/api-client/client"
import type { components } from "@/lib/api-client/schema"

export type JobStatus = components["schemas"]["JobStatusResponse"]

/**
 * Job polling (plan §4): 2s interval, backoff to 10s, stops on the terminal
 * states. Queue internals are never exposed — only the JobRecord payload.
 */
export function useJob(jobId: string | null) {
  return useQuery({
    queryKey: ["job", jobId],
    queryFn: () =>
      apiGet<"/api/v1/jobs/{job_id}">(`/api/v1/jobs/${jobId as string}`),
    enabled: jobId !== null,
    refetchInterval: (query) => {
      const status = query.state.data?.status
      if (status === "SUCCEEDED" || status === "FAILED") {
        return false
      }
      // Backoff to 10s after ~40s of polling.
      return query.state.dataUpdateCount > 20 ? 10_000 : 2_000
    },
  })
}

export function jobIsTerminal(job: JobStatus | undefined): boolean {
  return job?.status === "SUCCEEDED" || job?.status === "FAILED"
}

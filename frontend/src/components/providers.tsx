"use client"

import {
  MutationCache,
  QueryCache,
  QueryClient,
  QueryClientProvider,
} from "@tanstack/react-query"
import { useState } from "react"

import { ApiError } from "@/lib/api-client/client"
import { routeGroupForPath } from "@/lib/auth"

/** Session expired (plan §5): back to /login, preserving the return path. A
 * hard navigation also drops every cached response of the old session. */
function redirectOnUnauthorized(error: unknown) {
  if (!(error instanceof ApiError) || error.status !== 401) return
  const { pathname, search } = window.location
  // Only the signed-in portals; public pages handle their own errors.
  if (routeGroupForPath(pathname) === null) return
  window.location.assign(`/login?next=${encodeURIComponent(pathname + search)}`)
}

/** Client errors (4xx) will not change on retry; network/5xx errors may. */
function retryOnce(failureCount: number, error: unknown): boolean {
  if (error instanceof ApiError && error.status < 500) return false
  return failureCount < 1
}

/**
 * App-wide client providers. TanStack Query is the data layer for the
 * portal route groups (plan §1): one QueryClient per browser session,
 * mutations not retried (handled explicitly per-flow), and a single
 * 401-redirect policy living in the query/mutation cache error handlers.
 */
export function Providers({ children }: { children: React.ReactNode }) {
  const [queryClient] = useState(
    () =>
      new QueryClient({
        queryCache: new QueryCache({ onError: redirectOnUnauthorized }),
        mutationCache: new MutationCache({ onError: redirectOnUnauthorized }),
        defaultOptions: {
          queries: {
            staleTime: 15_000,
            retry: retryOnce,
            refetchOnWindowFocus: false,
          },
          mutations: {
            retry: false,
          },
        },
      }),
  )
  return (
    <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
  )
}

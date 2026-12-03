import { apiGet, ApiError } from "@/lib/api-client/client"

/**
 * TanStack Query keys + fetchers for the patient app (plan §6.2), shared so
 * every page reads (and invalidates) the same cache entries.
 */
export const patientKeys = {
  onboarding: ["patient", "onboarding"] as const,
  today: ["patient", "today"] as const,
  plan: ["patient", "plan"] as const,
  history: ["patient", "history"] as const,
  consent: ["patient", "consent"] as const,
  me: ["patient", "me"] as const,
}

export const fetchOnboarding = () =>
  apiGet<"/api/v1/patients/me/onboarding">("/api/v1/patients/me/onboarding")

export const fetchToday = () =>
  apiGet<"/api/v1/patients/me/today">("/api/v1/patients/me/today")

export const fetchPlan = () =>
  apiGet<"/api/v1/patients/me/plan">("/api/v1/patients/me/plan")

export const fetchHistory = () =>
  apiGet<"/api/v1/patients/me/feedback">("/api/v1/patients/me/feedback")

export const fetchMe = () => apiGet<"/api/v1/auth/me">("/api/v1/auth/me")

/** The latest consent record, or null when none exists (the API's 404). */
export async function fetchConsent() {
  try {
    return await apiGet<"/api/v1/consent/latest">("/api/v1/consent/latest")
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) return null
    throw error
  }
}

import { copy } from "@/lib/copy"

/**
 * Human-readable labels for the clarification / required-information tokens
 * the API returns. The backend writes several shapes (see
 * backend/app/services/required_info.py and the SOAP extraction prompt):
 *
 * - `soap.objective`, or the bare `objective`      → "Objective"
 * - `objective.goniometry` (field.reason)          → "Objective: goniometry"
 * - `assessment.pathway` / `.stage` / `.verified`  → "Pathway", …
 * - `patient.goals`, or the bare onboarding step   → "Goals"
 *
 * Anything else is humanized rather than shown raw.
 */

const SOAP_LABELS: Record<string, string> = copy.assessments.editor.soap

const PATIENT_STEP_LABELS: Record<string, string> = {
  profile: copy.patients.record.missingFields.profile,
  history: copy.patients.record.missingFields.history,
  goals: copy.patients.record.missingFields.goals,
  experience: copy.patients.record.missingFields.experience,
}

const ASSESSMENT_LABELS: Record<string, string> = copy.requiredInfo

const SOAP_KEYS = new Set(["subjective", "objective", "assessment", "plan"])

function humanize(text: string): string {
  const spaced = text.replace(/[._-]+/g, " ").trim()
  return spaced.charAt(0).toUpperCase() + spaced.slice(1)
}

export function missingFieldLabel(token: string): string {
  const [head, ...rest] = token.split(".")
  const tail = rest.join(".")

  if (head === "soap" && SOAP_KEYS.has(tail)) return SOAP_LABELS[tail]
  if (head === "patient" && tail in PATIENT_STEP_LABELS) {
    return PATIENT_STEP_LABELS[tail]
  }
  if (head === "assessment" && tail in ASSESSMENT_LABELS) {
    return ASSESSMENT_LABELS[tail]
  }
  if (SOAP_KEYS.has(head)) {
    return tail === ""
      ? SOAP_LABELS[head]
      : `${SOAP_LABELS[head]}: ${humanize(tail).toLowerCase()}`
  }
  if (rest.length === 0 && head in PATIENT_STEP_LABELS) {
    return PATIENT_STEP_LABELS[head]
  }
  return humanize(token)
}

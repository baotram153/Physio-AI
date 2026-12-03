import { describe, expect, it } from "vitest"

import { missingFieldLabel } from "./missing-fields"

describe("missingFieldLabel", () => {
  it("labels SOAP fields in every token shape", () => {
    expect(missingFieldLabel("objective")).toBe("Objective")
    expect(missingFieldLabel("soap.subjective")).toBe("Subjective")
    expect(missingFieldLabel("objective.goniometry")).toBe("Objective: goniometry")
    expect(missingFieldLabel("objective.special_tests")).toBe(
      "Objective: special tests",
    )
  })

  it("labels the required-information gate tokens", () => {
    expect(missingFieldLabel("assessment.verified")).toBe("A verified assessment")
    expect(missingFieldLabel("assessment.pathway")).toBe("Pathway")
    expect(missingFieldLabel("assessment.restrictions")).toBe("Restrictions")
    expect(missingFieldLabel("patient.goals")).toBe("Goals")
  })

  it("labels bare onboarding steps (Patient.missing_fields)", () => {
    expect(missingFieldLabel("history")).toBe("Medical history & limitations")
    expect(missingFieldLabel("experience")).toBe("Exercise experience")
  })

  it("humanizes unknown tokens instead of showing them raw", () => {
    expect(missingFieldLabel("extraction-gap")).toBe("Extraction gap")
    expect(missingFieldLabel("imaging.mri_report")).toBe("Imaging mri report")
  })
})

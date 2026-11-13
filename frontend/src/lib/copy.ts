/**
 * Centralized UI copy dictionary (plan §4: "All UI copy centralized in
 * src/lib/copy.ts so i18n can be layered later without refactor").
 *
 * Phase 1 is English-only; every user-facing string lives here.
 */
export const copy = {
  appName: "Physio-AI",
  tagline:
    "Clinician-supervised physiotherapy exercise prescription, powered by AI.",
  common: {
    actions: {
      save: "Save",
      cancel: "Cancel",
      retry: "Retry",
      back: "Back",
      continue: "Continue",
      confirm: "Confirm",
      close: "Close",
      approve: "Approve",
      edit: "Edit",
    },
    errors: {
      generic: "Something went wrong. Please try again.",
      offline: "You are offline — reconnect to save.",
    },
    status: {
      loading: "Loading…",
      mockMode: "Mock mode — AI results are simulated demo data",
    },
  },
  landing: {
    hero: {
      title: "From assessment to exercise plan in minutes",
      subtitle:
        "AI drafts the program. Your clinician approves it. You focus on recovery.",
    },
    sections: {
      assess: "Assess",
      draft: "Draft",
      approve: "Approve",
      exercise: "Exercise",
      improve: "Improve",
    },
  },
} as const;

export type Copy = typeof copy;

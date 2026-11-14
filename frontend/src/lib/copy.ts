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
  auth: {
    login: {
      title: "Welcome back",
      subtitle: "Sign in to your Physio-AI account.",
      email: "Email",
      password: "Password",
      submit: "Sign in",
      submitting: "Signing in…",
      invalidCredentials: "Invalid email or password.",
      rateLimited: "Too many attempts. Please try again in a few minutes.",
    },
    logout: "Sign out",
    errors: {
      sessionExpired:
        "Your session has expired. Please sign in again to continue.",
    },
  },
  invite: {
    title: "Set up your account",
    subtitle: "Choose a password to activate your physiotherapy program.",
    welcome: "Welcome.",
    password: "Password",
    passwordHint: "At least 8 characters.",
    confirmPassword: "Confirm password",
    submit: "Activate account",
    submitting: "Activating…",
    mismatch: "The passwords do not match.",
    errors: {
      expired: "This invitation has expired. Please contact your clinic for a new one.",
      alreadyUsed:
        "This invitation has already been used. Try signing in, or contact your clinic.",
      notFound: "This invitation link is not valid. Please contact your clinic.",
      contactClinic: "Contact your clinic to receive a new invitation link.",
    },
  },
  portals: {
    patient: {
      title: "Your program",
      subtitle:
        "The patient app is built in the next task — this page confirms you are signed in.",
    },
    clinician: {
      title: "Clinician portal",
      subtitle:
        "The clinician app is built in the next task — this page confirms you are signed in.",
    },
    admin: {
      title: "Administration",
      subtitle:
        "The admin portal is built in a later task — this page confirms you are signed in.",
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

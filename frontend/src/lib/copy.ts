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
        "Your clinician is preparing your exercise program. It will appear here once it is approved.",
      onboardingRedirect: "Taking you to your setup…",
    },
    clinician: {
      title: "Clinician portal",
      subtitle: "Your patients and their progress.",
    },
    admin: {
      title: "Administration",
      subtitle:
        "The admin portal is built in a later task — this page confirms you are signed in.",
    },
  },
  onboarding: {
    title: "Welcome to Physio-AI",
    subtitle: "A few short steps to set up your recovery program.",
    stepLabel: "Step",
    ofLabel: "of",
    saveAndContinue: "Save and continue",
    skipForNow: "Skip for now",
    saving: "Saving…",
    finish: "Finish setup",
    finished: "Setup complete",
    steps: {
      intro: {
        title: "How this works",
        subtitle:
          "Your clinician assesses you, AI helps draft the plan, and your clinician approves every exercise before you see it.",
        items: [
          {
            number: "01",
            title: "Assess",
            description:
              "Your clinician records or uploads your consultation and AI helps organize the notes.",
          },
          {
            number: "02",
            title: "Draft",
            description:
              "AI proposes an exercise program tailored to your assessment and goals.",
          },
          {
            number: "03",
            title: "Approve",
            description:
              "Your clinician reviews, adjusts and approves the plan — nothing reaches you unapproved.",
          },
          {
            number: "04",
            title: "Exercise",
            description:
              "Follow your daily program with guided demonstrations and simple logging.",
          },
          {
            number: "05",
            title: "Improve",
            description:
              "Your feedback shapes the next plan, so the program improves with you.",
          },
        ],
        privacy:
          "Your consultation audio is deleted after your clinician verifies the assessment. Only the transcript and notes are kept.",
      },
      policy: {
        title: "Privacy & policy",
        subtitle:
          "Please read the policy below. Scroll to the end to acknowledge it.",
        scrollHint: "Scroll to the bottom of the policy to continue.",
        accept: "I have read and accept the privacy policy and terms of service",
        accepted: "Policy accepted. Thank you.",
        policyHeading: "Privacy policy & terms (version 2026-11-01)",
        policyBody: [
          "Your clinician's clinic controls your patient record in Physio-AI.",
          "Consultation audio you or your clinician upload is used only to produce a transcript, and is deleted once your clinician verifies the assessment.",
          "Your exercise feedback is used to improve your future programs.",
          "Your data is never sold or shared with third parties.",
        ],
      },
      profile: {
        title: "About you",
        subtitle: "The basics, so your program fits your daily life.",
        preferredName: "What should we call you?",
        preferredNameHint: "Shown instead of your formal name, if you prefer.",
        dateOfBirth: "Date of birth",
        timezone: "Time zone",
        timezoneHint:
          "Used to schedule your exercises on the right day, even across daylight-saving changes.",
      },
      history: {
        title: "Your health background",
        subtitle:
          "Conditions, treatments, and anything that makes exercise harder day to day.",
        conditions: "Conditions or injuries",
        conditionsHint: "For example: ACL reconstruction, lower back pain.",
        surgeries: "Past surgeries",
        surgeriesHint: "Leave empty if none.",
        medications: "Current medications",
        medicationsHint: "Leave empty if none.",
        freeText: "Anything else about your medical history?",
        limitationItems: "Practical limitations",
        limitationItemsHint:
          "For example: desk job, no gym equipment, limited mobility.",
        limitationsFreeText: "Tell us more about your daily constraints",
      },
      goals: {
        title: "Your goals",
        subtitle: "What matters to you about your recovery?",
        chipsHint: "Tap suggestions or type your own and press Enter.",
        freeText: "Describe your goals in your own words",
      },
      experience: {
        title: "Exercise experience",
        subtitle: "What have you done before? What felt good or hard?",
        chipsHint: "Tap suggestions or type your own and press Enter.",
        freeText: "Anything else about your exercise history",
      },
    },
    goalSuggestions: [
      "Return to sport",
      "Reduce pain",
      "Improve mobility",
      "Build strength",
      "Walk without discomfort",
      "Sleep better",
    ],
    experienceSuggestions: [
      "Home workouts",
      "Gym training",
      "Swimming",
      "Cycling",
      "Running",
      "Physiotherapy exercises",
      "No exercise recently",
    ],
  },
  patients: {
    title: "Patients",
    subtitle: "Everyone assigned to your clinic.",
    empty: "No patients yet. Invite one to get started.",
    viewRecord: "View record",
    record: {
      title: "Patient record",
      backToList: "Back to patients",
      onboarding: {
        heading: "Onboarding",
        completed: "Onboarding complete",
        inProgress: "Onboarding incomplete",
      },
      missingFields: {
        heading: "Clarification requests",
        hint:
          "These details are missing from the patient's onboarding — ask about them at the next visit.",
        none: "All required details are on file.",
        profile: "Profile basics",
        history: "Medical history & limitations",
        goals: "Goals",
        experience: "Exercise experience",
      },
      goals: "Goals",
      noGoals: "No goals recorded yet.",
      history: "Medical history",
      noHistory: "No medical history recorded yet.",
    },
    fields: {
      timezone: "Time zone",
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

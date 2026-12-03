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
  dashboard: {
    title: "Patients",
    subtitle: "Your clinic's patients and where their programs stand.",
    search: "Search patients",
    searchHint: "Search by name or email",
    empty: "No patients yet. Invite one to get started.",
    chips: {
      onboardingIncomplete: "Onboarding incomplete",
      awaitingAssessment: "Awaiting assessment",
      draftPending: "Plan under review",
      approved: "Program active",
      paused: "Program paused",
      needsReview: "Needs review",
      missing: {
        label: "missing details",
      },
    },
    openRecord: "Open record",
    reviewOverdue: "Review date passed",
  },
  assessments: {
    title: "Assessments",
    subtitle: "Consultation captures for this patient.",
    empty: "No assessments yet.",
    newAssessment: "New assessment",
    backToAssessments: "Back to assessments",
    statuses: {
      IN_PROGRESS: "In progress",
      AWAITING_VERIFICATION: "Awaiting verification",
      VERIFIED: "Verified",
    },
    capture: {
      title: "Capture an assessment",
      subtitle:
        "Record the consultation, upload an audio file, or paste your notes. Audio is deleted once you verify the assessment.",
      record: {
        start: "Start recording",
        stop: "Stop recording",
        resume: "Resume",
        pause: "Pause",
        recording: "Recording…",
        hint: "Speak naturally — AI organizes the notes afterwards.",
        permissionDenied:
          "Microphone access was declined. Check your browser permissions or use upload instead.",
      },
      upload: {
        title: "Upload audio",
        hint: "Audio files up to 25MB (mp3, wav, webm, m4a…).",
        button: "Choose file",
        selected: "Selected",
        tooLarge: "That file is larger than the 25MB limit.",
        wrongType: "Only audio files can be uploaded.",
      },
      paste: {
        title: "Paste transcript",
        hint: "Paste consultation notes or a transcript.",
        button: "Create from text",
      },
      submitting: "Uploading…",
    },
    processing: {
      title: "Processing your capture",
      subtitle: "Transcribing and extracting clinical notes. This can take a moment.",
      transcriptReady: "Transcription finished.",
      continueToExtraction: "Extract notes",
      failed: "Processing failed.",
      retry: "Retry",
      continueManually:
        "Continue manually — the note editor opens with blank fields to fill in.",
      extractFailed: "Note extraction failed.",
    },
    editor: {
      title: "Assessment notes",
      subtitle: "Review the AI-extracted notes, fill any gaps, then verify.",
      soap: {
        subjective: "Subjective",
        objective: "Objective",
        assessment: "Assessment",
        plan: "Plan",
        aiTag: "AI",
        confidence: "confidence",
        needsManualInput: "Needs manual input",
        notAvailable: "Marked not available",
        markNotAvailable: "Not available",
        placeholder: "Enter your notes…",
      },
      pathway: "Pathway",
      stage: "Stage",
      selectPathway: "Select pathway",
      selectStage: "Select stage",
      restrictions: {
        title: "Restrictions",
        hint: "Anything to avoid — e.g. loaded knee flexion past 90°.",
        kind: "Restriction",
        detail: "Detail (optional)",
        add: "Add restriction",
        remove: "Remove",
        none: "No restrictions",
      },
      transcript: {
        title: "Transcript",
        audioPurged: "Raw audio was deleted after verification.",
        hasAudio: "Raw audio is retained until verification.",
        pasted: "Created from pasted text — no audio was recorded.",
        empty: "No transcript.",
      },
      missingBanner: {
        title: "Clarification needed",
        hint: "These gaps must be resolved before a plan can be generated.",
      },
    },
    verify: {
      action: "Verify assessment",
      confirmTitle: "Verify this assessment?",
      confirmBody:
        "Verification is final for this capture. The raw audio will be deleted (transcript and notes are kept).",
      confirmBodyNoAudio:
        "Verification is final for this capture. The transcript and notes are kept and can still be edited.",
      confirmOk: "Verify",
      done: "Assessment verified. Raw audio will be deleted.",
      doneNoAudio: "Assessment verified.",
      blocked: "Finish processing before verifying.",
    },
  },
  plans: {
    title: "Plans",
    subtitle: "Exercise programs for this patient.",
    empty: "No plans yet.",
    newPlan: "New plan",
    backToPlans: "Back to plans",
    statuses: {
      DRAFT: "Draft",
      PENDING_REVIEW: "Pending review",
      CHANGES_REQUESTED: "Changes requested",
      APPROVED: "Approved",
      PAUSED: "Paused",
      ARCHIVED: "Archived",
    },
    review: {
      title: "Plan review",
      subtitle: "Review, adjust and approve before it reaches your patient.",
      contextRail: "Patient context",
      profile: "Profile",
      goals: "Goals",
      restrictions: "Restrictions",
      noRestrictions: "None recorded",
      latestAssessment: "Latest verified assessment",
      noAssessment: "No verified assessment yet.",
      openAssessment: "Open assessment",
      previousPlan: "Previous plan",
      noPreviousPlan: "No previous plan.",
      recentFeedback: "Recent feedback",
      noFeedback: "No feedback yet.",
      gate: {
        title: "Required information missing",
        hint:
          "Generation is blocked until these gaps are resolved — fill them manually or mark them explicitly not available.",
        resolveInAssessment: "Open latest assessment",
      },
      empty: {
        title: "No exercises yet",
        hint: "Generate an AI draft from the verified assessment, or build the plan by hand.",
      },
      generate: "Generate AI draft",
      regenerate: "Regenerate AI draft",
      generating: "Drafting…",
      regenerating: "Regenerating…",
      jobFailed: "Draft generation failed.",
      retry: "Retry",
      violations: {
        title: "Adjusted for safety",
        hint: "Some proposed dosages were clamped to the catalogue's approved ranges.",
      },
      items: {
        addExercise: "Add exercise",
        remove: "Remove",
        sets: "Sets",
        reps: "Reps",
        hold: "Hold (s)",
        rest: "Rest (s)",
        days: "Days",
        rationale: "Why this exercise",
        cautions: "Cautions",
        progressions: "Progression",
        daysShort: ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
      },
      save: "Save changes",
      saving: "Saving…",
      saved: "Plan saved.",
      conflict:
        "This plan changed since you loaded it. Reload the page to see the latest version.",
      reload: "Reload plan",
      requestChanges: {
        title: "Request changes",
        hint: "Describe what to change in plain language — the AI revises the plan and shows you the diff.",
        placeholder: "e.g. Reduce the quad dosage and add an isometric hold…",
        submit: "Request changes",
        submitting: "Requesting…",
        mic: "Dictate",
        listening: "Listening…",
        dictationFailed: "Dictation failed.",
      },
      history: "Revision history",
      revision: {
        number: "Revision",
        byAi: "AI",
        byClinician: "Clinician",
        prompt: "Instruction",
        none: "No revisions yet.",
      },
      approve: {
        action: "Approve plan",
        title: "Approve this plan?",
        summary: "This is what your patient will see.",
        cumulativeDiff: "Changes since the first draft",
        reviewDate: "Review date",
        reviewDateHint: "A check-in is suggested four weeks out.",
        confirm: "Approve",
        approving: "Approving…",
        done: "Plan approved. It is now visible to your patient.",
        blockedUnsaved: "Save your changes before approving.",
        blockedBusy: "Wait for the AI to finish before approving.",
        blockedEmpty: "Add at least one exercise before approving.",
      },
      pause: "Pause plan",
      resume: "Resume plan",
      paused: "This program is paused for your patient.",
      attribution: {
        approvedBy: "Approved",
        reviewOn: "Next review",
      },
    },
    diff: {
      title: "What changed",
      added: "Added",
      removed: "Removed",
      changed: "Changed",
      unchanged: "Unchanged",
      fieldLabels: {
        "dosage.sets": "Sets",
        "dosage.reps": "Reps",
        "dosage.hold_seconds": "Hold (s)",
        "dosage.rest_seconds": "Rest (s)",
        "dosage.sessions_per_day": "Sessions/day",
        schedule_days: "Days",
        rationale: "Rationale",
      },
      none: "No differences.",
    },
  },
  feedbackTimeline: {
    title: "Feedback",
    subtitle: "What your patient reported after exercising.",
    empty: "No feedback logged yet.",
    completion: {
      FULL: "Completed",
      PARTIAL: "Partial",
      SKIPPED: "Skipped",
    },
    difficulty: "Difficulty",
    sessions: "Sessions",
    barriers: "Barriers",
    barrierLabels: {
      MISSING_EQUIPMENT: "Missing equipment",
      UNCLEAR_INSTRUCTIONS: "Unclear instructions",
      PAIN: "Pain",
      TIME: "Time",
      OTHER: "Other",
    },
    symptoms: "Symptoms",
    // Shared with the patient feedback sheet — one home for these labels.
    symptomLabels: {
      NONE: "No symptoms",
      BETTER: "Felt better",
      SAME: "No change",
      WORSE: "Felt worse",
    },
    onsetLabels: {
      DURING: "During exercise",
      AFTER: "After exercise",
      NEXT_DAY: "The next day",
    },
    durationLabels: {
      MINUTES: "A few minutes",
      HOURS: "A few hours",
      OVER_A_DAY: "More than a day",
    },
  },
  auditTrail: {
    title: "Audit history",
    subtitle: "Append-only record of actions on this patient.",
    empty: "No audit entries for this patient.",
    actor: "Actor",
    action: "Action",
    target: "Target",
    when: "When",
  },
  // Labels for required-information / clarification tokens that are not SOAP
  // fields or onboarding steps (those reuse their existing labels).
  requiredInfo: {
    verified: "A verified assessment",
    pathway: "Pathway",
    stage: "Stage",
    restrictions: "Restrictions",
  },
} as const;

export type Copy = typeof copy;

import { withConsent } from "./aiRequest.js";

// Form answer drafts: field definitions and the AI reply handling used
// by the preparation workspace (answers.js, AnswersSection,
// PrivateQuestionsSection). The original Form Assistance panel that
// this module was written for was replaced in Phase 2D.4 and removed
// in Phase 2G.10, with the helpers only it used.
//
// Safety rules kept here, so they are tested:
// - AI drafts are created only by requestAiDrafts(), which the user
//   triggers with a click; it sends no body.
// - Sensitive answers are typed by the user, kept only in memory, and
//   never sent anywhere. AI values for those fields are ignored.
// - Nothing here submits an application or agrees to anything.

export const SOURCE = {
  RESUME: "resume", // copied from the saved profile (Profile page)
  AI: "ai", // AI draft, not edited yet - must be reviewed
  USER: "user", // typed or edited by the user
  MISSING: "missing", // no value yet
};

export const PERSONAL_FIELDS = [
  { key: "name", label: "Full name" },
  { key: "email", label: "Email" },
  { key: "phone", label: "Phone" },
  { key: "location", label: "Location" },
  { key: "linkedin_url", label: "LinkedIn" },
  { key: "github_url", label: "GitHub" },
  { key: "portfolio_url", label: "Portfolio" },
  { key: "education", label: "Education" },
];

// kind "list": the AI returns a list; shown one item per line.
export const DRAFT_FIELDS = [
  { key: "short_professional_summary", label: "Tell me about yourself", kind: "text" },
  { key: "why_this_role", label: "Why do you want this position?", kind: "text" },
  { key: "why_this_company", label: "Why this company?", kind: "text" },
  { key: "relevant_experience", label: "Relevant experience", kind: "text" },
  { key: "skills_to_highlight", label: "Technical skills", kind: "list" },
  { key: "projects_to_highlight", label: "Relevant projects", kind: "list" },
  { key: "strengths", label: "Strengths", kind: "list" },
  { key: "additional_information", label: "Additional information", kind: "text" },
];

export const SENSITIVE_FIELDS = [
  {
    key: "work_authorization",
    label: "Work authorization",
    help: "Answer exactly as it applies to you. The app never guesses this.",
  },
  {
    key: "visa_sponsorship",
    label: "Visa sponsorship",
    help: "Whether you need sponsorship now or in the future - your call only.",
  },
  {
    key: "salary_expectations",
    label: "Salary expectations",
    help: "Your own number or range, or leave blank if the form allows.",
  },
  {
    key: "relocation_willingness",
    label: "Relocation willingness",
    help: "Only you can decide this.",
  },
  {
    key: "demographic_questions",
    label: "Demographic questions",
    help: "Usually voluntary. You may choose not to answer on the employer's form.",
  },
  {
    key: "legal_attestations",
    label: "Legal attestations",
    help:
      "Read each statement on the employer's form and decide yourself. " +
      "This app never agrees to anything for you.",
    notesOnly: true,
  },
];

function cleanText(value) {
  return typeof value === "string" ? value.trim() : "";
}

function makeField(value, source) {
  const text = cleanText(value);

  return {
    value: text,
    original: text,
    source: text ? source : SOURCE.MISSING,
    // The source the field had before the user changed it.
    baseSource: text ? source : SOURCE.MISSING,
  };
}

export function createPanelState(profile) {
  const personal = {};

  for (const { key } of PERSONAL_FIELDS) {
    personal[key] = makeField(profile?.[key], SOURCE.RESUME);
  }

  const drafts = {};

  for (const { key } of DRAFT_FIELDS) {
    drafts[key] = makeField("", SOURCE.AI);
  }

  const sensitive = {};

  for (const { key } of SENSITIVE_FIELDS) {
    sensitive[key] = "";
  }

  return {
    profileLoaded: Boolean(profile),
    personal,
    drafts,
    sensitive,
    warnings: [],
    generatedAt: null,
  };
}

function listToText(value) {
  if (!Array.isArray(value)) {
    return "";
  }

  return value
    .filter((item) => typeof item === "string" && item.trim())
    .map((item) => item.trim())
    .join("\n");
}

// Only well-formed warnings are kept; anything else is dropped.
export function normalizeWarnings(warnings) {
  if (!Array.isArray(warnings)) {
    return [];
  }

  return warnings
    .filter(
      (warning) =>
        warning &&
        typeof warning === "object" &&
        typeof warning.field === "string" &&
        typeof warning.message === "string"
    )
    .map((warning) => ({
      field: warning.field,
      topic: typeof warning.topic === "string" ? warning.topic : "",
      message: warning.message,
    }));
}

export const UNREADABLE_ANSWERS_MESSAGE =
  "The AI answers could not be read. Please try again.";

// Check before calling applyAiAnswers inside a React state update,
// where an exception would crash the panel instead of showing a message.
export function isReadableAnswers(answers) {
  return Boolean(answers) && typeof answers === "object" && !Array.isArray(answers);
}

// Apply the backend's answers. Replaces every AI draft (the caller
// asks the user first if there are drafts or edits). Sensitive answers
// typed by the user are kept, and any AI value for them is ignored.
export function applyAiAnswers(state, answers) {
  if (!isReadableAnswers(answers)) {
    throw new Error(UNREADABLE_ANSWERS_MESSAGE);
  }

  const drafts = {};

  for (const { key, kind } of DRAFT_FIELDS) {
    const raw = answers[key];
    const text = kind === "list" ? listToText(raw) : cleanText(raw);

    drafts[key] = makeField(text, SOURCE.AI);
  }

  return {
    ...state,
    drafts,
    warnings: normalizeWarnings(answers.review_warnings),
    generatedAt: new Date().toISOString(),
  };
}

export function warningsFor(state, key) {
  return state.warnings.filter((warning) => warning.field === key);
}

// Copy with a clear result for the button's feedback.
export async function copyText(text, clipboard = globalThis.navigator?.clipboard) {
  const value = String(text ?? "").trim();

  if (!value) {
    return { ok: false, message: "Nothing to copy" };
  }

  if (!clipboard?.writeText) {
    return { ok: false, message: "Copy not available - select and copy the text" };
  }

  try {
    await clipboard.writeText(value);
    return { ok: true, message: "Copied!" };
  } catch {
    return { ok: false, message: "Copy failed - select and copy the text" };
  }
}

// ---------------------------------------------------------
// Backend call
// ---------------------------------------------------------

// Only after an explicit click. No request body: the user's own
// (sensitive) answers are never sent to the backend or the AI.
export function requestAiDrafts(api, applicationId, consent) {
  return api(withConsent(`/applications/${applicationId}/form-assistance?confirm=true`, consent), {
    method: "POST",
  });
}

// Logic for the Form Assistance panel (Applications page).
//
// Safety rules kept here, not in the component, so they are tested:
// - Opening the panel only reads GET /profile. AI drafts are created
//   only by requestAiDrafts(), which the user triggers with a click.
// - Sensitive answers are typed by the user, kept only in this
//   browser tab's memory, and never sent anywhere (not to the
//   backend, not to the AI). AI values for those fields are ignored.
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

const SENSITIVE_KEYS = new Set(SENSITIVE_FIELDS.map((field) => field.key));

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

// Fill resume fields once the profile arrives - without overwriting
// anything the user already typed.
export function withProfile(state, profile) {
  const personal = { ...state.personal };

  for (const { key } of PERSONAL_FIELDS) {
    const field = personal[key];

    if (field.source === SOURCE.USER) {
      continue;
    }

    personal[key] = makeField(profile?.[key], SOURCE.RESUME);
  }

  return { ...state, personal, profileLoaded: true };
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

export function editField(state, section, key, value) {
  if (section === "sensitive") {
    if (!SENSITIVE_KEYS.has(key)) {
      return state;
    }

    return {
      ...state,
      sensitive: { ...state.sensitive, [key]: String(value ?? "") },
    };
  }

  const group = state[section];

  if (!group || !group[key]) {
    return state;
  }

  const field = group[key];
  const text = String(value ?? "");
  const changed = text !== field.original;

  return {
    ...state,
    [section]: {
      ...group,
      [key]: {
        ...field,
        value: text,
        source: changed
          ? text.trim()
            ? SOURCE.USER
            : SOURCE.MISSING
          : field.baseSource,
      },
    },
  };
}

// Restore one field to its resume value / AI draft.
export function revertField(state, section, key) {
  const field = state[section]?.[key];

  if (!field) {
    return state;
  }

  return {
    ...state,
    [section]: {
      ...state[section],
      [key]: { ...field, value: field.original, source: field.baseSource },
    },
  };
}

// How a field is shown: badge text and tone.
export function fieldStatus(field, warnings = []) {
  if (!field || field.source === SOURCE.MISSING || !field.value?.trim()) {
    return { label: "Missing", tone: "missing" };
  }

  if (field.source === SOURCE.USER) {
    return { label: "Edited by you", tone: "user" };
  }

  if (field.source === SOURCE.AI) {
    return warnings.length > 0
      ? { label: "AI draft - check warning", tone: "warning" }
      : { label: "AI draft - review before use", tone: "ai" };
  }

  // The saved profile: from the resume or edited on the Profile page.
  return { label: "From your profile", tone: "resume" };
}

export function sensitiveStatus(value) {
  return value?.trim()
    ? { label: "Your answer", tone: "user" }
    : { label: "Your input required", tone: "required" };
}

export function warningsFor(state, key) {
  return state.warnings.filter((warning) => warning.field === key);
}

export function hasDrafts(state) {
  return Object.values(state.drafts).some(
    (field) => field.source !== SOURCE.MISSING || field.value
  );
}

// True if closing the tab / regenerating could lose something.
export function hasUnsavedWork(state) {
  if (!state) {
    return false;
  }

  const edited = ["personal", "drafts"].some((section) =>
    Object.values(state[section]).some((field) => field.value !== field.original)
  );

  const sensitiveTyped = Object.values(state.sensitive).some((value) =>
    value.trim()
  );

  return edited || sensitiveTyped || hasDrafts(state);
}

// Regenerating replaces all drafts (and edits to them). Ask first.
export function needsConfirmBeforeGenerate(state) {
  return hasDrafts(state);
}

export function summarize(state) {
  const personalMissing = PERSONAL_FIELDS.filter(
    ({ key }) => !state.personal[key].value.trim()
  ).length;

  const draftsToReview = DRAFT_FIELDS.filter(
    ({ key }) => state.drafts[key].source === SOURCE.AI && state.drafts[key].value
  ).length;

  const sensitiveOpen = SENSITIVE_FIELDS.filter(
    ({ key }) => !state.sensitive[key].trim()
  ).length;

  return { personalMissing, draftsToReview, sensitiveOpen };
}

export function charCount(text) {
  return String(text ?? "").length;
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
// Backend calls (the only two this panel makes)
// ---------------------------------------------------------

// Opening the panel: free, read-only, never calls the AI.
export async function loadProfileForPanel(api) {
  try {
    return await api("/profile");
  } catch (error) {
    if (error?.status === 404) {
      return null; // no resume uploaded yet
    }

    throw error;
  }
}

// Only after an explicit click. No request body: the user's own
// (sensitive) answers are never sent to the backend or the AI.
export function requestAiDrafts(api, applicationId) {
  return api(`/applications/${applicationId}/form-assistance`, {
    method: "POST",
  });
}

// ---------------------------------------------------------
// Keep work when the panel closes or another application opens
// (memory only - cleared when the browser tab is closed/reloaded).
// ---------------------------------------------------------

const panelStore = new Map();

export function saveDraftState(applicationId, state) {
  panelStore.set(applicationId, state);
}

export function loadDraftState(applicationId) {
  return panelStore.get(applicationId) || null;
}

export function clearDraftState(applicationId) {
  panelStore.delete(applicationId);
}

export function anyUnsavedWork() {
  return [...panelStore.values()].some(hasUnsavedWork);
}

// Warn before a reload / tab close would lose drafts or answers -
// including work in panels that are closed. Installed once.
let unloadWarningInstalled = false;

export function installUnloadWarning(target = globalThis.window) {
  if (unloadWarningInstalled || !target?.addEventListener) {
    return false;
  }

  target.addEventListener("beforeunload", (event) => {
    if (anyUnsavedWork()) {
      event.preventDefault();
      event.returnValue = "";
    }
  });

  unloadWarningInstalled = true;
  return true;
}

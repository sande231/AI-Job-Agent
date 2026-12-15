import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

import {
  DRAFT_FIELDS,
  PERSONAL_FIELDS,
  SENSITIVE_FIELDS,
  SOURCE,
  anyUnsavedWork,
  applyAiAnswers,
  charCount,
  clearDraftState,
  copyText,
  createPanelState,
  editField,
  fieldStatus,
  hasDrafts,
  hasUnsavedWork,
  installUnloadWarning,
  isReadableAnswers,
  loadDraftState,
  loadProfileForPanel,
  needsConfirmBeforeGenerate,
  normalizeWarnings,
  requestAiDrafts,
  revertField,
  saveDraftState,
  sensitiveStatus,
  summarize,
  warningsFor,
  withProfile,
} from "./formAssistance.js";

const PROFILE = {
  name: "Jane Doe",
  email: "jane@example.org",
  phone: "(410) 555-0199",
  linkedin_url: "https://linkedin.com/in/jane",
  github_url: null,
  portfolio_url: "",
  education: "BS Computer Science",
};

const AI_ANSWERS = {
  short_professional_summary: "  CS student who builds AI tools. ",
  why_this_role: "I enjoy backend work.",
  why_this_company: "Example Tech builds tools I use.",
  relevant_experience: "Built a FastAPI tracker.",
  skills_to_highlight: ["Python", "", 7, "  SQL "],
  projects_to_highlight: "not a list",
  strengths: ["Learns quickly"],
  additional_information: 42,
  // The backend always sends these as USER INPUT REQUIRED; even if a
  // value got through, the panel must never use it.
  work_authorization: "Yes, I am authorized",
  visa_sponsorship: "No",
  review_warnings: [
    { field: "why_this_role", topic: "visa sponsorship", message: "Mentions visa." },
    { nonsense: true },
    "bad",
  ],
};

// ---------------------------------------------------------
// Field definitions match the backend
// ---------------------------------------------------------

test("the panel shows the requested sections and fields", () => {
  assert.deepEqual(
    PERSONAL_FIELDS.map((field) => field.label),
    ["Full name", "Email", "Phone", "Location", "LinkedIn", "GitHub", "Portfolio", "Education"],
  );
  assert.deepEqual(
    DRAFT_FIELDS.map((field) => field.label),
    [
      "Tell me about yourself",
      "Why do you want this position?",
      "Why this company?",
      "Relevant experience",
      "Technical skills",
      "Relevant projects",
      "Strengths",
      "Additional information",
    ],
  );
  assert.deepEqual(
    SENSITIVE_FIELDS.map((field) => field.label),
    [
      "Work authorization",
      "Visa sponsorship",
      "Salary expectations",
      "Relocation willingness",
      "Demographic questions",
      "Legal attestations",
    ],
  );
});

test("field keys match backend/services/ai_service.py", () => {
  const source = readFileSync(
    new URL("../../backend/services/ai_service.py", import.meta.url),
    "utf8",
  );
  const block = (name) =>
    source.slice(source.indexOf(`${name} = `), source.indexOf("\n}", source.indexOf(`${name} = `)) + 2);
  const draftable = [...block("DRAFTABLE_FORM_FIELDS").matchAll(/"([a-z_]+)":/g)].map((m) => m[1]);
  const sensitiveBlock = source.slice(
    source.indexOf("SENSITIVE_FORM_FIELDS = ["),
    source.indexOf("]", source.indexOf("SENSITIVE_FORM_FIELDS = [")),
  );
  const sensitive = [...sensitiveBlock.matchAll(/"([a-z_]+)"/g)].map((m) => m[1]);

  assert.deepEqual(DRAFT_FIELDS.map((f) => f.key).sort(), draftable.sort());
  assert.deepEqual(SENSITIVE_FIELDS.map((f) => f.key).sort(), sensitive.sort());
});

// ---------------------------------------------------------
// Personal information
// ---------------------------------------------------------

test("personal fields come from the resume or are marked missing", () => {
  const state = createPanelState(PROFILE);

  assert.equal(state.personal.name.value, "Jane Doe");
  assert.equal(state.personal.name.source, SOURCE.RESUME);
  assert.equal(state.personal.github_url.source, SOURCE.MISSING);
  assert.equal(state.personal.portfolio_url.source, SOURCE.MISSING);
  assert.deepEqual(fieldStatus(state.personal.email), { label: "From your profile", tone: "resume" });
  // A location edited on the Profile page is filled in like any other value.
  assert.equal(createPanelState({ ...PROFILE, location: "Columbia, MD" }).personal.location.value, "Columbia, MD");
  assert.deepEqual(fieldStatus(state.personal.github_url), { label: "Missing", tone: "missing" });
});

test("a late profile never overwrites what the user typed", () => {
  let state = createPanelState(null);
  state = editField(state, "personal", "portfolio_url", "https://jane.dev");

  state = withProfile(state, PROFILE);

  assert.equal(state.personal.portfolio_url.value, "https://jane.dev");
  assert.equal(state.personal.portfolio_url.source, SOURCE.USER);
  assert.equal(state.personal.name.value, "Jane Doe");
});

// ---------------------------------------------------------
// AI drafts: malformed answers and sensitive protection
// ---------------------------------------------------------

test("AI answers are cleaned: lists become lines, junk is dropped", () => {
  const state = applyAiAnswers(createPanelState(PROFILE), AI_ANSWERS);

  assert.equal(state.drafts.short_professional_summary.value, "CS student who builds AI tools.");
  assert.equal(state.drafts.skills_to_highlight.value, "Python\nSQL");
  assert.equal(state.drafts.projects_to_highlight.source, SOURCE.MISSING);
  assert.equal(state.drafts.additional_information.source, SOURCE.MISSING);
  assert.equal(state.drafts.strengths.source, SOURCE.AI);
  assert.ok(state.generatedAt);
});

test("AI values for sensitive questions are never used", () => {
  let state = createPanelState(PROFILE);
  state = editField(state, "sensitive", "salary_expectations", "My own range");

  state = applyAiAnswers(state, AI_ANSWERS);

  assert.equal(state.sensitive.work_authorization, "");
  assert.equal(state.sensitive.visa_sponsorship, "");
  // The user's own answer survives regenerating.
  assert.equal(state.sensitive.salary_expectations, "My own range");
});

test("only well-formed review warnings are kept", () => {
  const state = applyAiAnswers(createPanelState(PROFILE), AI_ANSWERS);

  assert.deepEqual(state.warnings, [
    { field: "why_this_role", topic: "visa sponsorship", message: "Mentions visa." },
  ]);
  assert.equal(warningsFor(state, "why_this_role").length, 1);
  assert.deepEqual(
    fieldStatus(state.drafts.why_this_role, warningsFor(state, "why_this_role")),
    { label: "AI draft - check warning", tone: "warning" },
  );
  assert.deepEqual(normalizeWarnings("nope"), []);
});

for (const bad of [null, undefined, "text", [1, 2], 42]) {
  test(`malformed AI answers (${JSON.stringify(bad)}) are rejected`, () => {
    assert.throws(() => applyAiAnswers(createPanelState(PROFILE), bad), /could not be read/);
  });
}

// ---------------------------------------------------------
// Editing
// ---------------------------------------------------------

test("editing a draft marks it as the user's and can be undone", () => {
  let state = applyAiAnswers(createPanelState(PROFILE), AI_ANSWERS);

  state = editField(state, "drafts", "why_this_role", "My own words.");
  assert.equal(state.drafts.why_this_role.source, SOURCE.USER);
  assert.deepEqual(fieldStatus(state.drafts.why_this_role), { label: "Edited by you", tone: "user" });

  state = editField(state, "drafts", "why_this_role", "I enjoy backend work.");
  assert.equal(state.drafts.why_this_role.source, SOURCE.AI);

  state = editField(state, "drafts", "why_this_role", "  ");
  assert.equal(state.drafts.why_this_role.source, SOURCE.MISSING);

  state = revertField(state, "drafts", "why_this_role");
  assert.equal(state.drafts.why_this_role.value, "I enjoy backend work.");
  assert.equal(state.drafts.why_this_role.source, SOURCE.AI);
});

test("unknown fields and sections are ignored", () => {
  const state = createPanelState(PROFILE);

  assert.equal(editField(state, "sensitive", "gender_identity", "x"), state);
  assert.equal(editField(state, "nope", "name", "x"), state);
  assert.equal(revertField(state, "drafts", "nope"), state);
});

test("sensitive answers show who answered", () => {
  assert.deepEqual(sensitiveStatus(""), { label: "Your input required", tone: "required" });
  assert.deepEqual(sensitiveStatus("Yes"), { label: "Your answer", tone: "user" });
});

// ---------------------------------------------------------
// Unsaved work and regenerate confirmation
// ---------------------------------------------------------

test("unsaved work is detected so it is not lost silently", () => {
  const fresh = createPanelState(PROFILE);
  assert.equal(hasUnsavedWork(fresh), false);
  assert.equal(needsConfirmBeforeGenerate(fresh), false);
  assert.equal(hasDrafts(fresh), false);

  const typed = editField(fresh, "sensitive", "relocation_willingness", "Open to it");
  assert.equal(hasUnsavedWork(typed), true);

  const drafted = applyAiAnswers(fresh, AI_ANSWERS);
  assert.equal(hasUnsavedWork(drafted), true);
  assert.equal(needsConfirmBeforeGenerate(drafted), true);

  assert.equal(hasUnsavedWork(editField(fresh, "personal", "name", "J. Doe")), true);
});

test("summary counts missing, to-review and open questions", () => {
  const state = applyAiAnswers(createPanelState(PROFILE), AI_ANSWERS);

  assert.deepEqual(summarize(state), {
    personalMissing: 3, // github, portfolio, location
    draftsToReview: 6,
    sensitiveOpen: 6,
  });
});

test("the panel store keeps work per application", () => {
  const state = applyAiAnswers(createPanelState(PROFILE), AI_ANSWERS);

  saveDraftState(101, state);
  saveDraftState(102, createPanelState(PROFILE));

  assert.equal(loadDraftState(101), state);
  assert.equal(anyUnsavedWork(), true);

  clearDraftState(101);
  assert.equal(loadDraftState(101), null);
  assert.equal(anyUnsavedWork(), false);
  clearDraftState(102);
});

// ---------------------------------------------------------
// Copy and character counts
// ---------------------------------------------------------

test("charCount counts characters", () => {
  assert.equal(charCount("Hello"), 5);
  assert.equal(charCount(""), 0);
  assert.equal(charCount(null), 0);
});

test("copy writes the trimmed text and confirms", async () => {
  const written = [];
  const clipboard = { writeText: async (text) => written.push(text) };

  assert.deepEqual(await copyText("  Hello  ", clipboard), { ok: true, message: "Copied!" });
  assert.deepEqual(written, ["Hello"]);
});

test("copy explains failures instead of failing silently", async () => {
  const failing = { writeText: async () => { throw new Error("denied"); } };

  assert.equal((await copyText("x", failing)).ok, false);
  assert.match((await copyText("x", failing)).message, /Copy failed/);
  assert.match((await copyText("x", {})).message, /not available/);
  assert.match((await copyText("   ", failing)).message, /Nothing to copy/);
});

// ---------------------------------------------------------
// Backend calls
// ---------------------------------------------------------

function recordingApi(responses = {}) {
  const calls = [];
  const api = async (path, options) => {
    calls.push({ path, options });
    const response = responses[path];
    if (response instanceof Error) {
      throw response;
    }
    return response;
  };
  return { api, calls };
}

test("opening the panel only reads the profile (no AI call)", async () => {
  const { api, calls } = recordingApi({ "/profile": PROFILE });

  assert.deepEqual(await loadProfileForPanel(api), PROFILE);
  assert.deepEqual(calls, [{ path: "/profile", options: undefined }]);
});

test("no resume yet is an empty profile, other errors are reported", async () => {
  const notFound = Object.assign(new Error("none"), { status: 404 });
  assert.equal(await loadProfileForPanel(recordingApi({ "/profile": notFound }).api), null);

  const broken = Object.assign(new Error("down"), { status: 500 });
  await assert.rejects(loadProfileForPanel(recordingApi({ "/profile": broken }).api), /down/);
});

test("generating drafts sends no answers to the backend", async () => {
  const { api, calls } = recordingApi({ "/applications/7/form-assistance": { answers: {} } });

  await requestAiDrafts(api, 7);

  assert.equal(calls.length, 1);
  assert.equal(calls[0].path, "/applications/7/form-assistance");
  assert.deepEqual(calls[0].options, { method: "POST" });
});

// ---------------------------------------------------------
// Robustness
// ---------------------------------------------------------

test("isReadableAnswers is checked before touching panel state", () => {
  assert.equal(isReadableAnswers({}), true);
  for (const bad of [null, undefined, "x", [], 3]) {
    assert.equal(isReadableAnswers(bad), false);
  }
});

test("reload warning covers closed panels and is installed once", () => {
  const listeners = [];
  const target = { addEventListener: (name, fn) => listeners.push({ name, fn }) };

  assert.equal(installUnloadWarning(target), true);
  assert.equal(installUnloadWarning(target), false);
  assert.equal(listeners.length, 1);
  assert.equal(listeners[0].name, "beforeunload");

  const fire = () => {
    const event = { prevented: false, preventDefault() { this.prevented = true; } };
    listeners[0].fn(event);
    return event.prevented;
  };

  assert.equal(fire(), false); // nothing to lose

  saveDraftState(900, editField(createPanelState(null), "sensitive", "visa_sponsorship", "My answer"));
  assert.equal(fire(), true); // the panel is closed, the work is still protected

  clearDraftState(900);
  assert.equal(fire(), false);
});

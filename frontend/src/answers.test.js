// Phase 2D.4: AI answer cards and private questions.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

import { ANSWER_FIELDS, answerCard, draftsFromAnswers, hasUnsavedAnswers } from "./answers.js";
import { SENSITIVE_FIELDS } from "./formAssistance.js";
import { anyPrivateAnswers, clearPrivateAnswers, hasPrivateAnswers, readPrepMemory, writePrepMemory } from "./prepMemory.js";
import { compileComponent, renderToHtml } from "./testing/compileComponent.js";

const here = (path) => fileURLToPath(new URL(path, import.meta.url));
const code = (path) => readFileSync(here(path), "utf8").replace(/\/\*[\s\S]*?\*\//g, "").replace(/(^|[^:])\/\/.*$/gm, "$1");
const noop = () => {};
const field = (key) => ANSWER_FIELDS.find((item) => item.key === key);

const SAVED = {
  id: 9, doc_type: "answer", slot: "why_this_role", review_state: "draft", current_version: 1, revision: 1, version_count: 1,
  updated_at: "2026-12-16T10:00:00+00:00", current: { version: 1, content: "My saved answer.", source: "user", outdated_reasons: [] },
};

test("drafts: only the professional questions; AI values for private questions are dropped", () => {
  const result = draftsFromAnswers({
    why_this_role: "  Backend work.  ",
    strengths: ["Testing", " ", "Debugging"],
    work_authorization: "I am authorized",
    salary_expectations: "$50",
    review_warnings: [{ field: "why_this_role", topic: "salary", message: "Mentions salary." }, { field: "visa_sponsorship", topic: "visa", message: "x" }, "junk"],
  });
  assert.deepEqual(result.ai, { why_this_role: "Backend work.", strengths: "Testing\nDebugging" });
  assert.deepEqual(result.warnings, [{ field: "why_this_role", topic: "salary", message: "Mentions salary." }]);
  assert.equal(draftsFromAnswers(null), null);
  assert.equal(draftsFromAnswers(["x"]), null);
  assert.deepEqual(ANSWER_FIELDS.map((item) => item.label), [
    "Tell me about yourself", "Why do you want this position?", "Why this company?", "Relevant experience",
    "Technical skills", "Relevant projects", "Strengths", "Additional information",
  ]);
  for (const item of SENSITIVE_FIELDS) assert.ok(!ANSWER_FIELDS.some((answer) => answer.key === item.key), item.key);
});

test("card state: empty, unsaved AI draft, saved, edited, new suggestion", () => {
  const role = field("why_this_role");
  assert.equal(answerCard(role, { documents: [], ai: {}, drafts: {} }).state, "empty");

  const ai = answerCard(role, { documents: [], ai: { why_this_role: "AI text" }, drafts: {} });
  assert.equal(ai.state, "ai");
  assert.equal(ai.text, "AI text");
  assert.equal(ai.unsavedAi, true);
  assert.equal(ai.dirty, false);

  const saved = answerCard(role, { documents: [SAVED], ai: {}, drafts: {} });
  assert.equal(saved.state, "saved");
  assert.equal(saved.text, "My saved answer.");
  assert.equal(answerCard(role, { documents: [{ ...SAVED, review_state: "reviewed" }], ai: {}, drafts: {} }).state, "reviewed");

  const edited = answerCard(role, { documents: [SAVED], ai: {}, drafts: { why_this_role: { text: "Changed", revision: 1 } } });
  assert.equal(edited.dirty, true);
  assert.equal(edited.text, "Changed");

  const suggestion = answerCard(role, { documents: [SAVED], ai: { why_this_role: "Fresh AI text" }, drafts: {} });
  assert.equal(suggestion.text, "My saved answer.", "a saved answer is never replaced by a new AI draft");
  assert.equal(suggestion.suggestion, "Fresh AI text");

  assert.equal(hasUnsavedAnswers([], {}, {}), false);
  assert.equal(hasUnsavedAnswers([], { strengths: "x" }, {}), true, "generated but unsaved drafts count");
  assert.equal(hasUnsavedAnswers([SAVED], {}, { why_this_role: { text: "Changed" } }), true);
});

test("private answers: memory per application, clearable, never browser storage", () => {
  writePrepMemory(41, "private", { salary_expectations: "my range" });
  assert.equal(hasPrivateAnswers(41), true);
  assert.equal(hasPrivateAnswers(42), false);
  assert.deepEqual(readPrepMemory(42, "private"), {});
  assert.equal(anyPrivateAnswers(), true);
  clearPrivateAnswers(41);
  assert.equal(hasPrivateAnswers(41), false);
  assert.equal(anyPrivateAnswers(), false);
});

test("the private questions section makes no requests and stores nothing", () => {
  const section = code("components/preparation/PrivateQuestionsSection.jsx");
  assert.doesNotMatch(section, /api|fetch|apiRequest|XMLHttpRequest|sendBeacon|localStorage|sessionStorage|indexedDB|cookie|console\./);
  assert.doesNotMatch(section, /profile|resume|nationality|defaultValue/i, "nothing is pre-filled");
  assert.match(section, /useState\(\(\) => readPrepMemory\(applicationId, "private"\) \|\| \{\}\)/);
  assert.match(section, /spellCheck=\{false\}/, "no cloud spell-check of private text");
  assert.match(section, /autoComplete="off"/);
  // Only the checklist item state is sent, never the text.
  assert.match(section, /checklist\.setItem\("private_reviewed", "done"\)/);
  for (const file of ["useMaterials.js", "useChecklist.js", "usePreparation.js", "components/preparation/AnswersSection.jsx", "materials.js", "answers.js"]) {
    assert.doesNotMatch(code(file), /readPrepMemory\([^)]*"private"|\.private\b/, `${file} never reads private answers`);
  }
});

test("answer drafts are requested only by the confirmed button, with no body", () => {
  const section = code("components/preparation/AnswersSection.jsx");
  assert.equal((section.match(/requestAiDrafts\(/g) || []).length, 1);
  // Phase 3G.1: with the confirmation dialog's consent key.
  assert.match(section, /const response = await requestAiDrafts\(api, applicationId, consent\);/);
  assert.match(section, /onClick=\{\(\) => setDialog\("generate"\)\}/);
  assert.match(section, /confirmLabel="Generate drafts"\s+busy=\{generating\}\s+onConfirm=\{generate\}/);
  assert.match(section, /preview=\{\{ feature: AI_FEATURES\.FORM_ANSWERS, application_id: applicationId \}\}/);
  // Phase 3G: the server refuses a paid request without confirm=true; the dialog is the only way to send it.
  assert.match(code("formAssistance.js"), /return api\(withConsent\(`\/applications\/\$\{applicationId\}\/form-assistance\?confirm=true`, consent\), \{\n\s+method: "POST",\n\s+\}\);/);
  // Saving sends the answer text and the original AI draft only.
  assert.match(section, /materials\.create\(\{ doc_type: "answer", slot: card\.key, content: card\.text, review_state: reviewState, ai_original: answers\.ai\?\.\[card\.key\] \|\| null \}\)/);
});

test("answer card: warnings prominent, counts, copy, save buttons", async () => {
  const Card = await compileComponent(here("components/preparation/AnswerCard.jsx"));
  const card = answerCard(field("why_this_role"), { documents: [], ai: { why_this_role: "I like salary talks." }, drafts: {} });
  const html = renderToHtml(Card, { card, warnings: [{ field: "why_this_role", topic: "salary", message: "This draft mentions salary." }], editable: true, busy: "", notice: null, onChange: noop, onSave: noop, onMarkReviewed: noop, onReset: noop, onUseSuggestion: noop, onDismissSuggestion: noop });
  assert.match(html, /class="prep-answer has-warning is-expanded"/);
  assert.match(html, /Review before using:.*This draft mentions salary\./s);
  assert.match(html, /AI draft - not saved/);
  assert.match(html, /4 words · 20 characters/);
  assert.match(html, /aria-label="Copy Why do you want this position\?"/);
  assert.match(html, /Save draft/);
  assert.match(html, /Save as reviewed/);

  const readOnly = renderToHtml(Card, { card: answerCard(field("why_this_role"), { documents: [SAVED], ai: {}, drafts: {} }), warnings: [], editable: false, busy: "", notice: null, onChange: noop });
  assert.match(readOnly, /readOnly=""/i);
  assert.doesNotMatch(readOnly, /Save draft|Save as reviewed|Reset/);
});

test("private questions: empty fields, attestation notes only, clear button, never-sent banner", async () => {
  const Section = await compileComponent(here("components/preparation/PrivateQuestionsSection.jsx"));
  const html = renderToHtml(Section, { applicationId: 77, editable: true, checklist: { status: "ready", values: {}, setItem: noop, saving: null } });
  assert.equal((html.match(/<textarea/g) || []).length, SENSITIVE_FIELDS.length);
  assert.equal((html.match(/<textarea[^>]*>(.*?)<\/textarea>/gs) || []).filter((match) => !/><\/textarea>$/.test(match)).length, 0, "every field starts empty");
  assert.match(html, /Never sent to the AI or the server, never saved, never exported/);
  assert.match(html, /never agrees, signs, certifies or accepts anything for you/);
  assert.doesNotMatch(html, /type="checkbox"/, "no 'I agree' box");
  assert.match(html, /Clear private answers/);
  assert.match(html, /spellCheck="false"/);
});

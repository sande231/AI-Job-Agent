// Phase 2E.0: Phase 2D polish (checklist, answer cards, loading states,
// unsaved changes, sensitive answers stopped in the browser).
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

import { ANSWER_FIELDS, answerCard, cardPreview, cardStatus, defaultExpanded } from "./answers.js";
import { finalReviewIssues } from "./preparation.js";
import { SENSITIVE_TOPIC_PATTERNS, findSensitiveTopics, professionalSaveBlock } from "./sensitiveTopics.js";
import { compileComponent, renderToHtml } from "./testing/compileComponent.js";

const here = (path) => fileURLToPath(new URL(path, import.meta.url));
const code = (path) => readFileSync(here(path), "utf8").replace(/\/\*[\s\S]*?\*\//g, "").replace(/(^|[^:])\/\/.*$/gm, "$1");
const noop = () => {};
const field = (key) => ANSWER_FIELDS.find((item) => item.key === key);
const SAVED = {
  id: 9, doc_type: "answer", slot: "why_this_role", review_state: "reviewed", current_version: 2, revision: 3, version_count: 2,
  updated_at: "2026-12-16T10:00:00+00:00", current: { version: 2, content: "My reviewed answer.", source: "user", outdated_reasons: [] },
};

test("the browser's private-topic patterns are the backend's patterns", () => {
  const python = readFileSync(here("../../backend/services/ai_service.py"), "utf8");
  const block = python.slice(python.indexOf("SENSITIVE_TOPIC_PATTERNS = {"), python.indexOf("}", python.indexOf("SENSITIVE_TOPIC_PATTERNS = {")));
  const backend = {};
  for (const match of block.matchAll(/"([^"]+)":\s*((?:\(\s*)?(?:r"[^"]*"\s*)+\)?)/g)) {
    backend[match[1]] = [...match[2].matchAll(/r"([^"]*)"/g)].map((part) => part[1]).join("");
  }
  assert.deepEqual(Object.keys(backend).sort(), Object.keys(SENSITIVE_TOPIC_PATTERNS).sort());
  for (const [topic, pattern] of Object.entries(SENSITIVE_TOPIC_PATTERNS)) {
    assert.equal(pattern.source, backend[topic], topic);
    assert.equal(pattern.flags, "i", topic);
  }
});

test("sensitive professional answers are stopped before any request", () => {
  assert.deepEqual(findSensitiveTopics("I will need visa sponsorship"), ["visa sponsorship"]);
  assert.deepEqual(findSensitiveTopics("I built a citizen-science app and can relocate"), ["relocation", "work authorization / citizenship"]);
  assert.deepEqual(findSensitiveTopics("I enjoy debugging Python services."), []);
  assert.match(professionalSaveBlock("Expected salary is flexible"), /mentions salary.*Nothing was sent/);
  assert.match(professionalSaveBlock("USER INPUT REQUIRED"), /still says USER INPUT REQUIRED/);
  assert.equal(professionalSaveBlock("Backend testing with pytest."), "");

  // The check runs first in save(), before materials.create / update.
  const source = code("components/preparation/AnswersSection.jsx");
  const save = source.slice(source.indexOf("const save = async"), source.indexOf("const markReviewed"));
  assert.ok(save.indexOf("professionalSaveBlock(card.text)") > -1);
  assert.ok(save.indexOf("professionalSaveBlock(card.text)") < save.indexOf("materials.create"));
  assert.ok(save.indexOf("return;") < save.indexOf("materials.create"), "a blocked answer returns before any request");
});

test("a reviewed answer with unsaved edits says so clearly", () => {
  const role = field("why_this_role");
  const clean = answerCard(role, { documents: [SAVED], ai: {}, drafts: {} });
  assert.deepEqual(cardStatus(clean), { label: "Reviewed", tone: "success", note: "" });

  const edited = answerCard(role, { documents: [SAVED], ai: {}, drafts: { why_this_role: { text: "New words", revision: 3 } } });
  const status = cardStatus(edited);
  assert.equal(status.label, "Reviewed version saved");
  assert.match(status.note, /not saved and have not been reviewed/);
  assert.match(cardStatus({ ...edited, state: "saved" }).note, /not saved yet/);
  assert.equal(cardStatus(answerCard(role, { documents: [], ai: {}, drafts: {} })).label, "Not started");
});

test("answer cards collapse: preview, hidden body, toggle with aria-expanded", async () => {
  const Card = await compileComponent(here("components/preparation/AnswerCard.jsx"));
  const card = answerCard(field("why_this_role"), { documents: [SAVED], ai: {}, drafts: {} });
  const props = { card, warnings: [], editable: true, busy: "", notice: null, onChange: noop, onSave: noop, onMarkReviewed: noop, onReset: noop, onUseSuggestion: noop, onDismissSuggestion: noop, onToggle: noop };
  const closed = renderToHtml(Card, { ...props, expanded: false });
  assert.match(closed, /class="prep-answer is-collapsed"/);
  assert.match(closed, /aria-expanded="false"/);
  assert.match(closed, /<p class="prep-answer-preview">My reviewed answer\.<\/p>/);
  assert.match(closed, /class="prep-answer-body" hidden=""/);
  const open = renderToHtml(Card, { ...props, expanded: true });
  assert.match(open, /aria-expanded="true"/);
  assert.doesNotMatch(open, /prep-answer-preview/);
  assert.equal(cardPreview("a ".repeat(200), 20).length, 20);
  assert.equal(defaultExpanded(card), false);
  assert.equal(defaultExpanded({ ...card, dirty: true }), true);
  assert.equal(defaultExpanded(card, true), true, "a warning opens the card");

  const section = code("components/preparation/AnswersSection.jsx");
  assert.match(section, /Expand all/);
  assert.match(section, /Collapse all/);
});

test("final review: links to sections with unsaved changes; documents never 'none' while loading or failed", async () => {
  const application = { id: 3, title: "Intern", company: "Example Co", status: "Preparing", description: "x".repeat(600) };
  const issues = finalReviewIssues({
    application, checklistItems: [], checklistValues: {}, documents: [], missing: [], unsaved: true, now: new Date(2026, 11, 16),
    unsavedSections: [{ id: "cover-letter", label: "Cover letter" }, { id: "answers", label: "AI application answers" }],
    documentsStatus: "error",
  });
  assert.equal(issues[0].kind, "unsaved");
  assert.match(issues[0].text, /Unsaved changes in Cover letter and AI application answers/);
  assert.deepEqual(issues[0].links.map((link) => link.section), ["cover-letter", "answers"]);
  assert.equal(issues[1].kind, "documents-unavailable");

  const Final = await compileComponent(here("components/preparation/FinalReviewSection.jsx"));
  const checklist = { status: "ready", items: [], values: {}, saving: null, setItem: noop, reload: noop };
  const base = { application, checklist, missing: [], answerWarnings: 0, unsaved: false, onOpenSection: noop, onMarkApplied: noop, now: new Date(2026, 11, 16) };
  const loading = renderToHtml(Final, { ...base, materials: { status: "loading", documents: [], reload: noop } });
  assert.match(loading, /Loading saved documents/);
  assert.doesNotMatch(loading, /No documents saved/);
  const failed = renderToHtml(Final, { ...base, materials: { status: "error", error: "Backend offline", documents: [], reload: noop } });
  assert.match(failed, /Saved documents could not be loaded: Backend offline/);
  assert.match(failed, /Try again/);
  assert.doesNotMatch(failed, /No documents saved/);
  const empty = renderToHtml(Final, { ...base, materials: { status: "ready", documents: [], reload: noop } });
  assert.match(empty, /No documents saved for this application/);
  const unsaved = renderToHtml(Final, { ...base, unsaved: true, unsavedSections: [{ id: "answers", label: "AI application answers" }], materials: { status: "ready", documents: [], reload: noop } });
  assert.match(unsaved, /Go to AI application answers/);
  const checklistLoading = renderToHtml(Final, { ...base, checklist: { ...checklist, status: "loading" }, materials: { status: "ready", documents: [], reload: noop } });
  assert.match(checklistLoading, /Loading the checklist/);
  assert.doesNotMatch(checklistLoading, /could not be loaded/);
});

test("documents: actions grouped (edit, copy/export, delete) for phones", () => {
  const source = code("components/preparation/DocumentsSection.jsx");
  assert.match(source, /aria-label="Edit and review"/);
  assert.match(source, /aria-label="Copy and export"/);
  assert.match(source, /prep-action-group is-danger/);
  const css = readFileSync(here("styles/preparation.css"), "utf8");
  assert.match(css, /\.prep-action-group \{\s*display: grid;\s*grid-template-columns: repeat\(2, minmax\(0, 1fr\)\);/);
  assert.match(css, /\.prep-check-na \{\s*grid-column: 2;/, "on phones Not applicable moves under the text");
});

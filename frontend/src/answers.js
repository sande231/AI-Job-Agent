// AI answer drafts for the application form (Phase 2D.4). Pure helpers.
//
// - Drafts come from POST /applications/{id}/form-assistance, only when
//   the user presses "Generate answer drafts" (one AI request).
// - Only the professional questions (DRAFT_FIELDS) become cards; any AI
//   value for a private question is ignored here as in the backend.
// - A card is saved only when the user presses Save; the backend refuses
//   answers that mention private topics.

import { DRAFT_FIELDS, applyAiAnswers, createPanelState, isReadableAnswers, normalizeWarnings } from "./formAssistance.js";
import { findDocument, isDirty } from "./materials.js";

export const ANSWER_FIELDS = DRAFT_FIELDS;

// {ai: {key: text}, warnings: [...]} from the backend's answers.
export function draftsFromAnswers(answers) {
  if (!isReadableAnswers(answers)) {
    return null;
  }
  const state = applyAiAnswers(createPanelState(null), answers);
  const ai = {};
  for (const { key } of ANSWER_FIELDS) {
    if (state.drafts[key].value) ai[key] = state.drafts[key].value;
  }
  const keys = new Set(ANSWER_FIELDS.map((field) => field.key));
  return { ai, warnings: normalizeWarnings(answers.review_warnings).filter((warning) => keys.has(warning.field)) };
}

// Everything a card shows, from what is saved, what the AI drafted in
// this session and what the user typed.
export function answerCard(field, { documents, ai, drafts }) {
  const doc = findDocument(documents, "answer", field.key);
  const draft = drafts?.[field.key] || null;
  const aiText = ai?.[field.key] || "";
  const savedText = doc?.current?.content ?? "";
  // Without a saved answer, the AI draft is the baseline.
  const baseline = doc ? savedText : aiText;
  const text = draft ? draft.text : baseline;
  const dirty = isDirty(draft, baseline);
  // A new AI draft for an answer that is already saved or being edited.
  const suggestion = aiText && (doc || draft) && aiText !== text ? aiText : "";

  let state = "empty";
  if (doc) state = doc.review_state === "reviewed" ? "reviewed" : "saved";
  else if (aiText) state = "ai";

  return { key: field.key, label: field.label, kind: field.kind, doc, text, baseline, dirty, aiText, suggestion, state, unsavedAi: !doc && Boolean(aiText) };
}

export const CARD_STATE_LABELS = {
  empty: { label: "Not started", tone: "neutral" },
  ai: { label: "AI draft - not saved", tone: "warning" },
  saved: { label: "Saved draft", tone: "primary" },
  reviewed: { label: "Reviewed", tone: "success" },
};

// What the card's badge says, and an explanation when a saved state and
// unsaved edits could be confused (e.g. "Reviewed" while the text in the
// editor is no longer the reviewed one).
export function cardStatus(card) {
  const base = CARD_STATE_LABELS[card.state] || CARD_STATE_LABELS.empty;

  if (card.dirty && card.state === "reviewed") {
    return {
      label: "Reviewed version saved",
      tone: "success",
      note: "Your edits below are not saved and have not been reviewed. Save as draft keeps them as a draft; Save as reviewed marks the new text as reviewed.",
    };
  }

  if (card.dirty && card.state === "saved") {
    return { ...base, note: "Your edits below are not saved yet." };
  }

  return { ...base, note: "" };
}

// A short one-line preview for a collapsed card.
export function cardPreview(text, max = 110) {
  const value = String(text ?? "").replace(/\s+/g, " ").trim();
  if (!value) return "";
  return value.length > max ? `${value.slice(0, max - 1).trimEnd()}…` : value;
}

// Cards open by default: those that need attention (unsaved edits, a new
// suggestion, a warning) or are still empty while editable.
export function defaultExpanded(card, hasWarning = false) {
  return Boolean(card.dirty || card.suggestion || card.unsavedAi || hasWarning);
}

// Unsaved work in the answer cards: typed changes, or AI drafts that
// were generated (and paid for) but not saved yet.
export function hasUnsavedAnswers(documents, ai, drafts) {
  return ANSWER_FIELDS.some((field) => {
    const card = answerCard(field, { documents, ai, drafts });
    return card.dirty || card.unsavedAi;
  });
}

// Phase 4D FINAL (qualification safety containment, display): "needs
// confirmation" is said once on the Experience row when the experience is
// related (the tag reads "Related experience — needs confirmation" and the
// sentence goes on without repeating it); a degree the posting asks for that
// the reader could not read says so on the Education row.

import assert from "node:assert/strict";
import { test } from "node:test";

import { checkRows, EXPERIENCE_CONFIRM_TEXT, RELATED_EXPERIENCE_TEXT } from "./localMatch.js";
import { postingRequirements } from "./requirements.js";

const RELATED_SENTENCE =
  "Related experience — needs confirmation. The posting asks for 2+ years of healthcare work; no role in this area was verified.";

test("related experience: the tag says it once and the sentence does not repeat it", () => {
  const [row] = checkRows({ experience: { status: "transferable", needs_confirmation: true, min_years: 2, text: RELATED_SENTENCE } });
  assert.equal(row.confirmText, "Related experience — needs confirmation");
  assert.equal(row.text, "The posting asks for 2+ years of healthcare work; no role in this area was verified.");
  assert.equal(`${row.confirmText} ${row.text}`.match(/needs confirmation/g).length, 1);
  assert.ok(RELATED_EXPERIENCE_TEXT.startsWith(row.confirmText));
});

test("other experience needing confirmation keeps the usual tag and the whole sentence", () => {
  const sentence = "The posting asks for 3+ years; roles whose kind of work is unclear add up to 4 years.";
  const [row] = checkRows({ experience: { status: "meets", needs_confirmation: true, min_years: 3, text: sentence } });
  assert.equal(row.confirmText, EXPERIENCE_CONFIRM_TEXT);
  assert.equal(row.text, sentence);
});

test("a related sentence without the confirmation flag is shown whole", () => {
  const [row] = checkRows({ experience: { status: "not_stated", text: RELATED_SENTENCE } });
  assert.equal(row.needsConfirmation, false);
  assert.equal(row.text, RELATED_SENTENCE);
});

test("a degree that could not be read: the Education row says so and quotes the posting", () => {
  const quote = "Learning Technology degree, and four years of course design experience.";
  const found = postingRequirements({
    skill_classes: { required: [], preferred: [], responsibility: [], company: [], informational: [] },
    education: { level: null, majors: [], status: null, required: "unresolved", evidence: [{ quote, rule: "degree_unresolved" }] },
  });
  const row = found.facts.find((item) => item.key === "degree");
  assert.ok(row, "an Education row");
  assert.match(row.value, /^A degree is named, but this app could not read it; it needs confirmation from the employer$/);
});

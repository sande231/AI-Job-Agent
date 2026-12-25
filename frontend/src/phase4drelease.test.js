// Phase 4D release preparation (F1, matching rules 4d21.6): a role whose duty
// lines alone describe the work is related experience that needs confirmation.
// The backend says so in the experience sentence; the Experience row shows the
// "Related experience — needs confirmation" tag once, whatever the status
// (transferable, or unknown for years of a kind of work that is also a skill).

import assert from "node:assert/strict";
import { test } from "node:test";

import { checkRows, RELATED_EXPERIENCE_TEXT } from "./localMatch.js";

const DUTIES =
  "Related experience — needs confirmation. The posting asks for 3+ years of this kind of work; no relevant employment duration was verified. Your Team Member role (6 years) is work whose duties describe this kind of work; duties alone are not verified experience. This app does not count it as verified experience - whether it counts is the employer's call.";
const SKILL_YEARS =
  "Related experience — needs confirmation. Medical billing: the posting asks for 1+ years. Your resume does not state years for it, and this app does not work out years of a skill from how long a job lasted.";

test("F1: a duty-only role shows the related-experience tag once", () => {
  const [row] = checkRows({ experience: { status: "transferable", needs_confirmation: true, min_years: 3, text: DUTIES } });
  assert.equal(row.needsConfirmation, true);
  assert.equal(row.confirmText, RELATED_EXPERIENCE_TEXT.replace(/\.$/, ""));
  assert.ok(row.text.startsWith("The posting asks for 3+ years"));
  assert.equal(`${row.confirmText} ${row.text}`.match(/needs confirmation/g).length, 1);
  assert.match(row.text, /duties alone are not verified experience/);
});

test("F1: years of a skill-like kind of work name the duty role as related experience, once", () => {
  const [row] = checkRows({ experience: { status: "unknown", needs_confirmation: true, min_years: 1, text: SKILL_YEARS } });
  assert.equal(row.needsConfirmation, true);
  assert.equal(row.confirmText, RELATED_EXPERIENCE_TEXT.replace(/\.$/, ""));
  assert.ok(row.text.startsWith("Medical billing: the posting asks for 1+ years."));
  assert.equal(`${row.confirmText} ${row.text}`.match(/needs confirmation/g).length, 1);
});

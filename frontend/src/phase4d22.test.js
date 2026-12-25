// Phase 4D.2.2: a degree-or-experience requirement has one explanation,
// "Education or experience", on every screen: no Experience row says the
// posting asks for no years beside it; nested, conditional and unresolved
// statements keep the posting's words; a completed degree is not met by one
// in progress (M1); the organisation's and other people's years are never the
// applicant's. The fixture comes from the backend
// (backend/test_phase4d22_qualification.py writes phase4d22_qualification.json).

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

import { QUALIFICATION_ROW, checkRows } from "./localMatch.js";
import { postingRequirements } from "./requirements.js";

const here = (path) => fileURLToPath(new URL(path, import.meta.url));
const fixture = JSON.parse(readFileSync(here("./testing/fixtures/phase4d22_qualification.json"), "utf8"));
const found = (key) => postingRequirements(fixture.postings[key].requirements);
const fact = (key, name) => found(key).facts.find((row) => row.key === name);
const choices = (key) => found(key).choices.map((item) => item.value);
const rows = (who, key) => checkRows(fixture.matches[who][key]);
const WHO = ["degree", "experience", "in_progress"];

test("the fixture is from the Phase 4D.2.2 backend", () => {
  // Phase 4D.2.3 (changed assertion): was "4d21.2"; rules 4d21.3 (qualification accuracy finalization).
  // Phase 4D.2.4 (changed assertion): was "4d21.3"; rules 4d21.4 (qualification safety finalization).
  // Phase 4D FINAL (changed assertion): was "4d21.4"; rules 4d21.5 (qualification safety containment).
  assert.equal(fixture.rules_version, "4d21.5");
  // Phase 4D.2.3 (changed assertion): was "4d21.2"; rules 4d21.3 (qualification accuracy finalization).
  // Phase 4D.2.4 (changed assertion): was "4d21.3"; rules 4d21.4 (qualification safety finalization).
  // Phase 4D FINAL (changed assertion): was "4d21.4"; rules 4d21.5 (qualification safety containment).
  // Phase 4D release preparation (changed assertion): was "4d21.5"; matching rules 4d21.6 (F1).
  assert.equal(fixture.matching_rules, "4d21.6");
  assert.equal(QUALIFICATION_ROW, "Education or experience");
});

test("one explanation: no Experience row contradicts the degree-or-experience requirement", () => {
  for (const who of WHO) {
    const shown = rows(who, "f072");
    assert.equal(shown.find((row) => row.key === "experience"), undefined, `${who}: the years are said once, on the qualification row`);
    const row = shown.find((item) => item.key === "education-0");
    assert.equal(row.name, "Education or experience");
    assert.match(row.text, /^Degree in IT or 3 years of comparable experience\./);
    assert.ok(!/does not ask for a number of years/.test(JSON.stringify(shown)));
  }
  assert.deepEqual(choices("f072"), ["Degree in IT or 3 years of comparable experience."]);
  assert.equal(fact("f072", "years"), undefined);
});

test("a posting with no alternative keeps its Experience row", () => {
  const shown = rows("degree", "ownership");
  assert.equal(fact("ownership", "years"), undefined, "the company's and the veterans' years are not requirements");
  assert.ok(!/50 years|15 years/.test(JSON.stringify(found("ownership").facts)));
  assert.ok(shown.every((row) => row.name !== "Education or experience"));
});

test("A AND (B OR C): the required years stay, the degree has two paths", () => {
  assert.match(fact("nested", "years").value, /^At least 3 years/);
  assert.deepEqual(choices("nested"), ["Bachelor's degree or equivalent experience."]);
});

test("a condition is one requirement with two paths", () => {
  assert.deepEqual(choices("conditional"), ["Degree or 5 years of professional experience."]);
  assert.equal(fact("conditional", "years"), undefined);
});

test("an unresolved statement needs confirmation and is never a gap", () => {
  const [item] = found("unresolved").choices;
  assert.equal(item.value,
    "Education or experience: this app could not interpret this requirement reliably; it needs confirmation from the employer");
  assert.match(item.quote, /two years of experience can stand in for the degree/);
  assert.equal(fact("unresolved", "years"), undefined);
  for (const who of WHO) {
    assert.deepEqual(fixture.matches[who].unresolved.gaps, []);
    const row = rows(who, "unresolved").find((r) => r.key === "education-0");
    assert.match(row.text, /could not interpret this requirement reliably/);
  }
});

test("M1: a completed degree is not met by one in progress, even for an internship", () => {
  const item = fixture.matches.in_progress.completed_intern.education.find((e) => e.topic === "degree");
  assert.notEqual(item.status, "meets");
  const met = fixture.matches.degree.completed_intern.education.find((e) => e.topic === "degree");
  assert.equal(met.status, "meets");
});

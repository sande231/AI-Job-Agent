// Phase 4D.2.1: a degree-or-experience alternative is one requirement, met
// through either path, said in the posting's own terms; unclear wording keeps
// the posting's text and needs confirmation; a student position is not an
// internship. The fixture comes from the backend
// (backend/test_phase4d21_qualification.py writes phase4d21_qualification.json).

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

import { checkRows } from "./localMatch.js";
import { POSTING_LEVELS, STUDENT_POSITION, choiceText, postingRequirements } from "./requirements.js";

const here = (path) => fileURLToPath(new URL(path, import.meta.url));
const fixture = JSON.parse(readFileSync(here("./testing/fixtures/phase4d21_qualification.json"), "utf8"));
const found = (key) => postingRequirements(fixture.postings[key].requirements);
const fact = (key, name) => found(key).facts.find((row) => row.key === name);
const choices = (key) => found(key).choices.map((item) => item.value);
const degreeRow = (who, key) => checkRows({ education: fixture.matches[who][key].education }).find((row) => row.key === "education-0");

test("the fixture is from the Phase 4D.2.1 backend", () => {
  assert.equal(fixture.rules_version, "4d21.1");
  assert.equal(fixture.matching_rules, "4d21.1");
});

test("F072 is one requirement with two paths, never 3 required years", () => {
  assert.deepEqual(choices("f072"), ["Degree in IT or 3 years of comparable experience."]);
  assert.equal(fact("f072", "years"), undefined, "no Experience row: the posting requires no years");
  const everything = JSON.stringify(found("f072"));
  assert.ok(!/At least 3 years/.test(everything));
  assert.match(found("f072").choices[0].quote, /A degree in IT, or 3 years of comparable work experience\./);
});

test("each path is said as the brief asks", () => {
  assert.equal(degreeRow("degree", "f072").text, "Degree in IT or 3 years of comparable experience. Met through your qualifying degree.");
  assert.equal(degreeRow("experience", "f072").text,
    "Degree in IT or 3 years of comparable experience. Met through your comparable experience.");
  assert.equal(degreeRow("unknown", "f072").text,
    "Degree in IT or 3 years of comparable experience. More information is needed to verify either qualification path.");
  for (const who of ["degree", "experience", "unknown"]) {
    assert.equal(degreeRow(who, "f072").name, "Degree or experience");
    assert.deepEqual(fixture.matches[who].f072.gaps, [], "either path met, or information missing: never a gap");
  }
});

test("substitution and combined paths keep their own words", () => {
  assert.deepEqual(choices("substitution"), ["Degree or 4 years of experience."]);
  assert.deepEqual(choices("combined"), ["Master's degree with 2 years of experience or bachelor's degree with 4 years of experience."]);
  assert.equal(fact("substitution", "years"), undefined);
  assert.equal(fact("combined", "years"), undefined);
});

test("a cumulative requirement keeps both parts", () => {
  assert.deepEqual(choices("cumulative"), []);
  assert.equal(fact("cumulative", "years").value, "At least 2 years");
  assert.match(fact("cumulative", "degree").value, /^Bachelor's degree/);
  assert.equal(degreeRow("experience", "cumulative").name, "Degree");
  assert.equal(fixture.matches.experience.cumulative.gaps.length, 1);
});

test("unclear wording keeps the posting's text and needs confirmation", () => {
  const [item] = found("unclear").choices;
  assert.equal(item.value, "Degree or experience: the wording is unclear and needs confirmation from the employer");
  assert.match(item.quote, /Degree and\/or 3 years of relevant experience\./);
  assert.equal(fact("unclear", "years"), undefined);
  assert.match(degreeRow("degree", "unclear").text, /needs confirmation/);
  assert.deepEqual(fixture.matches.degree.unclear.gaps, []);
});

test("a year that would be a plus is preferred, not required", () => {
  assert.equal(fact("preferred_year", "years").value, "1 year preferred, not required");
});

test("a student position is not labelled an internship", () => {
  assert.equal(fact("student", "level").value, STUDENT_POSITION);
  assert.equal(STUDENT_POSITION, "Student position");
  assert.equal(POSTING_LEVELS.intern, "Internship", "a real internship keeps its name");
  assert.ok(!/Internship/.test(JSON.stringify(found("student"))));
});

test("an older response without option details still reads", () => {
  assert.equal(choiceText({ type: "alternative", options: [{ degree: "bachelor" }, { years: 3 }] }),
    "Bachelor's degree or 3 years of experience.");
  assert.equal(choiceText({ type: "alternative", options: [{ degree: "any" }] }), "");
  assert.equal(choiceText({ type: "alternative", options: [{ degree: "unknown_level" }, { years: 3 }] }), "");
});

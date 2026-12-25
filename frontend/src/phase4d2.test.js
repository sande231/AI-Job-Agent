// Phase 4D.2: the level of this opening only (never another role's
// seniority, such as "Our senior engineers earn ..."), where it was stated,
// and years asked for kept apart from years preferred. The fixture comes from
// the backend (backend/test_phase4d2_experience.py writes
// phase4d2_experience.json).

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

import { checkRows } from "./localMatch.js";
import { POSTING_LEVELS, postingRequirements, preferredText } from "./requirements.js";

const here = (path) => fileURLToPath(new URL(path, import.meta.url));
const fixture = JSON.parse(readFileSync(here("./testing/fixtures/phase4d2_experience.json"), "utf8"));
const example = (key) => fixture.examples[key];
const fact = (key, name) => postingRequirements(example(key).requirements).facts.find((row) => row.key === name);
const matchRows = (key) => checkRows({ level_detail: example(key).level_detail, experience: example(key).experience_detail });

test("the fixture is from the Phase 4D.2 backend", () => {
  // Phase 4D.2.1 (changed assertion): was "4d2.1" for both; the backend that
  // writes the fixture now reads and matches alternative qualifications (4d21.1).
  // Phase 4D.2.2 (changed assertion): was "4d21.1" for both (qualification generalisation, 4d21.2).
  // Phase 4D.2.3 (changed assertion): was "4d21.2"; rules 4d21.3 (qualification accuracy finalization).
  // Phase 4D.2.4 (changed assertion): was "4d21.3"; rules 4d21.4 (qualification safety finalization).
  // Phase 4D FINAL (changed assertion): was "4d21.4"; rules 4d21.5 (qualification safety containment).
  assert.equal(fixture.rules_version, "4d21.5");
  // Phase 4D.2.3 (changed assertion): was "4d21.2"; rules 4d21.3 (qualification accuracy finalization).
  // Phase 4D.2.4 (changed assertion): was "4d21.3"; rules 4d21.4 (qualification safety finalization).
  // Phase 4D FINAL (changed assertion): was "4d21.4"; rules 4d21.5 (qualification safety containment).
  // Phase 4D release preparation (changed assertion): was "4d21.5"; matching rules 4d21.6 (F1).
  assert.equal(fixture.matching_rules, "4d21.6");
});

test("the intern posting shows Internship from the title, never Senior", () => {
  const level = fact("intern_bug", "level");
  assert.equal(level.value, "Internship");
  assert.equal(level.note, "from the job title");
  assert.equal(level.quote, "");
  const rows = matchRows("intern_bug");
  const job = rows.find((row) => row.key === "level");
  assert.equal(job.text, "Internship or student - matches your level. Stated in the job title.");
  const everything = JSON.stringify([postingRequirements(example("intern_bug").requirements), rows, example("intern_bug").card]);
  assert.ok(!/Senior/.test(everything), "nothing calls the intern posting senior");
});

test("pairing with senior engineers leaves a graduate role at its own level", () => {
  assert.equal(fact("graduate_pairs_with_seniors", "level").value, "New graduates");
  assert.equal(example("graduate_pairs_with_seniors").card.level.job, "Entry level");
});

test("required years, preferred years and no experience are told apart", () => {
  assert.equal(fact("required_years", "years").value, "At least 3 years (Python 3 years)");
  assert.equal(fact("preferred_years", "years").value, "2 years preferred, not required");
  assert.match(fact("preferred_years", "years").quote, /preferred, not required/);
  assert.equal(matchRows("preferred_years").find((row) => row.key === "experience").text,
    "2 years of experience preferred, not required.");
  assert.equal(fact("no_experience", "years").value, "No experience needed");
  assert.equal(matchRows("no_experience").find((row) => row.key === "experience").text,
    "The posting says no experience is required.");
});

test("other people's years are never shown as the applicant's", () => {
  assert.equal(fact("other_peoples_years", "years"), undefined);
  assert.equal(fact("other_peoples_years", "level").value, "Junior");
});

test("an unclear level says so, and a title range is not a level", () => {
  assert.equal(fact("unclear", "level"), undefined);
  assert.equal(matchRows("unclear").find((row) => row.key === "level").text, "Experience level not clearly stated.");
  assert.equal(fact("range", "level").value, "Not clearly stated (the job title gives a range)");
  assert.equal(matchRows("range").find((row) => row.key === "level").text,
    "Experience level not clearly stated: the job title gives a range.");
});

test("a level the posting states is quoted, and a conflict with the title is listed", () => {
  const level = fact("senior_stated", "level");
  assert.equal(level.value, "Senior");
  assert.match(level.quote, /senior role/);
  assert.equal(level.note, "");
  const found = postingRequirements(example("conflict").requirements);
  assert.equal(found.facts.find((row) => row.key === "level").value, "Junior");
  assert.equal(found.conflicts.length, 1);
  assert.match(JSON.stringify(found.conflicts), /The job title says/);
  // The match details say the same conflict, without choosing for the reader.
  assert.match(matchRows("conflict").find((row) => row.key === "level").text, /The job title says junior, but the posting says senior\./);
});

test("every posting level has a name, and an unknown one shows nothing", () => {
  for (const name of ["intern", "apprentice", "new_grad", "entry", "junior", "mid", "senior", "staff", "lead", "manager", "director"]) {
    assert.ok(POSTING_LEVELS[name], name);
  }
  const unknown = postingRequirements({ skill_classes: {}, experience: { level: "wizard", evidence: [] } });
  assert.equal(unknown.facts.find((row) => row.key === "level"), undefined);
});

test("an older response without the new fields reads as before", () => {
  const old = postingRequirements({ skill_classes: {}, experience: { min_years: null, optional: true, level: "senior", evidence: [] } });
  assert.equal(old.facts.find((row) => row.key === "years").value, "No experience needed");
  assert.equal(old.facts.find((row) => row.key === "level").value, "Senior");
  assert.equal(preferredText({ min_years: 3, preferred_min_years: 5 }), "");
  assert.equal(preferredText({ min_years: null, preferred_min_years: 2, preferred_max_years: 4 }), "2–4 years preferred, not required");
});

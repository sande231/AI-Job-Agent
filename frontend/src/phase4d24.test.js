// Phase 4D.2.4 (D2): a field of study is shown with common abbreviations in
// capitals and other words in title case, never as a lower-case word
// ("Education: Degree in IT", never "Degree in it"), in the posting's
// Education row and in "Either / or" choices alike.

import assert from "node:assert/strict";
import { test } from "node:test";

import { choiceText, fieldName, postingRequirements } from "./requirements.js";

test("abbreviations are capitals, other words title case, capitals kept", () => {
  assert.equal(fieldName("it"), "IT");
  assert.equal(fieldName("cs"), "CS");
  assert.equal(fieldName("hvac technology"), "HVAC Technology");
  assert.equal(fieldName("gis"), "GIS");
  assert.equal(fieldName("ux design"), "UX Design");
  assert.equal(fieldName("human resources"), "Human Resources");
  assert.equal(fieldName("library and information science"), "Library and Information Science");
  assert.equal(fieldName("Library Science"), "Library Science");
  // Not every word is made capitals: "information" and "systems" stay title case.
  assert.equal(fieldName("information systems"), "Information Systems");
  assert.equal(fieldName(""), "");
});

test("the Education row shows the field correctly (was 'Degree in it')", () => {
  const found = postingRequirements({
    skill_classes: { required: [], preferred: [], responsibility: [], company: [], informational: [] },
    education: { level: "any", majors: ["it"], status: "completed", required: "required", evidence: [] },
  });
  const row = found.facts.find((item) => item.key === "degree");
  assert.ok(row, "an Education row");
  assert.match(row.value, /Degree in IT/);
  assert.doesNotMatch(row.value, /in it\b/);
});

test("an Either / or choice shows the field correctly", () => {
  const text = choiceText({
    type: "alternative",
    options: [{ degree: "associate" }, { years: 2 }],
    option_details: [{ fields: ["hvac technology"] }, { kind: null }],
  });
  assert.match(text, /HVAC Technology/);
});

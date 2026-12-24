// Phase 3G.2: the screenshot corrections, checked without a browser.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

import { itemKind } from "./careerInsights.js";
import { profileHints, unknownGroups } from "./localMatch.js";
import { materialWarningText } from "./materials.js";
import { compileComponent, renderToHtml } from "./testing/compileComponent.js";

const here = (path) => fileURLToPath(new URL(path, import.meta.url));
const read = (path) => readFileSync(here(path), "utf8");
const text = (html) => html.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim();
const fixture = JSON.parse(read("./testing/fixtures/matching_3e.json"));

const CONFIRM = "Your required technical skills are supported. The employer may still need to confirm whether your previous experience meets the requirement.";

test("3G.2 A: supported skills next to unresolved experience never say every requirement is shown", async () => {
  const Guidance = await compileComponent(here("components/discover/LocalGuidance.jsx"));
  const base = { skill_gaps: [{ class: "required", kind: "evidence", text: "QuickBooks" }], next_steps: [] };
  const open = text(renderToHtml(Guidance, { guidance: { ...base, requirements_status: { key: "experience_to_confirm", text: CONFIRM } } }));
  assert.match(open, /Your required technical skills are supported\. The employer may still need to confirm/);
  assert.doesNotMatch(open, /Every required/);
  assert.doesNotMatch(open, /Every requirement/);
  const done = text(renderToHtml(Guidance, { guidance: { ...base, requirements_status: { key: "all_shown", text: "Every required skill the posting names is shown in your work, projects or studies." } } }));
  assert.match(done, /Every required skill the posting names is shown/);
  // An older backend without requirements_status: the narrower sentence (skills, not "every requirement").
  assert.match(text(renderToHtml(Guidance, { guidance: base })), /Every required skill the posting names/);
  for (const file of ["components/discover/LocalGuidance.jsx", "components/discover/LocalMatch.jsx", "localMatch.js", "careerInsights.js"]) {
    assert.doesNotMatch(read(`./${file}`), /Every requirement the posting names is shown/, file);
  }
});

test("3G.2 A: with skill gaps open, the experience note sits after the gaps", async () => {
  const Guidance = await compileComponent(here("components/discover/LocalGuidance.jsx"));
  const html = renderToHtml(Guidance, {
    guidance: {
      skill_gaps: [{ class: "required", kind: "insufficient", text: "Docker", label: "Not shown", step: "Add an example." }],
      requirements_status: { key: "experience_gap", text: "The years of experience the posting asks for are not shown in your profile - see the gaps above." },
    },
  });
  assert.match(html, /lg-experience-note/);
  assert.ok(html.indexOf("Docker") < html.indexOf("lg-experience-note"));
});

test("3G.2 B: unknowns come in kinds - not stated, unable to verify, experience to confirm - without repeats", () => {
  const raw = {
    unknown_groups: [
      { key: "not_stated", title: "Not stated in the posting", items: ["The posting does not say where the job is."] },
      { key: "unable_to_verify", title: "Unable to verify", items: ["Education requirement could not be read"] },
      { key: "experience", title: "Experience needs confirmation", items: ["3+ years asked for"], shown_with: "experience" },
    ],
  };
  assert.deepEqual(unknownGroups(raw).map((g) => g.title), ["Not stated in the posting", "Unable to verify", "Experience needs confirmation"]);
  // The experience row already says it: no second warning.
  assert.deepEqual(unknownGroups(raw, { experienceShown: true }).map((g) => g.key), ["not_stated", "unable_to_verify"]);
  assert.deepEqual(unknownGroups(raw, { hide: ["Education requirement could not be read"] }).map((g) => g.key), ["not_stated", "experience"]);
  // An older backend: its single list is "Unable to verify", never "not stated", and the vague experience line is dropped.
  const old = unknownGroups({ unknowns: ["Experience could not be compared exactly", "Location unclear"] });
  assert.deepEqual(old, [{ key: "unable_to_verify", title: "Unable to verify", shownWith: "", items: ["Location unclear"] }]);
  // The real backend response (fixture) carries the groups.
  const withGroups = Object.values(fixture.details).filter((detail) => Array.isArray(detail.unknown_groups) && detail.unknown_groups.length);
  // Phase 4D.2.3 (changed assertion): was >= 2, one of them an "Experience needs confirmation" group. In the regenerated
  // fixture that detail (a student with no work history, asked for 3+ years of payroll) is a gap - "your profile
  // shows no work history", as for general years since 3G.2 - so only the "not stated" group remains; the experience
  // group is checked with the response shape above.
  assert.ok(withGroups.length >= 1);
  assert.ok(withGroups.every((detail) => detail.unknown_groups.every((g) => g.title && Array.isArray(g.items))));
});

test("3G.2 C: one combined warning for changed material, keeping the specific skill", () => {
  const both = materialWarningText(["profile", "privacy"], ["Flask"]);
  assert.match(both, /^Since this version was written, /);
  assert.match(both, /It names Flask - a skill you have since left out of matching\./);
  assert.match(both, /Review or remove it before using it\. Your edits and earlier versions are kept; nothing was changed automatically\.$/);
  assert.equal((both.match(/Review/g) || []).length, 1, "one call to action");
  assert.match(materialWarningText(["job"], []), /changed\. Review it before using it\./);
  assert.match(materialWarningText([], ["Flask", "Terraform"]), /names Flask and Terraform - skills/);
  assert.equal(materialWarningText([], []), "");
  assert.equal(materialWarningText(["unknown"], null), "");
  for (const file of ["components/preparation/CoverLetterSection.jsx", "components/preparation/DocumentsSection.jsx"]) {
    const source = read(`./${file}`);
    assert.doesNotMatch(source, /outdatedText\(|leftOutSkillsText\(/, `${file}: no second, separate warning`);
  }
});

test("3G.2 D: required and optional AI items look different; learning only where a skill is not shown", () => {
  assert.deepEqual(itemKind("required_to_review", { requirement_results: ["none"] }), { tag: "Required", tone: "required", text: "AI suggestion · learning opportunity" });
  assert.deepEqual(itemKind("preferred_to_review", { requirement_results: ["supported"] }), { tag: "Optional", tone: "optional", text: "AI suggestion" });
  assert.deepEqual(itemKind("next_steps", { requirement_results: ["none"] }), { tag: "", tone: "", text: "AI suggestion" });
  assert.deepEqual(itemKind("fit", {}), { tag: "", tone: "", text: "AI suggestion" });
  const css = read("./styles/discover.css");
  assert.match(css, /\.ci-need\.is-required\s*\{[^}]*background/);
  assert.match(css, /\.ci-need\.is-optional\s*\{[^}]*dashed/);
});

test("3G.2: what would make the comparison more reliable is listed, never as something you lack", async () => {
  assert.deepEqual(profileHints({ profile_hints: ["Add the ones you have: Scheduling.", "", 3] }), ["Add the ones you have: Scheduling."]);
  assert.deepEqual(profileHints({}), []);
  const withHints = Object.values(fixture.details).filter((detail) => profileHints(detail).length);
  assert.ok(withHints.length >= 1);
  for (const detail of withHints) {
    for (const hint of profileHints(detail)) assert.doesNotMatch(hint, /\byou lack|you are missing|you do not have/i);
  }
  assert.match(read("./components/discover/LocalMatch.jsx"), /What would make this comparison more reliable/);
});

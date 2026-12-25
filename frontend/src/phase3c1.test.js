// Phase 3C.1: the richer posting reading in "What the posting asks for".
// The input is the backend's real response for a synthetic posting
// (testing/fixtures/requirements_3c1.json). No backend calls.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

import { toListJob } from "./discovery.js";
import { choiceText, durationText, payText, postingRequirements, requirementsSummary } from "./requirements.js";
import { compileComponent, renderToHtml } from "./testing/compileComponent.js";

const here = (path) => fileURLToPath(new URL(path, import.meta.url));
const fixture = JSON.parse(readFileSync(here("./testing/fixtures/requirements_3c1.json"), "utf8"));
const REQUIREMENTS = fixture.requirements;
const noop = () => {};
const idle = { busy: false, message: "", error: "", run: noop };

function job(overrides = {}) {
  return {
    id: 21,
    title: "Data Engineer",
    company: "Example Harbor Analytics",
    location: "Baltimore, MD",
    description: fixture.posting,
    job_url: "https://jobs.example.com/21",
    source: "Adzuna",
    match_score: 64,
    status: "Discovered",
    analysis_status: "complete",
    analysis_state: "valid",
    match_category: "moderate",
    matching_skills: ["Python"],
    missing_skills: ["Kafka"],
    score_breakdown: { technical_skills: 26, experience_projects: 16, education: 12, role_relevance: 6, preferred_qualifications: 4 },
    requirements: REQUIREMENTS,
    ...overrides,
  };
}

// ---------------------------------------------------------------- data

test("3C.1 requirements: classes, choices, facts, eligibility and conflicts are read from the response", () => {
  const found = postingRequirements(REQUIREMENTS);

  assert.deepEqual(found.required.map((item) => item.skill), ["Python", "SQL", "Spark", "Databricks"]);
  assert.deepEqual(found.preferred.map((item) => item.skill), ["Kafka"]);
  assert.deepEqual(found.responsibility.map((item) => item.skill), ["Data Pipelines", "Airflow", "dbt", "Snowflake"]);
  assert.deepEqual(found.other.map((item) => item.skill), ["AWS"]);
  // Phase 3G: a skill "or" group is one required qualification (shown with
  // the others); "Either / or" keeps the degree-or-experience alternative.
  // Phase 4D.2.1 (changed assertion): was "Bachelor's degree or equivalent experience" (no full stop); a
  // degree-or-experience alternative is now said as one sentence, as the brief writes it.
  assert.deepEqual(found.choices.map((item) => item.value), ["Bachelor's degree or equivalent experience."]);
  assert.deepEqual(found.requiredQualifications.map((item) => item.value), ["Spark or Databricks", "Python", "SQL"]);
  assert.equal(requirementsSummary(found), "3 required (4 technologies) · 1 preferred · 1 unclear point");
  const facts = Object.fromEntries(found.facts.map((fact) => [fact.key, fact.value]));
  assert.equal(facts.years, "At least 3 years (Python 3 years, SQL 3 years)");
  // Phase 4D.2.4 (changed assertion): was "... in computer science ..."; a field is shown in title case with
  // abbreviations in capitals (D2: "Degree in IT", never "Degree in it").
  assert.equal(facts.degree, "Bachelor's degree in Computer Science — or equivalent experience");
  assert.equal(facts.employment, "Full-time");
  assert.equal(facts.arrangement, "Hybrid (2 days a week in the office)");
  assert.equal(facts["where-0"], "Must be in Maryland");
  // The sponsorship contradiction is quoted in full in the "Unclear" note only.
  const sponsorship = found.eligibility.find((row) => row.key === "sponsorship");
  assert.equal(sponsorship.quote, "");
  assert.match(sponsorship.note, /Unclear or contradictory/);
  // Phase 4C: "$" alone does not state the currency (rules 3c1.2 read it as USD).
  assert.equal(facts["pay-0"], "$115,000 – $135,000 per year (currency not stated)");
  assert.deepEqual(found.eligibility.map((row) => row.value), [
    "Work authorization required",
    "Contradicts itself about visa sponsorship",
  ]);
  assert.equal(found.conflicts.length, 1);
  assert.deepEqual(found.ignored.negated, ["Angular"]);
  assert.equal(found.ignored.keywordLists, 1);
  // Phase 3G: counted as qualifications (was "4 required", the technologies).
});

test("3C.1 requirements: quotes are the posting's exact words and headings stay separate", () => {
  const found = postingRequirements(REQUIREMENTS);
  const python = found.required.find((item) => item.skill === "Python");

  assert.equal(python.heading, "Requirements");
  assert.ok(!python.quote.includes("Requirements"));
  for (const item of [...found.required, ...found.preferred, ...found.responsibility, ...found.choices, ...found.facts]) {
    if (item.quote) assert.ok(fixture.posting.includes(item.quote), item.quote);
  }
});

test("3C.1 requirements: pay, durations and choices read naturally and never guess", () => {
  assert.equal(payText({ kind: "salary", min: 25, max: 25, period: "hour", currency: "USD" }), "$25 per hour");
  assert.equal(payText({ kind: "salary", min: 35000, max: 35000, period: "year", currency: "GBP" }), "£35,000 per year");
  assert.equal(payText({ kind: "salary", min: 4000, max: 4000, period: "month", currency: "EUR" }), "€4,000 per month");
  assert.equal(payText({ kind: "stipend", min: 8000, max: 8000, period: "total", currency: "USD" }), "$8,000 stipend in total");
  assert.equal(payText({ kind: "salary", min: 45, max: 55, period: "hour", currency: null }), "45 – 55 per hour (currency not stated)");
  assert.equal(payText({ kind: "unpaid" }), "Unpaid");
  assert.equal(payText({ kind: "salary", min: 150000, max: 180000, period: "year", currency: "USD", location: "Austin" }),
    "Austin: $150,000 – $180,000 per year");
  assert.equal(payText({ kind: "salary", min: "lots" }), "");
  assert.equal(durationText(0.5), "6 months");
  assert.equal(durationText(1.5), "18 months");
  assert.equal(durationText(1), "1 year");
  assert.equal(durationText(-3), "");
  const range = postingRequirements({ skill_classes: {}, experience: { min_years: 2, max_years: 4, evidence: [] } });
  assert.equal(range.facts[0].value, "2–4 years");
  assert.equal(choiceText({ type: "at_least", min: 2, items: ["Python", "Java", "C++"] }), "At least 2 of Python, Java and C++");
  assert.equal(
    choiceText({ type: "all", items: ["Python", { type: "any", items: ["React", "Angular"] }] }),
    "Python and one of React or Angular"
  );
  // Phase 4D.2.1 (changed assertion): was "3 years of experience or Master's degree"; one sentence, with the
  // degree in lower case after the first path ("Degree in IT or 3 years of comparable experience.").
  assert.equal(choiceText({ type: "alternative", options: [{ years: 3 }, { degree: "master" }] }), "3 years of experience or master's degree.");
  assert.equal(choiceText({ type: "unknown" }), "");
});

test("3C.1 requirements: a sentence with several facts is quoted once, and countries read naturally", () => {
  const quote = "Remote, open to candidates in the United States.";
  const evidence = { quote, rule: "remote" };
  const found = postingRequirements({
    skill_classes: {},
    location: {
      arrangements: ["Remote"],
      evidence: [evidence],
      restrictions: [{ kind: "country", value: "United States", evidence: { quote, rule: "country_restriction" } }],
    },
  });
  assert.deepEqual(found.facts.map((fact) => [fact.value, fact.quote, fact.note]), [
    ["Remote", quote, ""],
    ["Must be in the United States", "", "same sentence as above"],
  ]);
});

test("3C.1 requirements: employment quotes the description when it says so, and eligibility quotes a sentence once", () => {
  const sentence = "Must be a U.S. citizen and able to obtain a Secret clearance.";
  const found = postingRequirements({
    skill_classes: {},
    employment_types: [
      { value: "Internship", source: "title", evidence: null },
      { value: "Part-time", source: "description", evidence: { quote: "Part-time.", rule: "employment_type" } },
    ],
    eligibility: {
      citizenship_required: true,
      clearance: "Secret (must be able to obtain)",
      statements: [
        { topic: "citizenship", evidence: { quote: sentence } },
        { topic: "clearance", evidence: { quote: sentence } },
      ],
    },
  });
  assert.deepEqual([found.facts[0].value, found.facts[0].quote, found.facts[0].note], ["Internship, Part-time", "Part-time.", ""]);
  assert.deepEqual(found.eligibility.map((row) => [row.value, row.quote, row.note]), [
    ["Citizenship required", sentence, ""],
    ["Security clearance: Secret (must be able to obtain)", "", "same sentence as above"],
  ]);
});

test("3C.1 requirements: a malformed response is shown only as far as it is valid", () => {
  const found = postingRequirements({
    skill_classes: { required: [{ skill: "Go", evidence: { quote: "Go" } }, null, { skill: "" }], preferred: "x" },
    groups: [{ type: "any", items: "x" }, null],
    experience: { min_years: -3 },
    education: { level: "diploma" },
    compensation: [{ kind: "salary", min: null, max: null }],
    location: { arrangements: "Remote", restrictions: [{ kind: "planet", value: "Mars" }] },
    eligibility: { statements: [{ topic: "astrology" }] },
    conflicts: [{ kind: "x" }],
  });

  assert.deepEqual(found.required.map((item) => item.skill), ["Go"]);
  assert.deepEqual(found.preferred, []);
  assert.deepEqual(found.choices, []);
  assert.deepEqual(found.facts, []);
  assert.deepEqual(found.eligibility, []);
  assert.deepEqual(found.conflicts, []);
  assert.equal(postingRequirements({ skill_classes: {} }).empty, true);
});

test("3C.1 requirements: the list entry and the score are unchanged", () => {
  const withRequirements = toListJob(job(), "recommended");
  const without = toListJob(job({ requirements: undefined }), "recommended");

  for (const key of ["score", "state", "matchingSkills", "missingSkills", "skills", "status", "employment", "salary"]) {
    assert.deepEqual(withRequirements[key], without[key], key);
  }
});

// ---------------------------------------------------------------- screen

const JobDetailsPanel = await compileComponent(here("./components/discover/JobDetailsPanel.jsx"));

test("3C.1 details: the section shows duties, choices, facts, eligibility and the contradiction", () => {
  const html = renderToHtml(JobDetailsPanel, { job: job(), tab: "recommended", reanalyze: idle });

  assert.match(html, /What the posting asks for/);
  assert.match(html, /Used in the work/);
  assert.match(html, /Either \/ or/);
  assert.match(html, /Required qualifications/);
  assert.match(html, /One of: <\/span>Spark or Databricks/);
  assert.match(html, /4 technologies named; one of several options counts once\./);
  assert.match(html, /Under “Requirements”/);
  assert.match(html, /“Experience with Spark or Databricks”/);
  assert.match(html, /Must be in Maryland/);
  assert.match(html, /\$115,000 – \$135,000 per year/);
  assert.match(html, /Eligibility the posting states/);
  assert.match(html, /Work authorization required/);
  assert.match(html, /does not judge whether it applies to you/);
  assert.match(html, /Unclear or contradictory/);
  assert.match(html, /“Visa sponsorship is available for exceptional candidates\.”/);
  assert.match(html, /Not counted as requirements: a keyword or tag list/);

  // The description itself is shown elsewhere in the panel; inside this
  // section the tag list and the bonus are not presented as requirements.
  const section = html.slice(html.indexOf("What the posting asks for"), html.indexOf("does not change the"));
  assert.ok(section.length > 0);
  assert.doesNotMatch(section, /Tags: Python Java/);
  // The pay sentence is quoted whole, but the bonus is not read as pay.
  const pay = postingRequirements(REQUIREMENTS).facts.filter((fact) => fact.label === "Pay");
  assert.deepEqual(pay.map((fact) => fact.value), ["$115,000 – $135,000 per year (currency not stated)"]);
});

test("3C.1 details: eligibility is not shown twice for a saved job", () => {
  const saved = job({
    status: "Saved",
    eligibility: [{ topic: "work_authorization", quote: "Applicants must be authorized to work in the United States." }],
  });
  const html = renderToHtml(JobDetailsPanel, { job: saved, tab: "saved", reanalyze: idle });
  assert.doesNotMatch(html, /Eligibility stated in the posting/);
  assert.match(html, /Eligibility the posting states/);
});

test("3C.1 details: a cut-off posting says only its first part was read", () => {
  const html = renderToHtml(JobDetailsPanel, {
    job: job({ requirements: { ...REQUIREMENTS, truncated: true } }),
    tab: "recommended",
    reanalyze: idle,
  });
  assert.match(html, /only its first part was read/);
});

test("3C.1 details: the section still makes no request", () => {
  const source = readFileSync(here("./components/discover/PostingRequirements.jsx"), "utf8");
  assert.doesNotMatch(source, /apiRequest|fetch\(|useEffect/);
});

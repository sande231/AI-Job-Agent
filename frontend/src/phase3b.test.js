// Phase 3B: analysis states on screen - not enough information,
// unverified claims, outdated analyses, the "Other saved" tab, the
// posting's own eligibility statements, and the Dashboard's outdated
// marker. Synthetic data only; nothing here calls the backend.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

import { analysisNotice, checkNotes } from "./analysis.js";
import {
  MIN_MATCH_OPTIONS,
  TABS,
  analysisState,
  filterJobs,
  isSavedTab,
  savedTabFor,
  sortJobs,
  stateCategory,
  toListJob,
  toListJobs,
} from "./discovery.js";
import { compileComponent, renderToHtml } from "./testing/compileComponent.js";

const here = (path) => fileURLToPath(new URL(path, import.meta.url));
const read = (path) => readFileSync(here(path), "utf8");
const noop = () => {};
const BREAKDOWN = { technical_skills: 30, experience_projects: 18, education: 12, role_relevance: 7, preferred_qualifications: 5 };

function job(overrides = {}) {
  return {
    id: 7,
    title: "Data Intern",
    company: "Example Analytics",
    location: "Remote",
    description: "Build SQL reports for the sales group.",
    job_url: "https://jobs.example.com/7",
    source: "Adzuna",
    match_score: 72,
    status: "Discovered",
    analysis_status: "complete",
    analysis_state: "valid",
    match_label: "Strong match",
    score_breakdown: BREAKDOWN,
    matching_skills: ["SQL"],
    missing_skills: ["Tableau"],
    strengths: [],
    gaps: [],
    improvement_suggestions: [],
    recommendation: "Apply.",
    explanation: "SQL matches.",
    analyzed_at: "2026-12-15T10:00:00+00:00",
    analysis_model: "fake-model",
    analysis_outdated: false,
    outdated_reasons: [],
    analysis_checks: { version: "3b.1", reliable: true, injection_suspected: false, claims: [], removed_missing: [], removed_sentences: [] },
    eligibility_statements: [],
    preference_fit: {},
    posting_facts: {},
    ...overrides,
  };
}

const INSUFFICIENT = job({
  id: 8,
  title: "Software Intern",
  description: "Software intern. Apply now.",
  match_score: null,
  status: "Needs review",
  analysis_status: "none",
  analysis_state: "insufficient_information",
  match_label: null,
  score_breakdown: {},
  matching_skills: [],
  missing_skills: [],
  analyzed_at: null,
  analysis_checks: null,
  analysis_issue: { kind: "insufficient_information", reason: "The description is too short to say what the job involves or requires." },
});

const UNVERIFIED = job({
  id: 9,
  status: "Needs review",
  analysis_state: "unverified",
  match_label: null,
  matching_skills: ["Python"],
  analysis_checks: {
    version: "3b.1",
    reliable: false,
    injection_suspected: false,
    claims: [
      { skill: "Python", status: "verified" },
      { skill: "Kubernetes", status: "unverified" },
      { skill: "PostgreSQL", status: "related", related_to: ["SQL"] },
    ],
    removed_missing: [],
    removed_sentences: [{ field: "explanation", reason: "personal_assumption" }],
  },
});

const OUTDATED = job({
  id: 10,
  analysis_state: "outdated",
  analysis_outdated: true,
  outdated_reasons: ["resume_changed", "analysis_rules_changed"],
});

const OUTDATED_HIGH = job({ id: 11, title: "B", match_score: 90, analysis_state: "outdated", analysis_outdated: true, outdated_reasons: ["job_description_changed"] });

// ---------------------------------------------------------------- tabs and states

test("saved jobs are split into Recommended and Other saved by status", () => {
  assert.deepEqual(TABS.map((tab) => tab.id), ["recommended", "other", "live", "skipped"]);
  assert.equal(savedTabFor("Discovered"), "recommended");
  assert.equal(savedTabFor("Review"), "recommended");
  assert.equal(savedTabFor("Needs review"), "other");
  assert.equal(savedTabFor("Low match"), "other");
  assert.equal(savedTabFor("Saved"), null);
  assert.ok(isSavedTab("other") && isSavedTab("recommended") && !isSavedTab("live"));
});

test("min-match filter choices follow the score policy", () => {
  assert.deepEqual(MIN_MATCH_OPTIONS, [0, 55, 70, 80, 90]);
});

test("an untrusted or missing score is never shown, ranked or filtered as a score", () => {
  const items = toListJobs([job(), INSUFFICIENT, UNVERIFIED], "recommended");

  assert.deepEqual(items.map((item) => item.score), [72, null, null]);
  assert.equal(items[2].savedScore, 72, "kept for the record, not shown as a match");
  const sorted = sortJobs(items, "match-desc").map((item) => item.id);
  assert.equal(sorted[0], 7, "the trusted score ranks first; the others follow, unranked");
  assert.deepEqual(new Set(sorted.slice(1)), new Set([8, 9]));
  assert.deepEqual(filterJobs(items, { minMatch: 55 }).map((item) => item.id), [7]);
});

test("score sorts rank current analyses before outdated ones, as the Dashboard does", () => {
  const items = toListJobs([job({ id: 1, title: "A", match_score: 60 }), OUTDATED_HIGH, job({ id: 3, title: "C", match_score: 72 }), INSUFFICIENT], "recommended");

  assert.deepEqual(sortJobs(items, "match-desc").map((item) => item.id), [3, 1, 11, 8]);
  assert.deepEqual(sortJobs(items, "match-asc").map((item) => item.id), [1, 3, 11, 8]);
});

test("each state has its own label and never a normal match label when it cannot be trusted", () => {
  assert.equal(stateCategory("insufficient_information", null).label, "Not enough information");
  assert.equal(stateCategory("unverified", null).label, "Unverified claims", "not a second \"Needs review\" next to the status");
  assert.equal(stateCategory("failed", null).label, "Analysis failed");
  assert.equal(stateCategory("outdated", 72).label, "Strong match");
  assert.equal(stateCategory("valid", 54).label, "Low match");
  assert.equal(stateCategory("not_analyzed", null).label, "Not analyzed");
});

test("older responses without analysis_state still get a safe state", () => {
  assert.equal(analysisState({ analysis_status: "none" }), "not_analyzed");
  assert.equal(analysisState({ analysis_status: "score_only", match_score: 60 }), "outdated");
  assert.equal(analysisState({ analysis_status: "complete", score_breakdown: BREAKDOWN, analysis_outdated: true }), "outdated");
  assert.equal(analysisState({ analysis_status: "complete", score_breakdown: BREAKDOWN }), "valid");
});

test("claims that were not counted are listed by kind", () => {
  const item = toListJob(UNVERIFIED, "other");

  assert.deepEqual(item.unverifiedClaims, ["Kubernetes"]);
  assert.deepEqual(item.relatedClaims, [{ skill: "PostgreSQL", relatedTo: ["SQL"] }]);
  assert.equal(item.removedAssumptions, 1);
});

// ---------------------------------------------------------------- notices

test("plain-language notices for each state", () => {
  assert.match(analysisNotice(INSUFFICIENT).text, /This job description does not contain enough information for a reliable match\./);
  assert.match(analysisNotice(INSUFFICIENT).text, /No AI request was made/);
  assert.match(analysisNotice(UNVERIFIED).text, /Some claims could not be verified against your profile/);
  assert.match(analysisNotice(OUTDATED).text, /Your resume has changed since this analysis\. This analysis was made with earlier matching rules\./);
  assert.equal(analysisNotice(job()), null, "a valid, current analysis needs no notice");
});

test("check notes: suspected instructions and removed assumptions", () => {
  const notes = checkNotes({ analysis_checks: { injection_suspected: true, removed_sentences: [{}] } });

  assert.deepEqual(notes.map((note) => note.kind), ["injection", "assumptions"]);
  assert.match(notes[0].text, /looks like instructions to an AI/);
  assert.doesNotMatch(notes.map((note) => note.text).join(" "), /\d+%|accura|confiden/i);
  assert.deepEqual(checkNotes(job()), []);
});

// ---------------------------------------------------------------- components

const JobDetailsPanel = await compileComponent(here("./components/discover/JobDetailsPanel.jsx"));
const JobListItem = await compileComponent(here("./components/discover/JobListItem.jsx"));
const TopJobs = await compileComponent(here("./components/dashboard/TopJobs.jsx"));
const idle = { busy: false, message: "", error: "", run: noop };

test("details: not enough information shows no score and no reanalyze button, and keeps the posting", () => {
  const html = renderToHtml(JobDetailsPanel, { job: INSUFFICIENT, tab: "other", reanalyze: idle });

  assert.match(html, /aria-label="Match score: not enough information"/);
  assert.match(html, /does not contain enough information for a reliable match/);
  assert.doesNotMatch(html, /Uses AI credits/);
  assert.match(html, /Software intern\. Apply now\./);
  assert.match(html, /The posting does not say enough about the job to compare skills\./);
  assert.doesNotMatch(html, /Get the full analysis/);
  assert.doesNotMatch(html, /Low match/);
});

test("details: unverified claims are shown, the score is not", () => {
  const html = renderToHtml(JobDetailsPanel, { job: UNVERIFIED, tab: "other", reanalyze: idle });

  assert.match(html, /Needs review/);
  assert.match(html, /aria-label="Match score: unverified claims"/);
  assert.match(html, /Unverified AI claims/);
  assert.match(html, /Kubernetes/);
  assert.match(html, /Related evidence \(not counted as a match\)/);
  assert.match(html, /your profile shows SQL/);
  assert.match(html, /personal circumstances/);
  assert.doesNotMatch(html, /72<small>/);
  // Phase 3F (Decision 3): no reanalysis offered; the warning stays.
  assert.doesNotMatch(html, />Reanalyze</);
});

test("details: the posting's eligibility statements are quoted, never assessed", () => {
  const html = renderToHtml(JobDetailsPanel, {
    job: job({ eligibility_statements: [{ topic: "sponsorship", quote: "We are unable to sponsor visas for this role." }] }),
    tab: "recommended",
    reanalyze: idle,
  });

  assert.match(html, /Eligibility stated in the posting/);
  assert.match(html, /Visa sponsorship/);
  assert.match(html, /We are unable to sponsor visas for this role\./);
  assert.match(html, /does not assess whether it applies to you/);
});

// Phase 3F (Decision 3): reanalysis is retired; its successor (AI career
// insights) keeps the earlier result when a new request fails.
test("details: a failed AI request keeps the earlier result", () => {
  const source = read("./components/discover/CareerInsights.jsx");
  assert.match(source, /AI career insights failed\./);
  assert.match(source, /insight \? " Your earlier insights were kept\." : ""/);
  assert.doesNotMatch(read("./components/discover/JobDetailsPanel.jsx"), /reanalyze/i);
});

test("list row: one state label, an outdated note, no repeated badges", () => {
  const outdated = renderToHtml(JobListItem, { job: toListJob(OUTDATED, "recommended"), selected: false, onSelect: noop, now: new Date("2026-12-17") });
  const insufficient = renderToHtml(JobListItem, { job: toListJob(INSUFFICIENT, "other"), selected: false, onSelect: noop, now: new Date("2026-12-17") });

  assert.match(outdated, /Outdated analysis/);
  assert.equal((outdated.match(/Outdated analysis/g) || []).length, 1);
  assert.match(insufficient, /Not enough information/);
  assert.match(insufficient, /Needs review/);
  assert.doesNotMatch(insufficient, /\d+%/);
});

test("dashboard: an outdated top job is marked and uses the same label", () => {
  const html = renderToHtml(TopJobs, {
    jobs: [
      { id: 1, title: "Current", company: "Example Co", match_score: 72, match_label: "Strong match", analysis_outdated: false, status: "Discovered" },
      { id: 2, title: "Older", company: "Example Co", match_score: 90, match_label: "Strong match", analysis_outdated: true, status: "Discovered" },
    ],
    onViewJob: noop,
    onDiscover: noop,
  });

  // Phase 3F: "Outdated AI analysis - kept for reference" (no reanalysis).
  assert.equal((html.match(/Outdated AI analysis/g) || []).length, 1);
  assert.doesNotMatch(html, /reanalyze/i);
  assert.equal((html.match(/Strong match/g) || []).length, 2);
});

test("a job moved by a reanalysis is announced in the details view on narrow screens too", async () => {
  const { readFileSync } = await import("node:fs");
  const page = readFileSync(here("./pages/DiscoverJobsPage.jsx"), "utf8");
  const css = readFileSync(here("./styles/discover.css"), "utf8");

  // Same text as the page summary, shown only for the job that moved.
  assert.match(page, /setMoved\(\{ key, text \}\)/);
  assert.match(page, /moved\.key === selected\?\.key/);
  // Hidden where the page summary is visible, so it is never said twice.
  assert.match(css, /@media \(min-width: 1200px\) \{\s*\.discover-move-notice \{\s*display: none;/);
});

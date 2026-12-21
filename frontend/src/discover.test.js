// Discover Jobs (Phase 2B): list building, search, filters, sorting,
// display helpers, stale-response protection, state memory, and the
// list / details components. Synthetic data only.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

import {
  DEFAULT_FILTERS,
  activeFilterChips,
  analysisKind,
  breakdownRows,
  defaultSort,
  descriptionBlocks,
  discoverySummary,
  effectiveSort,
  filterJobs,
  filterOptions,
  formatSalary,
  matchCategory,
  postingAge,
  preferenceSummary,
  skipReasonKind,
  sortJobs,
  sortOptions,
  toListJob,
  toListJobs,
  toggleValue,
} from "./discovery.js";
import { getDiscoveryState, resetDiscoveryState, saveDiscoveryState } from "./discoveryStore.js";
import { recall, remember, restoreScroll } from "./pageMemory.js";
import { compileComponent, renderToHtml } from "./testing/compileComponent.js";
import { acceptsResponse } from "./useSavedJob.js";

const here = (path) => fileURLToPath(new URL(path, import.meta.url));
const read = (path) => readFileSync(here(path), "utf8");
const noop = () => {};

const BREAKDOWN = { technical_skills: 34, experience_projects: 21, education: 13, role_relevance: 8, preferred_qualifications: 8 };
const fit = (statuses) =>
  Object.fromEntries(Object.entries(statuses).map(([key, status]) => [key, { status, detail: `${key} ${status}` }]));

function savedJob(overrides = {}) {
  return {
    id: 1,
    title: "Backend Platform Intern",
    company: "Example Cloud",
    location: "Baltimore, MD",
    description: "Build APIs.",
    job_url: "https://example.com/jobs/1",
    source: "Adzuna",
    match_score: 84,
    status: "Discovered",
    analysis_status: "complete",
    score_breakdown: BREAKDOWN,
    matching_skills: ["Python", "SQL", "FastAPI", "Git"],
    missing_skills: ["Docker"],
    strengths: ["Python projects"],
    gaps: ["No Docker"],
    improvement_suggestions: ["Add a container project"],
    recommendation: "Apply",
    explanation: "Strong overlap.",
    analyzed_at: "2026-12-15T10:00:00",
    analysis_model: "fake-model",
    analysis_outdated: false,
    outdated_reasons: [],
    preference_fit: fit({ job_title: "match", location: "match", work_arrangement: "match", employment_type: "match", industry: "unknown" }),
    posting_facts: {
      work_arrangements: ["Hybrid"],
      employment_type: "Internship",
      posted_at: "2026-12-10T09:00:00Z",
      salary: { min: 45000, max: 52000, currency: "USD" },
      description_is_partial: true,
    },
    ...overrides,
  };
}

const SAMPLE = [
  savedJob(),
  savedJob({
    id: 2,
    title: "Data Pipeline Intern",
    company: "Sample Health Data",
    location: "Remote",
    match_score: 92,
    matching_skills: ["SQL", "Airflow"],
    missing_skills: [],
    posting_facts: { work_arrangements: ["Remote"], employment_type: "Internship", posted_at: "2026-12-14T09:00:00Z", salary: null, description_is_partial: true },
  }),
  savedJob({
    id: 3,
    title: "Software Engineer",
    company: "Example Systems",
    location: "Columbia, MD",
    match_score: 68,
    status: "Review",
    analysis_outdated: true,
    preference_fit: fit({ work_arrangement: "conflict", location: "unknown" }),
    posting_facts: { work_arrangements: ["Onsite"], employment_type: "Full-time", posted_at: null, salary: null, description_is_partial: true },
  }),
  savedJob({
    id: 4,
    title: "Older Score-only Intern",
    company: "Legacy Co",
    location: "New York, NY",
    match_score: 61,
    status: "Review",
    analysis_status: "score_only",
    score_breakdown: null,
    matching_skills: [],
    missing_skills: [],
    preference_fit: null,
    posting_facts: { work_arrangements: [], employment_type: null, posted_at: null, salary: null, description_is_partial: false },
  }),
  savedJob({
    id: 5,
    title: "",
    company: "",
    location: "",
    job_url: "",
    description: "",
    match_score: null,
    analysis_status: "none",
    score_breakdown: null,
    matching_skills: [],
    missing_skills: [],
    preference_fit: null,
    posting_facts: undefined,
  }),
];

const jobs = () => toListJobs(SAMPLE, "recommended");
const titles = (list) => list.map((job) => job.title);

// ---------------------------------------------------------------- list items

test("list items keep known facts and leave unknown facts empty", () => {
  const [first, , , scoreOnly, blank] = jobs();

  assert.equal(first.key, "job-1");
  assert.deepEqual(first.arrangements, ["Hybrid"]);
  assert.equal(first.employment, "Internship");
  assert.equal(first.postedAt.toISOString(), "2026-12-10T09:00:00.000Z");
  assert.equal(first.partialDescription, true);
  assert.deepEqual(first.skills, ["Python", "SQL", "FastAPI", "Git", "Docker"]);

  assert.equal(scoreOnly.analysis, "score-only");
  assert.deepEqual(scoreOnly.skills, [], "no analysis means skills are unknown, not 'none missing'");
  assert.equal(scoreOnly.employment, null);

  assert.equal(blank.title, "");
  assert.equal(blank.score, null);
  assert.equal(blank.analysis, "none");
  assert.deepEqual(blank.arrangements, []);
  assert.equal(blank.postedAt, null);
  assert.equal(blank.salary, null);
  assert.equal(blank.partialDescription, false);
});

test("location already saying the arrangement is not repeated", () => {
  const remote = jobs()[1];
  assert.deepEqual(remote.arrangements, ["Remote"], "still filterable as Remote");
  assert.deepEqual(remote.extraArrangements, [], "but not shown twice");
});

test("conflicts are named with plain field names", () => {
  assert.deepEqual(jobs()[2].conflicts, ["Work arrangement"]);
});

test("analysis kind follows the backend and old rows", () => {
  assert.equal(analysisKind({ analysis_status: "complete" }), "complete");
  assert.equal(analysisKind({ analysis_status: "score_only" }), "score-only");
  assert.equal(analysisKind({ match_score: 70, score_breakdown: BREAKDOWN }), "complete");
  assert.equal(analysisKind({ match_score: 70 }), "score-only");
  assert.equal(analysisKind({}), "none");
});

test("live items are never treated as analyzed", () => {
  const live = toListJob({ title: "Live", match_score: 99, job_url: "https://example.com/a?x=1" }, "live", 0);
  assert.equal(live.analysis, "none");
  assert.equal(live.key, "live-https://example.com/a-0");
});

test("skip reasons are recognised from the backend's wording", () => {
  assert.equal(skipReasonKind("Job already discovered - its description changed, so the saved analysis may be outdated"), "duplicate");
  assert.equal(skipReasonKind("Does not fit your preferences: Onsite"), "preferences");
  assert.equal(skipReasonKind("The posting has no description to analyze"), "no-description");
  assert.equal(skipReasonKind("AI analysis failed - try again later"), "ai-failed");
  assert.equal(skipReasonKind("Match score below review threshold"), "low-score");
  assert.equal(skipReasonKind("Something else"), "other");
  assert.equal(skipReasonKind(undefined), "other");
});

// ---------------------------------------------------------------- search + filters

test("search matches title, company and location; every word must match", () => {
  assert.deepEqual(titles(filterJobs(jobs(), { query: "health" })), ["Data Pipeline Intern"]);
  assert.deepEqual(titles(filterJobs(jobs(), { query: "MD" })), ["Backend Platform Intern", "Software Engineer"]);
  assert.deepEqual(titles(filterJobs(jobs(), { query: "intern  cloud" })), ["Backend Platform Intern"]);
  assert.equal(filterJobs(jobs(), { query: "zzz" }).length, 0);
  assert.equal(filterJobs(jobs(), DEFAULT_FILTERS).length, 5);
});

test("filters combine: OR within a group, AND across groups", () => {
  const list = jobs();
  assert.deepEqual(titles(filterJobs(list, { arrangements: ["Remote", "Hybrid"] })), ["Backend Platform Intern", "Data Pipeline Intern"]);
  assert.deepEqual(titles(filterJobs(list, { arrangements: ["Remote", "Hybrid"], minMatch: 90 })), ["Data Pipeline Intern"]);
  assert.deepEqual(titles(filterJobs(list, { employment: ["Full-time"] })), ["Software Engineer"]);
  assert.deepEqual(titles(filterJobs(list, { statuses: ["Review"], minMatch: 60 })), ["Software Engineer", "Older Score-only Intern"]);
  assert.deepEqual(titles(filterJobs(list, { skills: ["sql", "airflow"] })), ["Data Pipeline Intern"]);
  assert.deepEqual(titles(filterJobs(list, { location: "remote" })), ["Data Pipeline Intern"]);
});

test("a job missing a fact is left out only while that filter is on", () => {
  const list = jobs();
  assert.ok(!filterJobs(list, { minMatch: 50 }).some((job) => job.title === ""), "unscored job not counted as a match");
  assert.ok(!filterJobs(list, { arrangements: ["Remote", "Hybrid", "Onsite"] }).some((job) => job.title === "Older Score-only Intern"));
  assert.ok(!filterJobs(list, { skills: ["Python"] }).some((job) => job.analysis !== "complete"));
});

test("preference compatibility filters", () => {
  const list = jobs();
  assert.ok(!filterJobs(list, { preference: "no-conflicts" }).some((job) => job.title === "Software Engineer"));
  assert.deepEqual(titles(filterJobs(list, { preference: "all-match" })), [], "an 'unknown' field is not a match");
  const allMatch = toListJob(savedJob({ preference_fit: fit({ job_title: "match", location: "match" }) }), "recommended");
  assert.equal(filterJobs([allMatch], { preference: "all-match" }).length, 1);
});

test("filter options only offer what the jobs have", () => {
  const options = filterOptions(jobs());
  assert.deepEqual(options.arrangements, ["Remote", "Hybrid", "Onsite"]);
  assert.deepEqual(options.employment, ["Internship", "Full-time"], "no Part-time option without part-time jobs");
  assert.deepEqual(options.locations, ["Baltimore, MD", "Columbia, MD", "New York, NY", "Remote"]);
  assert.deepEqual(options.statuses, ["Discovered", "Review"]);
  assert.equal(options.hasScores, true);
  assert.ok(options.skills.includes("SQL"));

  const empty = filterOptions([]);
  assert.deepEqual(empty.arrangements, []);
  assert.equal(empty.hasScores, false);
  assert.deepEqual(empty.skills, []);
});

test("active filter chips each clear only their own filter", () => {
  const filters = { ...DEFAULT_FILTERS, query: " data ", arrangements: ["Remote", "Hybrid"], minMatch: 70, preference: "no-conflicts", skills: ["SQL"] };
  const chips = activeFilterChips(filters);
  assert.deepEqual(chips.map((chip) => chip.label), ["“data”", "Remote", "Hybrid", "AI score 70+", "No preference conflicts", "Skill: SQL"]);

  const afterRemote = chips[1].clear(filters);
  assert.deepEqual(afterRemote.arrangements, ["Hybrid"]);
  assert.equal(afterRemote.query, " data ");
  assert.equal(chips[3].clear(filters).minMatch, 0);
  assert.deepEqual(activeFilterChips(DEFAULT_FILTERS), []);
  assert.deepEqual(toggleValue(["a"], "b"), ["a", "b"]);
  assert.deepEqual(toggleValue(["a", "b"], "a"), ["b"]);
});

// ---------------------------------------------------------------- sorting

test("sorts: highest and lowest match keep unscored jobs last", () => {
  assert.deepEqual(titles(sortJobs(jobs(), "match-desc")), ["Data Pipeline Intern", "Backend Platform Intern", "Software Engineer", "Older Score-only Intern", ""]);
  // Phase 3B: current analyses rank before outdated ones in both
  // directions (until then the outdated "Older Score-only Intern" and
  // "Software Engineer" came first here because their scores are lowest).
  assert.deepEqual(titles(sortJobs(jobs(), "match-asc")), ["Backend Platform Intern", "Data Pipeline Intern", "Older Score-only Intern", "Software Engineer", ""]);
});

test("sorts: newest posted puts undated jobs last; company puts missing last", () => {
  const newest = titles(sortJobs(jobs(), "newest"));
  assert.deepEqual(newest.slice(0, 2), ["Data Pipeline Intern", "Backend Platform Intern"]);
  assert.deepEqual(titles(sortJobs(jobs(), "company")), ["Backend Platform Intern", "Software Engineer", "Older Score-only Intern", "Data Pipeline Intern", ""]);
  assert.deepEqual(sortJobs(jobs(), "recent").map((job) => job.id), [5, 4, 3, 2, 1]);
});

test("sorting never changes the input list", () => {
  const list = jobs();
  const before = titles(list);
  sortJobs(list, "company");
  assert.deepEqual(titles(list), before);
});

test("sort options depend on the data and the tab", () => {
  const ids = (list, tab) => sortOptions(list, tab).map((option) => option.id);
  assert.deepEqual(ids(jobs(), "recommended"), ["match-desc", "match-asc", "newest", "recent", "company"]);
  const undated = toListJobs([{ id: 1, title: "A", match_score: 50 }], "recommended");
  assert.deepEqual(ids(undated, "recommended"), ["match-desc", "match-asc", "recent", "company"], "no 'newest' without posting dates");
  const live = toListJobs([{ title: "Live" }], "live");
  assert.deepEqual(ids(live, "live"), ["company", "source"]);
});

test("default sort is highest match; unsupported sorts fall back", () => {
  assert.equal(defaultSort("recommended", jobs()), "match-desc");
  assert.equal(defaultSort("live", toListJobs([{ title: "A" }], "live")), "source");
  assert.equal(defaultSort("recommended", []), "recent");
  assert.equal(effectiveSort("newest", "live", toListJobs([{ title: "A" }], "live")), "source");
  assert.equal(effectiveSort("company", "recommended", jobs()), "company");
});

test("100+ synthetic jobs filter and sort quickly and correctly", () => {
  const many = toListJobs(
    Array.from({ length: 150 }, (_, i) =>
      savedJob({ id: i + 1, title: `Role ${i}`, company: `Company ${i % 13}`, match_score: (i * 37) % 101, posting_facts: { work_arrangements: [["Remote", "Hybrid", "Onsite"][i % 3]], employment_type: "Internship" } })
    ),
    "recommended"
  );
  const started = performance.now();
  const result = sortJobs(filterJobs(many, { arrangements: ["Remote"], minMatch: 50 }), "match-desc");
  assert.ok(performance.now() - started < 50);
  assert.ok(result.length > 10);
  assert.ok(result.every((job) => job.arrangements[0] === "Remote" && job.score >= 50));
  assert.ok(result.every((job, i) => i === 0 || result[i - 1].score >= job.score));
});

// ---------------------------------------------------------------- display helpers

// Phase 3B: one score policy for every screen and the backend
// (services/match_policy.py). Until then the screens used 90/75/60 with
// "Excellent" and "Lower" while discovery used 70/55.
test("match categories are labels only", () => {
  for (const [score, label] of [
    [0, "Low match"],
    [54, "Low match"],
    [54.5, "Low match"],
    [55, "Moderate match"],
    [69, "Moderate match"],
    [69.99, "Moderate match"],
    [70, "Strong match"],
    [74, "Strong match"],
    [75, "Strong match"],
    [100, "Strong match"],
  ]) {
    assert.equal(matchCategory(score).label, label, String(score));
  }
  assert.equal(matchCategory(null).label, "Not analyzed");
  assert.equal(matchCategory(Number.NaN).label, "Not analyzed");
  assert.equal(matchCategory(Number.POSITIVE_INFINITY).label, "Not analyzed");
});

test("score breakdown uses the saved schema; missing parts stay missing", () => {
  const rows = breakdownRows(BREAKDOWN);
  assert.deepEqual(rows.map((row) => [row.label, row.value, row.max]), [
    ["Technical Skills", 34, 40],
    ["Experience & Projects", 21, 25],
    ["Education", 13, 15],
    ["Role Relevance", 8, 10],
    ["Preferred Qualifications", 8, 10],
  ]);
  assert.equal(rows[0].percent, 85);
  const partial = breakdownRows({ technical_skills: 50, education: "x" });
  assert.equal(partial[0].value, 40, "clamped to the maximum, never above");
  assert.equal(partial[1].value, null);
  assert.equal(partial[2].value, null);
  assert.ok(breakdownRows(null).every((row) => row.value === null));
});

test("posting age and salary are shown only when known", () => {
  const now = new Date("2026-12-15T12:00:00Z");
  assert.equal(postingAge(new Date("2026-12-15T08:00:00Z"), now), "Today");
  assert.equal(postingAge(new Date("2026-12-14T08:00:00Z"), now), "1 day ago");
  assert.equal(postingAge(new Date("2026-12-10T08:00:00Z"), now), "5 days ago");
  assert.equal(postingAge(new Date("2026-10-01T08:00:00Z"), now), "Over a month ago");
  assert.equal(postingAge(null, now), "");
  assert.equal(postingAge(new Date("2027-01-01T00:00:00Z"), now), "", "future dates are not guessed at");

  // Phase 4B (changed): no currency or period is assumed; what was not
  // stated is said so.
  assert.equal(formatSalary({ min: 45000, max: 52000, currency: "USD" }), "$45,000 – $52,000 (period not stated)");
  assert.equal(formatSalary({ min: 50000, max: 50000, currency: "USD", period: "year" }), "$50,000 per year");
  assert.equal(formatSalary({ min: null, max: 60000 }), "60,000 (currency and period not stated)");
  assert.equal(formatSalary({ min: 20, max: 25, currency: "CAD", period: "hour" }), "CA$20 – CA$25 per hour");
  assert.equal(formatSalary({ min: 52000, max: 61000, currency: null, period: null }),
    "52,000 – 61,000 (currency and period not stated)");
  assert.equal(formatSalary(null), "");
  assert.equal(formatSalary({}), "");
});

test("description text becomes paragraphs and lists without inventing anything", () => {
  const blocks = descriptionBlocks("About us\nWe build things.\n\nWhat you will do:\n- APIs\n• SQL\n1. Tests\n\nThanks");
  assert.deepEqual(blocks, [
    { type: "p", text: "About us We build things." },
    { type: "p", text: "What you will do:" },
    { type: "ul", items: ["APIs", "SQL", "Tests"] },
    { type: "p", text: "Thanks" },
  ]);
  assert.deepEqual(descriptionBlocks(""), []);
  assert.deepEqual(descriptionBlocks(null), []);
});

test("discovery summary counts come from the real response", () => {
  const summary = discoverySummary({
    jobs_checked: 6,
    saved_count: 2,
    skipped_jobs: [
      { reason: "Job already discovered" },
      { reason: "Job already discovered - its description changed, so the saved analysis may be outdated" },
      { reason: "Does not fit your preferences: Onsite" },
      { reason: "AI analysis failed - try again later" },
    ],
  });
  // Phase 4A (changed assertion): two new fields - a response without
  // provider details is a complete search with no notes. Phase 4B: "run"
  // (the run's counts) and "newJobs" (new jobs among the saved postings)
  // are null without a run summary.
  assert.deepEqual(summary, {
    run: null,
    incomplete: false, providerNotes: [],
    checked: 6, saved: 2, newJobs: null, skipped: 4, duplicates: 2, changedDescriptions: 1, preferences: 1, noDescription: 0,
    notEnoughInformation: 0, needsReview: 0, aiFailed: 1, lowScore: 0, recommended: null,
  });
  assert.equal(discoverySummary({}).checked, null, "unknown stays unknown");
  // Phase 3E: new jobs in "Recommended" by their local match.
  const saved = [{ status: "Discovered", local_match: { label: "good" } }, { status: "Discovered", local_match: { label: "limited" } }];
  assert.equal(discoverySummary({ saved_count: 2, saved_jobs: saved }).recommended, 1);
});

test("preference summary lists only the preferences that are set", () => {
  assert.deepEqual(preferenceSummary({ preferred_job_titles: ["Backend Engineer", " backend engineer "], preferred_locations: [], work_arrangements: ["Remote"] }), [
    { key: "preferred_job_titles", label: "Titles", values: ["Backend Engineer"] },
    { key: "work_arrangements", label: "Work arrangement", values: ["Remote"] },
  ]);
  assert.deepEqual(preferenceSummary(null), []);
});

// ---------------------------------------------------------------- stale responses + memory

test("a response for a job no longer shown is ignored", () => {
  assert.equal(acceptsResponse(7, true, { job: { id: 7 } }), true);
  assert.equal(acceptsResponse("7", true, { job: { id: 7 } }), true);
  assert.equal(acceptsResponse(7, false, { job: { id: 7 } }), false, "the panel moved on");
  assert.equal(acceptsResponse(7, true, { job: { id: 8 } }), false, "a different job's data");
  assert.equal(acceptsResponse(7, true, {}), false);
  assert.equal(acceptsResponse(7, true, null), false);
});

test("discovery state survives leaving the page and resets cleanly", () => {
  resetDiscoveryState();
  assert.equal(getDiscoveryState().tab, "recommended");
  saveDiscoveryState({ tab: "live", filters: { ...getDiscoveryState().filters, live: { ...DEFAULT_FILTERS, query: "data" } } });
  assert.equal(getDiscoveryState().tab, "live");
  assert.equal(getDiscoveryState().filters.live.query, "data");
  assert.equal(getDiscoveryState().filters.recommended.query, "");
  resetDiscoveryState();
  assert.equal(getDiscoveryState().filters.live.query, "");
});

test("page memory remembers values and restores scroll once the page is tall", () => {
  assert.equal(recall("test:missing", "All"), "All");
  remember("test:filter", "Saved");
  assert.equal(recall("test:filter", "All"), "Saved");

  const calls = [];
  let height = 500;
  const frames = [];
  const win = {
    innerHeight: 400,
    document: { documentElement: { get scrollHeight() { return height; } } },
    scrollTo: (x, y) => calls.push(y),
    requestAnimationFrame: (fn) => frames.push(fn),
  };
  restoreScroll(600, { win });
  frames.shift()();
  assert.deepEqual(calls, [], "waits while the page is too short");
  height = 1200;
  frames.shift()();
  assert.deepEqual(calls, [600]);

  restoreScroll(0, { win });
  assert.equal(frames.length, 0, "nothing to restore at the top");
});

// ---------------------------------------------------------------- components

test("list row shows the essentials, not the full breakdown", async () => {
  // Phase 4C.1: "N days ago" counts the reader's calendar days, so this check is pinned to the zone its times were written for (UTC); phase4c1.test.js covers six zones.
  const zone = process.env.TZ;
  process.env.TZ = "UTC";
  try {
    const JobListItem = await compileComponent(here("components/discover/JobListItem.jsx"));
    const now = new Date("2026-12-15T12:00:00Z");
    const html = renderToHtml(JobListItem, { job: jobs()[0], selected: true, onSelect: noop, now });

    assert.match(html, /aria-current="true"/);
    assert.match(html, /Backend Platform Intern/);
    assert.match(html, /Example Cloud/);
    // Phase 4C: the age is the source's posting date, so it says "Posted" (was "5 days ago").
    assert.match(html, /Baltimore, MD · Hybrid · Internship · Posted 5 days ago/);
    assert.match(html, /84%/);
    assert.match(html, /Discovered/);
    // Phase 3F (item 9): technologies are quiet text, not badges.
    assert.match(html, /<span class="sr-only">Technologies: <\/span>[^<]*/);
    assert.equal((html.match(/job-row-tech"[^>]*>.*?<\/span>([^<]*)/)?.[1] || "").split(" · ").length, 3, "at most three skills");
    assert.doesNotMatch(html, /job-row-tag"/);
    assert.doesNotMatch(html, /Technical Skills|Score Breakdown/);
    assert.doesNotMatch(html, /<img/, "initials only - no external logos");

    const conflict = renderToHtml(JobListItem, { job: jobs()[2], selected: false, onSelect: noop, now });
    assert.match(conflict, /Conflicts: Work arrangement/);

    const blank = renderToHtml(JobListItem, { job: jobs()[4], selected: false, onSelect: noop, now });
    assert.match(blank, /Untitled position/);
    assert.match(blank, /Company not provided/);
    assert.match(blank, /Location not provided/);
    assert.match(blank, /Not analyzed/);
  } finally {
    if (zone === undefined) delete process.env.TZ;
    else process.env.TZ = zone;
  }
});

test("skipped row shows its reason", async () => {
  const JobListItem = await compileComponent(here("components/discover/JobListItem.jsx"));
  const skipped = toListJob({ title: "Platform Intern", company: "Demo", reason: "Does not fit your preferences: Onsite" }, "skipped", 0);
  const html = renderToHtml(JobListItem, { job: skipped, selected: false, onSelect: noop });
  assert.match(html, /job-row-reason/);
  assert.match(html, /Preference conflict/);
});

test("unavailable analysis is never shown as 'no missing skills'", async () => {
  const SkillsAnalysis = await compileComponent(here("components/discover/SkillsAnalysis.jsx"));
  const unavailable = renderToHtml(SkillsAnalysis, { matching: [], missing: [], available: false });
  assert.match(unavailable, /Skills analysis is not available/);
  assert.doesNotMatch(unavailable, /No missing skills|none missing/i);

  const full = renderToHtml(SkillsAnalysis, { matching: ["Python"], missing: ["Docker"], available: true });
  assert.match(full, /Python/);
  assert.match(full, /Docker/);
});

test("match ring is labelled for screen readers", async () => {
  const MatchScoreRing = await compileComponent(here("components/discover/MatchScoreRing.jsx"));
  assert.match(renderToHtml(MatchScoreRing, { score: 84 }), /role="img" aria-label="84% match - Strong match"/);
  assert.match(renderToHtml(MatchScoreRing, { score: null }), /aria-label="Match score: not analyzed"/);
});

test("details panel: complete analysis shows every section and the posting facts", async () => {
  const JobDetailsPanel = await compileComponent(here("components/discover/JobDetailsPanel.jsx"));
  const html = renderToHtml(JobDetailsPanel, { job: SAMPLE[0], tab: "recommended", canSave: true, save: { busy: false, result: null, error: "" }, reanalyze: { busy: false, message: "", error: "" } });

  for (const text of ["AI Match Summary", "Score Breakdown", "Skills Analysis", "AI Insights", "Preference Compatibility", "Job Description"]) {
    assert.match(html, new RegExp(text));
  }
  assert.match(html, /\$45,000 – \$52,000/);
  assert.match(html, /stated by employer/);
  assert.match(html, /Source: Adzuna/);
  // Phase 3F (Decision 3): the one-step AI analysis is retired from the
  // normal workflow; the saved analysis stays readable.
  assert.doesNotMatch(html, /Reanalyze|Get AI analysis|Uses AI credits/);
  assert.match(html, /Save to Applications/);
  assert.match(html, /rel="noopener noreferrer"/);
  assert.match(html, /shares only a short excerpt/);
});

test("details panel: score-only job asks for a full analysis and claims nothing", async () => {
  const JobDetailsPanel = await compileComponent(here("components/discover/JobDetailsPanel.jsx"));
  const idle = { busy: false, message: "", error: "" };
  const html = renderToHtml(JobDetailsPanel, { job: SAMPLE[3], tab: "recommended", reanalyze: idle });
  // Phase 3F (Decision 3): no "Get AI analysis" any more (it was "Get
  // Full Analysis" before Phase 3E); nothing is claimed either way.
  assert.doesNotMatch(html, /Get AI analysis|Reanalyze/);
  assert.match(html, /No score breakdown was saved/);
  assert.match(html, /Skills analysis is not available/);
  assert.doesNotMatch(html, /AI Insights/);
});

// Phase 3B: the earlier result is marked as an earlier analysis. Phase 3F
// (Decision 3): it is no longer offered for reanalysis.
test("details panel: outdated analysis warns and is marked as earlier", async () => {
  const JobDetailsPanel = await compileComponent(here("components/discover/JobDetailsPanel.jsx"));
  const idle = { busy: false, message: "", error: "" };
  const html = renderToHtml(JobDetailsPanel, { job: { ...SAMPLE[2], outdated_reasons: ["resume_changed"] }, tab: "recommended", reanalyze: idle });
  assert.match(html, /Your resume has changed since this analysis\./);
  assert.doesNotMatch(html, />Reanalyze</);
  assert.match(html, /earlier analysis/);
  assert.match(html, /Conflicts/);
});

test("details panel: missing information is said plainly", async () => {
  const JobDetailsPanel = await compileComponent(here("components/discover/JobDetailsPanel.jsx"));
  const html = renderToHtml(JobDetailsPanel, { job: SAMPLE[4], tab: "recommended" });
  assert.match(html, /Untitled position/);
  assert.match(html, /Company not provided/);
  assert.match(html, /No link to the original posting/);
  assert.match(html, /did not provide a description/);
  assert.doesNotMatch(html, /\$\d/, "no salary invented");
});

test("details panel: live and skipped jobs are not offered AI or saving", async () => {
  const JobDetailsPanel = await compileComponent(here("components/discover/JobDetailsPanel.jsx"));
  const live = renderToHtml(JobDetailsPanel, { job: { title: "Live Intern", company: "Demo", job_url: "https://example.com/l" }, tab: "live" });
  assert.match(live, /Live preview only/);
  assert.doesNotMatch(live, /Save to Applications|Reanalyze|Get Full Analysis|Get AI analysis/);

  const duplicate = renderToHtml(JobDetailsPanel, { job: { id: 3, title: "Dup", reason: "Job already discovered" }, tab: "skipped", onOpenSaved: noop });
  assert.match(duplicate, /Already discovered/);
  assert.match(duplicate, /Open saved analysis/);

  const changed = renderToHtml(JobDetailsPanel, {
    job: { id: 3, title: "Dup", reason: "Job already discovered - its description changed, so the saved analysis may be outdated" },
    tab: "skipped",
  });
  assert.match(changed, /<p>Its description changed, so the saved analysis may be outdated<\/p>/, "the title is not repeated");
});

test("job actions after saving: confirmation, View Application, no second save", async () => {
  const JobActions = await compileComponent(here("components/discover/JobActions.jsx"));
  const saved = renderToHtml(JobActions, { jobUrl: "https://example.com/j", canSave: true, save: { busy: false, result: { applicationId: 9 }, error: "" }, onViewApplication: noop });
  assert.match(saved, /Saved to Applications/);
  assert.match(saved, /View Application/);
  assert.doesNotMatch(saved, />Save to Applications</);

  const already = renderToHtml(JobActions, { jobUrl: "", canSave: true, save: { busy: false, result: { already: true, message: "This job is already in Applications." }, error: "" } });
  assert.match(already, /Already in Applications/);
});

// ---------------------------------------------------------------- source rules

test("searching, filtering, sorting and selecting never call the API", () => {
  assert.doesNotMatch(read("discovery.js"), /apiRequest|fetch\(/);
  for (const file of ["DiscoveryToolbar", "JobFilters", "FilterDrawer", "JobList", "JobListItem", "DiscoveryTabs"]) {
    assert.doesNotMatch(read(`components/discover/${file}.jsx`), /apiRequest|fetch\(/, file);
  }
});

test("opening a job only reads it; no page calls the retired reanalysis", () => {
  const hook = read("useSavedJob.js");
  const loadEffect = hook.slice(hook.indexOf("useEffect(() => {\n    if (id === null)"), hook.indexOf("const current = latest || job;"));
  assert.match(loadEffect, /apiRequest\(`\/discovered-jobs\/\$\{id\}`\)/);
  assert.doesNotMatch(loadEffect, /reanalyze|method: "POST"/);
  // Phase 3F (Decision 3): the deprecated endpoint stays on the server, unused.
  assert.doesNotMatch(hook, /\/reanalyze/);

  const page = read("pages/DiscoverJobsPage.jsx");
  assert.doesNotMatch(page, /\/reanalyze/, "the page never triggers analysis by itself");
  assert.equal((page.match(/live-discover-and-save/g) || []).length, 1, "discovery runs only from its button handler");
});

test("saving creates a Saved application and never marks it Applied", () => {
  const hook = read("useSavedJob.js");
  assert.match(hook, /\/discovered-jobs\/\$\{id\}\/apply`, \{ method: "POST" \}/);
  assert.doesNotMatch(hook, /status: "Applied"|date_applied/);
  assert.match(hook, /status: "Saved"/);
});

test("job details opened from Applications cannot save again; back labels per origin", () => {
  const app = read("App.jsx");
  // Opened from Applications or a preparation workspace: already saved.
  assert.match(app, /allowSave=\{!\["applications", "preparation", "interview-prep"\]\.includes\(detailsOrigin\)\}/);
  assert.match(app, /restoreScroll\(recall\(/);
  assert.match(read("components/discover/SavedJobDetails.jsx"), /current\?\.title === undefined/, "an empty title still opens");
});

test("no external logos are fetched", () => {
  const mark = read("components/discover/CompanyMark.jsx");
  assert.doesNotMatch(mark, /<img|clearbit|logo\.|favicon/i);
});

// ---------------------------------------------------------------- Phase 2C step 0

test("filter choices survive a reload; the search text never does", async () => {
  const { prefsToStore, sanitizePrefs } = await import("./discoveryStore.js");
  const { readPref, writePref } = await import("./localPrefs.js");
  const memory = new Map();
  const store = { getItem: (k) => (memory.has(k) ? memory.get(k) : null), setItem: (k, v) => memory.set(k, v) };

  const filters = {
    recommended: { ...DEFAULT_FILTERS, query: "my private search", arrangements: ["Remote"], minMatch: 70 },
    live: DEFAULT_FILTERS,
    skipped: DEFAULT_FILTERS,
  };
  writePref("discover.filters.v1", prefsToStore(filters, { recommended: "company", live: null, skipped: null }), store);

  const raw = [...memory.values()][0];
  assert.doesNotMatch(raw, /my private search/);
  assert.doesNotMatch(raw, /"query"/);

  const back = readPref("discover.filters.v1", sanitizePrefs, null, store);
  assert.deepEqual(back.filters.recommended.arrangements, ["Remote"]);
  assert.equal(back.filters.recommended.minMatch, 70);
  assert.equal(back.filters.recommended.query, "");
  assert.equal(back.sort.recommended, "company");
});

test("damaged or unexpected stored preferences fall back to the defaults", async () => {
  const { sanitizePrefs, sanitizeFilters } = await import("./discoveryStore.js");
  const { readPref } = await import("./localPrefs.js");
  const store = (value) => ({ getItem: () => value, setItem() {} });

  assert.equal(readPref("x", sanitizePrefs, "fallback", store("{not json")), "fallback");
  assert.equal(readPref("x", sanitizePrefs, "fallback", store(null)), "fallback");
  assert.equal(readPref("x", sanitizePrefs, "fallback", null), "fallback");

  const odd = sanitizeFilters({ arrangements: ["Remote", "Moon base", 4], minMatch: 33, preference: "evil", skills: "SQL", query: "x" });
  assert.deepEqual(odd.arrangements, ["Remote"]);
  assert.equal(odd.minMatch, 0);
  assert.equal(odd.preference, "any");
  assert.deepEqual(odd.skills, []);
  assert.equal(odd.query, "");
  assert.equal(sanitizePrefs({ sort: { recommended: "drop table" } }, null).sort.recommended, null);
});

test("a stale success summary is hidden while a newer run has failed", async () => {
  const DiscoverySummary = await compileComponent(here("components/discover/DiscoverySummary.jsx"));
  const lastRun = { checked: 4, saved: 2, skipped: 2, duplicates: 1, changedDescriptions: 0, preferences: 1, noDescription: 0, aiFailed: 0, lowScore: 0 };
  const base = { preferences: [], onPreview: noop, onDiscover: noop, lastRun, onDismissRun: noop };

  assert.match(renderToHtml(DiscoverySummary, base), /Discovery complete/);
  const failed = renderToHtml(DiscoverySummary, { ...base, error: "The job search service could not be reached.", onRetry: noop });
  assert.match(failed, /could not be reached/);
  assert.doesNotMatch(failed, /Discovery complete/);

  const busy = renderToHtml(DiscoverySummary, { ...base, discovering: true });
  assert.match(busy, /earlier results until it finishes/);
});

test("the toolbar is compact and marks earlier results while a run is busy", async () => {
  const DiscoveryToolbar = await compileComponent(here("components/discover/DiscoveryToolbar.jsx"));
  const props = { filters: DEFAULT_FILTERS, onFiltersChange: noop, sort: "match-desc", sortOptions: [], onSortChange: noop, onOpenFilters: noop, shown: 3, total: 3 };
  assert.match(renderToHtml(DiscoveryToolbar, props), /placeholder="Search jobs"/);
  assert.match(renderToHtml(DiscoveryToolbar, { ...props, staleNote: "Previous results - updating" }), /stale-pill">Previous results - updating/);
});

test("truncated titles are available in full (tooltip and accessible name)", async () => {
  const JobListItem = await compileComponent(here("components/discover/JobListItem.jsx"));
  const long = toListJob(savedJob({ title: "Machine Learning Engineering Intern - Clinical Decision Support Platform (Summer 2027)" }), "recommended");
  const html = renderToHtml(JobListItem, { job: long, selected: false, onSelect: noop });
  assert.match(html, /title="Machine Learning Engineering Intern - Clinical Decision Support Platform \(Summer 2027\) - Example Cloud"/);
  assert.match(read("styles/discover.css"), /\.job-row:focus-visible \.job-row-title/);
});

test("collapsible sections keep their content mounted and announce their state", async () => {
  const DetailSection = await compileComponent(here("components/discover/DetailSection.jsx"));
  const closed = renderToHtml(DetailSection, { title: "AI Insights", collapsible: true, defaultOpen: false, summary: "1 conflict" }, "kept text");
  assert.match(closed, /aria-expanded="false"/);
  assert.match(closed, /<div id="[^"]+" hidden="">kept text<\/div>/);
  assert.match(closed, /1 conflict/);

  const desktop = renderToHtml(DetailSection, { title: "AI Insights" }, "kept text");
  assert.doesNotMatch(desktop, /aria-expanded|hidden=""/);
  assert.match(read("components/discover/JobDetailsPanel.jsx"), /collapsible=\{phone\}/);
});

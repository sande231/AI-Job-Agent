// Phase 3E: local matching in Discover, the Dashboard and Applications.
// The input is the backend's real responses for synthetic data
// (testing/fixtures/matching_3e.json, checked against the backend by
// backend/test_phase3e_api.py). No backend calls.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

import {
  DEFAULT_FILTERS,
  activeFilterChips,
  defaultSort,
  filterJobs,
  filterOptions,
  savedTabForJob,
  sortJobs,
  sortOptions,
  toListJobs,
} from "./discovery.js";
import {
  AI_ANALYSIS_NOT_SENT,
  AI_ANALYSIS_SENT,
  LABEL_ORDER,
  MATCH_LABELS,
  OUTCOMES,
  checkRows,
  localMatchOf,
  localTabFor,
  preferenceRows,
  requirementGroups,
} from "./localMatch.js";
import { exclusionBody } from "./evidence.js";
import { compileComponent, renderToHtml } from "./testing/compileComponent.js";

const here = (path) => fileURLToPath(new URL(path, import.meta.url));
const read = (path) => readFileSync(here(path), "utf8");
const fixture = JSON.parse(read("./testing/fixtures/matching_3e.json"));
const RAW = fixture.jobs.jobs;
const byTitle = (title, company) => RAW.find((job) => job.title === title && (!company || job.company === company));
const detailOf = (raw) => ({ ...raw, local_match: fixture.details[String(raw.id)] });
const text = (html) => html.replace(/<[^>]+>/g, " ").replace(/&quot;/g, '"').replace(/&#x27;/g, "'").replace(/&amp;/g, "&").replace(/\s+/g, " ");
const noop = () => {};

function saved() {
  const raw = RAW.map((job) => ({ ...job, _tab: savedTabForJob(job) }));
  return {
    recommended: toListJobs(raw.filter((job) => job._tab === "recommended"), "recommended"),
    other: toListJobs(raw.filter((job) => job._tab === "other"), "other"),
  };
}

// ---------------------------------------------------------------- labels and tabs

test("3E: every label in the fixture is a known label; none is a percentage or a probability", () => {
  for (const job of RAW) {
    const match = localMatchOf(job);
    assert.ok(match, job.title);
    assert.ok(LABEL_ORDER.includes(match.label));
    assert.equal(match.labelText, MATCH_LABELS[match.label].text);
  }
  const words = JSON.stringify(MATCH_LABELS) + JSON.stringify(OUTCOMES);
  assert.doesNotMatch(words, /%|probab|chance|likel/i);
});

test("3E: Recommended holds Strong, Good and Worth reviewing jobs without an excluded keyword; nothing is dropped", () => {
  const { recommended, other } = saved();
  assert.equal(recommended.length + other.length, RAW.length, "every saved job is in one tab");
  for (const job of recommended) {
    assert.ok(["strong", "good", "review"].includes(job.match.label));
    assert.equal(job.match.excluded, false);
  }
  const excluded = byTitle("Web Developer Intern (Commission Only)");
  assert.equal(localMatchOf(excluded).label, "review", "keeps its label");
  assert.equal(localTabFor(excluded), "other", "but is not recommended");
  // Phase 3F (Decision 2): a flexible preference conflict no longer
  // decides the tab; it lowers the job's place instead. (Rules 3e.1 moved
  // this job to Other.) A strict filter still keeps a job out of
  // Recommended, and nothing is dropped.
  const conflict = byTitle("Software Engineering Intern", "Lone Star Labs");
  assert.ok(localMatchOf(conflict).flexibleConflicts.length > 0, "the conflict is still reported");
  assert.equal(localTabFor(conflict), "recommended", "a flexible conflict is not hidden");
  assert.equal(localTabFor(byTitle("Payroll Clerk")), "other", "a strict filter keeps it out of Recommended");
  // The Dashboard's top jobs are exactly the Recommended tab in Best match order.
  const best = sortJobs(recommended, "best").map((job) => job.id);
  assert.deepEqual(fixture.dashboard.top_discovered_jobs.map((job) => job.id), best.slice(0, 5));
  assert.equal(fixture.dashboard.recommended_jobs_count, recommended.length);
});

test("3E: an AI score never decides the tab or the order", () => {
  const payroll = byTitle("Payroll Clerk");
  assert.equal(payroll.match_score, 88, "kept as it was");
  assert.equal(localTabFor(payroll), "other");
  const { other } = saved();
  const best = sortJobs(other, "best").map((job) => job.title);
  assert.notEqual(best[0], "Payroll Clerk");
  // Without a local match (an older backend) the status decides, as before.
  assert.equal(savedTabForJob({ status: "Review" }), "recommended");
  assert.equal(savedTabForJob({ status: "Low match" }), "other");
  assert.equal(savedTabForJob({ status: "Saved", local_match: payroll.local_match }), null, "moved to Applications");
});

// ---------------------------------------------------------------- sorts and filters

test("3E: Best match follows the server's rank; required-skills sort counts matched requirements", () => {
  const all = toListJobs(RAW, "recommended");
  assert.equal(defaultSort("recommended", all), "best");
  assert.deepEqual(sortOptions(all, "recommended").map((option) => option.id).slice(0, 2), ["best", "required"]);
  const ranks = sortJobs(all, "best").map((job) => job.match.rank);
  assert.deepEqual(ranks, [...ranks].sort((a, b) => a - b));
  const required = sortJobs(all, "required");
  for (let index = 1; index < required.length; index += 1) {
    assert.ok(required[index - 1].match.required.covered >= required[index].match.required.covered);
  }
  assert.deepEqual(all.map((job) => job.id), RAW.map((job) => job.id), "sorting never changes the input");
});

test("3E: filters by label, career area, level, technology, conflicts and excluded keywords, with counts", () => {
  const all = toListJobs(RAW, "other");
  const options = filterOptions(all);
  assert.deepEqual(options.labels.map((entry) => entry.value), LABEL_ORDER.filter((label) => all.some((job) => job.match.label === label)));
  assert.equal(options.labels.reduce((sum, entry) => sum + entry.count, 0), all.length);
  // Phase 3F: the excluded keyword job plus the two the fixture's strict
  // employment type filters out (Payroll Clerk, Senior Software Engineer).
  assert.equal(options.excludedCount, 3);
  assert.ok(options.conflictCount >= 2);
  assert.ok(options.careerAreas.some((entry) => entry.value === "Backend development"));
  assert.ok(options.levels.some((entry) => entry.value === "Internship or student"));
  assert.ok(options.skills.includes("Python"), "technologies come from the posting, not the AI");

  const only = (patch) => filterJobs(all, { ...DEFAULT_FILTERS, ...patch }).map((job) => job.title);
  // Phase 3F: the label is the technical one; preferences are shown apart.
  assert.deepEqual(only({ labels: ["strong"] }), ["Software Engineering Intern", "Software Engineering Intern"]);
  assert.deepEqual(only({ excluded: "only" }).sort(), ["Payroll Clerk", "Senior Software Engineer", "Web Developer Intern (Commission Only)"]);
  for (const title of ["Web Developer Intern (Commission Only)", "Payroll Clerk", "Senior Software Engineer"]) {
    assert.ok(!only({ excluded: "hide" }).includes(title), title);
  }
  assert.ok(only({ preference: "conflicts" }).every((title) => all.find((job) => job.title === title).conflicts.length > 0));
  assert.deepEqual(only({ skills: ["Tableau"] }), ["Data Analyst Intern"]);
  assert.ok(only({ levels: ["Senior"] }).every((title) => title === "Senior Software Engineer"));
  assert.ok(only({ careerAreas: ["Backend development"] }).includes("Backend Developer Intern"));
  assert.equal(filterJobs(all, DEFAULT_FILTERS).length, all.length, "no filter removes nothing");

  const chips = activeFilterChips({ ...DEFAULT_FILTERS, labels: ["strong"], needsReview: true, excluded: "only", preference: "conflicts" });
  assert.deepEqual(chips.map((chip) => chip.label), ["Strong alignment", "Needs review", "Filtered out", "Preference conflicts"]);
  for (const chip of chips) {
    assert.equal(activeFilterChips(chip.clear({ ...DEFAULT_FILTERS, labels: ["strong"], needsReview: true, excluded: "only", preference: "conflicts" })).length, 3);
  }
});

// ---------------------------------------------------------------- details data

test("3E: requirement rows carry the posting's words and your evidence, each item once", () => {
  const backend = detailOf(byTitle("Backend Developer Intern"));
  const groups = requirementGroups(backend.local_match);
  assert.deepEqual(groups.map((group) => group.key), ["required", "preferred"]);
  const any = groups[0].items.find((item) => item.text === "Flask or Django");
  assert.equal(any.label, "Verified match");
  assert.equal(any.quote, "Experience with Flask or Django");
  assert.deepEqual(any.options.map((option) => [option.skill, option.label]), [["Flask", "Verified match"], ["Django", "Related skill"]]);
  const ids = any.evidence.map((item) => item.id);
  assert.equal(new Set(ids).size, ids.length);
  const docker = groups[0].items.find((item) => item.text === "Docker");
  assert.equal(docker.label, "No evidence found");
  assert.match(docker.help, /does not mean you lack it/);
});

test("3E: all nine preferences are reported; empty ones say Not configured", () => {
  const rows = preferenceRows(fixture.details[String(byTitle("Backend Developer Intern").id)]);
  assert.equal(rows.length, 9);
  assert.deepEqual(rows.filter((row) => row.status === "not_set").map((row) => row.key), ["preferred_job_titles", "preferred_industries"]);
  assert.ok(rows.every((row) => ["Aligned", "Partially aligned", "Conflict", "Unknown", "Not configured"].includes(row.statusText)));
  const senior = checkRows(fixture.details[String(byTitle("Senior Software Engineer").id)]);
  assert.ok(senior.some((row) => row.name === "Degree" && /expected degree is not a completed one/.test(row.text)));
  assert.ok(senior.some((row) => row.name === "Experience" && /7\+ years/.test(row.text)));
});

test("3E: the AI consent dialog lists what is sent, and preferences are never sent", () => {
  assert.ok(AI_ANALYSIS_NOT_SENT.some((line) => /preferences/i.test(line)));
  assert.ok(!AI_ANALYSIS_SENT.some((line) => /preferences/i.test(line)));
  assert.ok(AI_ANALYSIS_SENT.some((line) => /removed/.test(line)));
  assert.ok(AI_ANALYSIS_SENT.some((line) => /left out of matching/.test(line)), "says honestly that excluded skills stay in the skill list");
  assert.deepEqual(exclusionBody(" Python ", "exclude"), { skill: "Python", action: "exclude" });
  assert.throws(() => exclusionBody("Python", "delete"));
  assert.throws(() => exclusionBody("", "exclude"));
});

// ---------------------------------------------------------------- components

test("3E: a list row shows the label and the facts, never an AI percentage", async () => {
  const JobListItem = await compileComponent(here("components/discover/JobListItem.jsx"));
  const [strong] = toListJobs([byTitle("Software Engineering Intern", "Example Labs")], "recommended");
  const html = text(renderToHtml(JobListItem, { job: strong, selected: false, onSelect: noop }));
  assert.match(html, /Strong alignment/);
  // Phase 3G: qualifications (an "or" group counts once), the explanation's word.
  assert.match(html, /3 of 3 required qualifications matched/);
  assert.doesNotMatch(html, /\d+%/);

  const [excluded] = toListJobs([byTitle("Web Developer Intern (Commission Only)")], "other");
  assert.match(text(renderToHtml(JobListItem, { job: excluded, selected: false, onSelect: noop })), /Contains a keyword you excluded: “commission only”/);
  // Phase 3F: the label is about skills and experience; the conflict is
  // its own line (rules 3e.1 put "Preference conflict" in the label).
  const [conflict] = toListJobs([byTitle("Software Engineering Intern", "Lone Star Labs")], "recommended");
  const conflictRow = text(renderToHtml(JobListItem, { job: conflict, selected: false, onSelect: noop }));
  assert.match(conflictRow, /Conflicts: Work arrangement, Locations/);
  assert.match(conflictRow, /Strong alignment/);
  assert.doesNotMatch(conflictRow, /Preference conflict/);
  const [payroll] = toListJobs([byTitle("Payroll Clerk")], "other");
  assert.doesNotMatch(text(renderToHtml(JobListItem, { job: payroll, selected: false, onSelect: noop })), /88/, "the AI score is not on the card");
});

test("3E: job details explain the match, keep the AI analysis apart and ask before any AI request", async () => {
  const Panel = await compileComponent(here("components/discover/JobDetailsPanel.jsx"));
  const idle = { busy: false, message: "", error: "", run: () => assert.fail("no AI request while rendering") };
  const job = detailOf(byTitle("Backend Developer Intern"));
  const html = text(renderToHtml(Panel, { job, tab: "recommended", reanalyze: idle }));
  assert.match(html, /How this job matches your profile/);
  assert.match(html, /Good alignment/);
  // <q> adds its quotation marks in the browser.
  assert.match(html, /The posting says Experience with Flask or Django Flask: Verified match Django: Related skill \(through Flask\)/);
  assert.match(html, /Project · Course Planner · Flask Built a Flask web app in Python that stores plans in PostgreSQL/);
  assert.match(html, /Your preferences/);
  // Phase 3F (Decision 3): the one-step "AI analysis (optional)" section
  // is replaced by optional AI career insights, loaded only for this job
  // and asking before any request (its dialog starts closed).
  assert.match(html, /Optional AI career insights/);
  assert.doesNotMatch(html, /Get AI analysis|AI analysis \(optional\)/);
  assert.match(html, /not a prediction of an interview or an offer/);
  assert.doesNotMatch(html, /Preference Compatibility|AI score breakdown|Get AI career insights for this job\?/, "old fit view replaced; dialog closed");
  const source = read("./components/discover/CareerInsights.jsx");
  assert.match(source, /onClick=\{\(\) => setConfirming\("new"\)\}/, "the button opens the dialog first");
  assert.match(source, /"Get AI career insights for this job\?"/);
  assert.match(read("./components/discover/JobDetailsPanel.jsx"), /lazy\(\(\) => import\("\.\/CareerInsights"\)\)/);

  // Phase 3F: the label is about skills and experience; the conflict is
  // reported beside it and explains the lower place.
  const conflict = text(renderToHtml(Panel, { job: detailOf(byTitle("Software Engineering Intern", "Lone Star Labs")), tab: "recommended", reanalyze: idle }));
  assert.match(conflict, /Skills and experience Strong alignment Your preferences 2 preference conflicts/);
  assert.match(conflict, /so it is ranked 2 steps lower than its qualifications alone would place it/);
  const data = text(renderToHtml(Panel, { job: detailOf(byTitle("Data Analyst Intern")), tab: "other", reanalyze: idle }));
  assert.match(data, /limited to Maryland by the posting. Only you know whether that includes you/);
  assert.match(data, /Quoted only. It never changes the label/);
  const thin = text(renderToHtml(Panel, { job: detailOf(byTitle("Intern")), tab: "other", reanalyze: idle }));
  assert.match(thin, /Not enough information/);
  assert.match(thin, /too little text to compare/);
});

test("3E: the Dashboard's top jobs show the local label and what is matched", async () => {
  const TopJobs = await compileComponent(here("components/dashboard/TopJobs.jsx"));
  const html = text(renderToHtml(TopJobs, { jobs: fixture.dashboard.top_discovered_jobs, onViewJob: noop, onDiscover: noop }));
  assert.match(html, /Strong alignment/);
  assert.match(html, /Good alignment/);
  // Phase 3G: qualifications (an "or" group counts once), the explanation's word.
  assert.match(html, /3 of 3 required qualifications matched/);
  assert.doesNotMatch(html, /\d+%/);
});

test("3E: Resume understanding offers Ignore per item and Leave out per skill; no new AI endpoint", async () => {
  const Section = await compileComponent(here("./components/profile/EvidenceSection.jsx"));
  const evidence = JSON.parse(read("./testing/fixtures/evidence_3d.json")).rich;
  const html = text(
    renderToHtml(Section, {
      profile: { version: 3, matching_exclusions: ["SQL"] },
      active: true,
      api: async () => assert.fail("no request while rendering"),
      initialEvidence: evidence,
      initialTab: "skills",
      onOpen: noop,
    })
  );
  assert.match(html, /Ignore in matching/);
  assert.match(html, /Leave this skill out of matching/);
  assert.match(html, /Use this skill in matching again/, "SQL is excluded and can be restored");
  assert.match(html, /Excluded from matching/);
  assert.match(html, /Your resume and profile are not changed/);
  assert.doesNotMatch(html, /does not use this view yet/);
});

test("3E: a skill left out of matching stays reversible after the resume is removed", async () => {
  const Section = await compileComponent(here("./components/profile/EvidenceSection.jsx"));
  const evidence = JSON.parse(read("./testing/fixtures/evidence_3d.json")).no_resume;
  const props = { active: true, api: async () => assert.fail("no request while rendering"), initialEvidence: evidence, initialTab: "skills", onOpen: noop };
  const html = text(renderToHtml(Section, { ...props, profile: { version: 3, matching_exclusions: ["Python"] } }));
  assert.match(html, /No resume to read yet/);
  assert.match(html, /Skills left out of job matching/);
  assert.match(html, /Python/);
  assert.match(html, /Use this skill in matching again/);
  const none = text(renderToHtml(Section, { ...props, profile: { version: 3, matching_exclusions: [] } }));
  assert.doesNotMatch(none, /Skills left out of job matching/);
});

test("3E: Profile helper text and pages say matching needs no AI", () => {
  const summary = read("./components/discover/DiscoverySummary.jsx");
  assert.match(summary, /Find & Save Jobs/);
  assert.doesNotMatch(summary, /one analysis per new job/);
  const page = read("./pages/DiscoverJobsPage.jsx");
  assert.doesNotMatch(page, /It uses AI credits - one analysis per new job/);
  const app = read("./App.jsx");
  assert.match(app, /lazy\(\(\) => import\("\.\/pages\/DiscoverJobsPage"\)\)/, "Discover loads on first open");
});

// Phase 3F: an earlier AI analysis is historical and read-only; it is never
// shown without its note and never mixed into the local comparison.
test("3E: an earlier AI analysis stays readable, with its note, apart from the local match", () => {
  const panel = read("./components/discover/JobDetailsPanel.jsx");
  const start = panel.indexOf('<Section title="Earlier AI analysis (historical)"');
  assert.ok(start > 0);
  const section = panel.slice(start, panel.indexOf("</Section>", start));
  assert.match(section, /Kept as it was and never updated/);
  assert.match(section, /\{notice && \(/, "an old score is never shown without its note");
  assert.match(panel, /const historical = isSaved && Boolean\(match\) && item\.analysis !== "none";/);
});

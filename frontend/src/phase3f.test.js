// Phase 3F: flexible and strict preferences, the free local explanation
// and guidance, optional AI career insights (shown from real backend
// responses with a mocked AI), local trends, and the visual review
// corrections. Synthetic data only; nothing here calls the backend.
import assert from "node:assert/strict";
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

import { insightErrorText, insightSections, outdatedText, rejectedSummary } from "./careerInsights.js";
import { DEFAULT_FILTERS, filterJobs, overflowSides, toListJobs } from "./discovery.js";
import { isFilteredOut, localMatchOf, localTabFor, preferenceSummary, requirementCountText } from "./localMatch.js";
import { PREFERENCE_MODES, isDirty, preferenceModesOf, toForm, toRequestBody } from "./profile.js";
import { compileComponent, compileModule, renderToHtml } from "./testing/compileComponent.js";

const here = (path) => fileURLToPath(new URL(path, import.meta.url));
const read = (path) => readFileSync(here(path), "utf8");
const fixture = JSON.parse(read("./testing/fixtures/matching_3e.json"));
const insights = JSON.parse(read("./testing/fixtures/insights_3f.json"));
const RAW = fixture.jobs.jobs;
const byTitle = (title, company) => RAW.find((job) => job.title === title && (!company || job.company === company));
const detailOf = (raw) => ({ ...raw, local_match: fixture.details[String(raw.id)] });
const text = (html) => html.replace(/<[^>]+>/g, " ").replace(/&quot;/g, '"').replace(/&#x27;/g, "'").replace(/&amp;/g, "&").replace(/\s+/g, " ");
const noop = () => {};

const LocalMatch = await compileComponent(here("./components/discover/LocalMatch.jsx"));
const LocalGuidance = await compileComponent(here("./components/discover/LocalGuidance.jsx"));
const JobListItem = await compileComponent(here("./components/discover/JobListItem.jsx"));
const InsightsModule = await compileModule(here("./components/discover/CareerInsights.jsx"));
const Insights = InsightsModule.default;
const { TrendsContent } = await compileModule(here("./components/discover/JobTrendsDrawer.jsx"));

// ---------------------------------------------------------------- preferences (Decision 2)

test("3F: an account without saved modes stays flexible; nothing becomes strict by itself", () => {
  const modes = preferenceModesOf({ work_arrangements: ["Remote"] });
  assert.deepEqual(modes, { work_arrangements: "prefer", employment_types: "prefer", preferred_locations: "prefer", excluded_keywords: "exclude" });
  // Damaged or unexpected stored values fall back to the default, never to "only".
  assert.equal(preferenceModesOf({ preference_modes: { work_arrangements: "always", employment_types: 3 } }).work_arrangements, "prefer");
  const profile = { work_arrangements: ["Remote"], preferred_locations: [], employment_types: [] };
  const form = toForm("job_preferences", profile);
  assert.equal(isDirty("job_preferences", profile, form), false, "opening the form changes nothing");
  assert.equal(toRequestBody("job_preferences", form).preference_modes.work_arrangements, "prefer");
  // Strict only when the person chooses it.
  const chosen = toRequestBody("job_preferences", { ...form, preference_modes: { ...form.preference_modes, preferred_locations: "only" } });
  assert.equal(chosen.preference_modes.preferred_locations, "only");
  assert.ok(isDirty("job_preferences", profile, { ...form, preference_modes: { ...form.preference_modes, preferred_locations: "only" } }));
  // Only this section sends modes.
  assert.equal("preference_modes" in toRequestBody("identity", toForm("identity", {})), false);
  for (const config of Object.values(PREFERENCE_MODES)) {
    assert.equal(config.options[0].value, config.fallback, "the default is listed first");
  }
});

test("3F: a flexible conflict ranks lower but stays recommended; a strict filter keeps the job, out of the main list", () => {
  const conflict = byTitle("Software Engineering Intern", "Lone Star Labs");
  assert.equal(localTabFor(conflict), "recommended");
  const filtered = RAW.filter((job) => isFilteredOut(localMatchOf(job)));
  assert.deepEqual(filtered.map((job) => job.title).sort(), ["Payroll Clerk", "Senior Software Engineer", "Web Developer Intern (Commission Only)"]);
  for (const job of filtered) assert.equal(localTabFor(job), "other", "kept, under Other saved");
  // "View filtered-out jobs" shows exactly them, and nothing else is lost.
  const other = toListJobs(RAW.filter((job) => localTabFor(job) === "other"), "other");
  assert.equal(filterJobs(other, { ...DEFAULT_FILTERS, excluded: "only" }).length, filtered.length);
  const page = read("./pages/DiscoverJobsPage.jsx");
  assert.match(page, /View filtered-out jobs/);
  assert.match(page, /excluded: "only"/);
});

test("3F: a filtered row says why in words; a row has one label, no status badge, up to three technologies", async () => {
  const [payroll] = toListJobs([byTitle("Payroll Clerk")], "other");
  const html = renderToHtml(JobListItem, { job: payroll, selected: false, onSelect: noop, now: new Date("2026-12-17") });
  assert.match(text(html), /Filtered out by your strict employment type preference/);
  assert.equal((html.match(/match-label-pill/g) || []).length, 1);
  assert.doesNotMatch(html, /status-badge|job-row-status/);
  const [backend] = toListJobs([byTitle("Backend Developer Intern")], "recommended");
  const row = text(renderToHtml(JobListItem, { job: backend, selected: false, onSelect: noop, now: new Date("2026-12-17") }));
  // Phase 3G: the row names the candidate's matched skills, labelled -
  // never the posting's options (Java, Django) as if they were matched.
  const tech = row.match(/Matched: ([^]*?)\s*$/)?.[1] || "";
  assert.ok(tech && tech.split(" · ").length <= 3, tech);
  assert.match(row, /Hybrid · Internship/);
  assert.match(row, /2 of 3 required qualifications matched/);
  assert.match(row, /Matched: Python · Flask\s*$/);
  assert.doesNotMatch(row, /Java|Django/);
});

// ---------------------------------------------------------------- explanation (items 2, 3, 6, 7, 8)

test("3F: explanation text is written from the results, never contradicting them", () => {
  for (const raw of RAW) {
    const detail = fixture.details[String(raw.id)];
    const coverage = detail.coverage?.required || {};
    const summary = (detail.explanation?.summary || []).join(" ");
    assert.doesNotMatch(summary, /no gap found/i, raw.title);
    if (coverage.total && coverage.covered < coverage.total) {
      assert.doesNotMatch(summary, /\bAll \d+ required/, raw.title);
      const expected = coverage.covered === 0 ? `None of the ${coverage.total} required` : `${coverage.covered} of ${coverage.total} required`;
      assert.match(summary, new RegExp(expected), raw.title);
    }
  }
});

test("3F: skills and preferences are shown as two dimensions; preferences compact, conflicts first", () => {
  const raw = detailOf(byTitle("Software Engineering Intern", "Lone Star Labs"));
  const html = text(renderToHtml(LocalMatch, { job: raw, onOpenProfile: noop }));
  assert.match(html, /Skills and experience Strong alignment Your preferences 2 preference conflicts/);
  const prefs = preferenceSummary(raw.local_match);
  assert.equal(prefs.text, "5 aligned, 2 conflicts");
  assert.match(html, /5 aligned, 2 conflicts Conflict Location: .* Conflict Work arrangement: .* View all preferences/);
  // The full table is closed until asked for, and lists only what is set.
  assert.doesNotMatch(html, /Not configured/);
  // Rule versions sit under "Technical details", not in the explanation.
  const [main, technical] = html.split("Technical details");
  // Phase 4D.2.2: 4d21.2 is kept out of the explanation too.
  // Phase 4D.2.3: and 4d21.3.
  assert.doesNotMatch(main, /3[fg]\.1|4d2\.1|4d21\.[123]|rules version/i);
  // Phase 4D.2 (changed assertion): was /Matching rules 3g\.3/ (Phase 3G.2 rules, was 3g.2); the fixture
  // now comes from matching rules 4d2.1 (experience attribution).
  // Phase 4D.2.1 (changed assertion): was /Matching rules 4d2\.1/; matching rules 4d21.1 (alternative qualifications).
  // Phase 4D.2.2 (changed assertion): was /Matching rules 4d21\.1/; matching rules 4d21.2 (qualification generalisation).
  // Phase 4D.2.3 (changed assertion): was /Matching rules 4d21\.2/; matching rules 4d21.3 (qualification accuracy finalization).
  // Phase 4D.2.4 (changed assertion): was /Matching rules 4d21\.3/; matching rules 4d21.4 (qualification safety finalization).
  // Phase 4D FINAL (changed assertion): was /Matching rules 4d21\.4/; matching rules 4d21.5 (qualification safety containment).
  // Phase 4D release preparation (changed assertion): was /Matching rules 4d21\.5/; matching rules 4d21.6 (F1).
  assert.match(technical, /Matching rules 4d21\.6/);
});

test("3F: requirement counts separate qualification groups from individual technologies", () => {
  const backend = fixture.details[String(byTitle("Backend Developer Intern").id)];
  assert.equal(requirementCountText(backend), "3 required qualifications · 5 individual technologies mentioned (one of several options counts once)");
  const plain = fixture.details[String(byTitle("Software Engineering Intern", "Lone Star Labs").id)];
  assert.equal(requirementCountText(plain), "3 required qualifications");
});

test("3F: evidence starts collapsed and can be expanded and collapsed all at once", () => {
  const source = read("./components/discover/LocalMatch.jsx");
  assert.match(source, /Expand all evidence/);
  assert.match(source, /Collapse all evidence/);
  const html = renderToHtml(LocalMatch, { job: detailOf(byTitle("Backend Developer Intern")), onOpenProfile: noop });
  assert.doesNotMatch(html, /<details[^>]*class="[^"]*req-evidence[^"]*"[^>]* open/, "no evidence open by default");
});

// ---------------------------------------------------------------- guidance (spec 7-10)

test("3F: guidance marks new project ideas as practice, and never claims a missing skill", () => {
  const raw = detailOf(byTitle("Backend Developer Intern"));
  const html = text(renderToHtml(LocalGuidance, { guidance: raw.local_match.guidance, application: null }));
  assert.match(html, /Docker No supporting evidence found If you have used Docker, add a real example/);
  assert.match(html, /do not claim experience you do not have/);
  assert.match(html, /AWS Learning opportunity Preferred in this posting, not required/);
  assert.doesNotMatch(html, /preferred · preferred|Preferred, no evidence found · preferred/i);
  assert.match(html, /Suggestions only: your resume is never changed by this app/);
  assert.match(html, /Nothing is created automatically/);
  assert.doesNotMatch(html, /Open interview preparation/, "no application, no interview link");
});

test("3F: interview preparation links to an existing application and marks topics already practised", () => {
  const guidance = structuredClone(fixture.details[String(byTitle("Backend Developer Intern").id)].guidance);
  guidance.interview.topics[0].covered = true;
  const html = text(
    renderToHtml(LocalGuidance, {
      guidance,
      application: { id: 4, status: "Applied", interview_rounds: 1, practice_questions: 2 },
      onOpenInterviews: noop,
    })
  );
  assert.match(html, /Open interview preparation/);
  assert.match(html, /How you used Python in Course Planner \(project\)\. Already in your practice questions/);
  assert.equal((html.match(/Already in your practice questions/g) || []).length, 1, "only the covered topic");
  const none = text(renderToHtml(LocalGuidance, { guidance, application: { id: 4, status: "Saved", interview_rounds: 0, practice_questions: 0 }, onOpenInterviews: noop }));
  assert.doesNotMatch(none, /Open interview preparation/);
});

// ---------------------------------------------------------------- AI career insights (spec 5, 6, 14, 17)

test("3F: insights show advice apart from the facts this app assembled, and list what was left out", () => {
  const content = insights.available.insight.content;
  const sections = insightSections(content);
  assert.equal(sections[0].title, "Role overview");
  const fit = sections.find((section) => section.key === "fit").items[0];
  assert.deepEqual(fit.facts, ["Course Planner (Academic project): PostgreSQL, Python, Flask"]);
  const html = text(renderToHtml(InsightsModule.InsightContent, { content }));
  assert.match(html, /From your profile: Course Planner/);
  // Phase 3G.1: "Posting:" became "Posting requirement:" (facts, posting requirements and AI suggestions labelled apart).
  assert.match(html, /Posting requirement: Python, PostgreSQL/);
  const summary = rejectedSummary(content);
  assert.equal(summary.count, 1);
  assert.match(summary.text, /1 suggestion was left out/);
  assert.doesNotMatch(JSON.stringify(sections), /90%/);
});

test("3F: insight states render from real responses; nothing is requested while rendering", () => {
  const states = {};
  for (const [name, view] of Object.entries(insights)) {
    states[name] = text(renderToHtml(Insights, { jobId: 1, initialView: view }));
    assert.doesNotMatch(states[name], /Get AI career insights for this job\?/, `${name}: the dialog starts closed`);
  }
  assert.match(states.none, /Get AI career insights/);
  assert.match(states.none, /Uses AI credits/);
  assert.match(states.available, /Why your background may fit/);
  assert.match(states.available, /AI text can be wrong/);
  assert.match(states.outdated, new RegExp(outdatedText(["profile_changed"]).slice(0, 30)));
  assert.match(states.outdated, /Get updated insights/);
  assert.match(states.unavailable, /AI is not set up on this server/);
  assert.doesNotMatch(states.unavailable, />Get AI career insights</);
  // Errors are explained without codes, and say nothing was saved.
  assert.match(insightErrorText({ code: "ai_service_timeout" }), /Nothing was saved and it was not retried/);
  // Phase 3G: after a timeout the provider may still bill; the text says so.
  assert.match(insightErrorText({ code: "ai_service_timeout" }), /whether it was billed is unknown/);
  assert.match(insightErrorText({ code: "ai_credits_exhausted" }), /Nothing was saved/);
});

test("3F: the consent dialog lists what is sent and what never is, from the server", () => {
  const html = text(renderToHtml(InsightsModule.ConsentLists, { request: insights.none.request }));
  for (const line of insights.none.request.sent) assert.ok(html.includes(line), line);
  for (const line of insights.none.request.never_sent) assert.ok(html.includes(line), line);
  assert.match(html, /Skills you left out of matching and evidence you ignored/);
  // Phase 3G: shorter, but cost, cancelling, storage and the limits of the checks stay before sending.
  assert.match(html, /Uses AI credits: one request when you press Send/);
  assert.match(html, /Cancel sends nothing/);
  assert.match(html, /saved for this job until you remove them \(free\)/);
  assert.match(html, /the checks cannot catch every mistake/);
  assert.match(html, /hiring company's name/);
  assert.match(html, /past employers/);
});

test("3F: AI career insights are loaded only for an opened saved job; reading is free and no page reanalyzes", () => {
  const panel = read("./components/discover/JobDetailsPanel.jsx");
  assert.match(panel, /lazy\(\(\) => import\("\.\/CareerInsights"\)\)/);
  assert.match(panel, /isSaved && match && showPart\("ai"\)/);
  const component = read("./components/discover/CareerInsights.jsx");
  const effect = component.slice(component.indexOf("useEffect("), component.indexOf("const request = async"));
  assert.doesNotMatch(effect, /method: "POST"|confirm=true/, "opening only reads");
  // No page or component calls the deprecated reanalysis endpoint.
  const files = [];
  const walk = (dir) => {
    for (const name of readdirSync(dir)) {
      const path = join(dir, name);
      if (statSync(path).isDirectory()) walk(path);
      else if (/\.(jsx?|mjs)$/.test(name) && !/\.test\.js$/.test(name)) files.push(path);
    }
  };
  walk(here("."));
  for (const file of files) assert.doesNotMatch(readFileSync(file, "utf8"), /\/reanalyze/, file);
});

// ---------------------------------------------------------------- trends (spec 11)

test("3F: trends describe the chosen postings only, warn on small sets and use no AI", () => {
  const html = text(
    renderToHtml(TrendsContent, {
      trends: {
        postings: 4,
        warning: "Only 4 postings - too few to show a pattern. Treat these counts as a summary of these postings only.",
        headline: "3 of 4 postings in the current results require Python.",
        note: "Counts describe the current results only, not the job market. Each posting counts once; reposts are merged.",
        reposts_merged: 1,
        required_skills: [{ name: "Python", count: 3, of: 4, text: "3 of 4", note: "1 of these accept it as one of several options" }],
        skills_to_review: [{ name: "Docker", text: "2 of 4 postings require it; your profile shows no evidence of it" }],
        work_arrangements: [{ name: "Hybrid", count: 2, of: 4, text: "2 of 4" }],
        uses_ai: false,
      },
    })
  );
  assert.match(html, /Only 4 postings - too few to show a pattern/);
  assert.match(html, /not the job market/);
  assert.match(html, /1 repeated posting was merged/);
  assert.match(html, /No evidence in your profile does not mean you lack a skill/);
  assert.match(html, /no AI, nothing sent anywhere/);
  assert.doesNotMatch(html, /%/);
  assert.match(read("./components/discover/DiscoverySummary.jsx"), /What your saved jobs ask for/);
});

// ---------------------------------------------------------------- layout corrections (items 1, 5, 10)

test("3F: the tab row says which side hides tabs, and the active tab is scrolled into view", () => {
  assert.deepEqual(overflowSides({ scrollLeft: 0, scrollWidth: 300, clientWidth: 300 }), { before: false, after: false });
  assert.deepEqual(overflowSides({ scrollLeft: 0, scrollWidth: 420, clientWidth: 300 }), { before: false, after: true });
  assert.deepEqual(overflowSides({ scrollLeft: 120, scrollWidth: 420, clientWidth: 300 }), { before: true, after: false });
  assert.deepEqual(overflowSides({ scrollLeft: 60, scrollWidth: 420, clientWidth: 300 }), { before: true, after: true });
  const tabs = read("./components/discover/DiscoveryTabs.jsx");
  assert.match(tabs, /scrollIntoView\?\.\(\{ block: "nearest", inline: "nearest" \}\)/);
  assert.match(tabs, /\[active, measure\]/, "follows the active tab");
});

test("3F: phones show one part of the details at a time and keep each part's scroll position", () => {
  const panel = read("./components/discover/JobDetailsPanel.jsx");
  for (const label of ["Overview", "Match details", "Job description", "AI insights"]) {
    assert.match(panel, new RegExp(`"${label}"`));
  }
  assert.match(panel, /scrolls\.current\[part\] = window\.scrollY/);
  assert.match(panel, /window\.scrollTo\(\{ top: scrolls\.current\[part\] \|\| 0, behavior: "instant" \}\)/);
  // Only a change of part restores the position: a refreshed job (a new
  // match object) must not move the page.
  assert.match(panel, /\}, \[part, phone, hasMatch\]\);/);
  assert.match(panel, /aria-current=\{part === key \? "true" : undefined\}/);
  const css = read("./styles/discover.css");
  assert.match(css, /\.jd-actions-top \{\n {4}position: sticky;/, "wide screens: actions stay in view");
  assert.match(css, /background: var\(--color-card\);/);
});

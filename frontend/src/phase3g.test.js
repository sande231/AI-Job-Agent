// Phase 3G: no unintended AI spending (every paid call carries an explicit
// confirmation, the insight dialog's consent key, credit notes beside the
// buttons that spend), and the match display and copy fixes. Synthetic
// data only; nothing here calls the backend.
import assert from "node:assert/strict";
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

import { INSIGHT_CONSENT, insightErrorText } from "./careerInsights.js";
import { compileModule, renderToHtml } from "./testing/compileComponent.js";

const here = (path) => fileURLToPath(new URL(path, import.meta.url));
const read = (path) => readFileSync(here(path), "utf8");
const insights = JSON.parse(read("./testing/fixtures/insights_3f.json"));
const text = (html) => html.replace(/<[^>]+>/g, " ").replace(/&quot;/g, '"').replace(/&#x27;/g, "'").replace(/&amp;/g, "&").replace(/\s+/g, " ");

const InsightsModule = await compileModule(here("./components/discover/CareerInsights.jsx"));
const Insights = InsightsModule.default;

function sourceFiles(dir) {
  const out = [];
  for (const name of readdirSync(dir)) {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) {
      if (name !== "testing") out.push(...sourceFiles(path));
    } else if (/\.(js|jsx)$/.test(name) && !/\.test\.js$/.test(name)) {
      out.push(path);
    }
  }
  return out;
}

const PAID = /(generate-materials|form-assistance|generate-cover-letter|interview-questions\/generate|thank-you\/generate|summary\/suggest|career-insights\?|\/reanalyze|\/ai-match)/;

test("3G: every paid request in the app carries an explicit confirmation", () => {
  const calls = [];
  for (const file of sourceFiles(here("."))) {
    for (const line of readFileSync(file, "utf8").split("\n")) {
      if (/api(Request)?\(/.test(line) && PAID.test(line)) calls.push({ file, line });
    }
  }
  // Drawer, form answers, cover letter, practice questions, thank-you note, summary, insights.
  assert.ok(calls.length >= 7, `found ${calls.length}`);
  for (const { file, line } of calls) {
    assert.match(line, /confirm=true|confirm: true/, `${file}: ${line.trim()}`);
  }
  // The deprecated endpoints are never called by a page.
  for (const file of sourceFiles(here("."))) {
    assert.doesNotMatch(readFileSync(file, "utf8"), /\/reanalyze`|\/ai-match/, file);
  }
});

test("3G: insights are sent with the dialog's consent key; a changed payload reopens the dialog", () => {
  const component = read("./components/discover/CareerInsights.jsx");
  assert.match(component, /consent=\$\{key\}/);
  assert.match(component, /view\?\.request\?\.consent_key/);
  assert.match(component, /error\?\.code === "consent_outdated" && error\?\.details\?\.\[0\]\?\.request/);
  assert.match(component, /setConsentChanged\(true\);\n\s+setConfirming\(kind\);/);
  assert.ok(insights.none.request.consent_key, "the server sends a consent key with the description");
  const html = text(renderToHtml(InsightsModule.ConsentLists, { request: insights.none.request, changed: true }));
  assert.match(html, /What would be sent changed since you opened this/);
  assert.match(insightErrorText({ code: "consent_outdated" }), /Nothing was sent/);
  assert.match(insightErrorText({ code: "insight_not_saved_changed" }), /not saved\. The request may still count as used/);
});

test("3G: the consent text is short and makes no absolute promise about AI accuracy", () => {
  const all = Object.values(INSIGHT_CONSENT).join(" ");
  assert.doesNotMatch(all, /every suggestion is checked|always accurate|guarantee|never wrong/i);
  assert.match(INSIGHT_CONSENT.checked, /AI text can be wrong/);
  assert.ok(insights.none.request.sent.length <= 4, "sent list kept short");
  assert.ok(insights.none.request.never_sent.length <= 6, "never-sent list kept short");
});

test("3G: the credit note sits beside Generate and Regenerate; Remove says it is free", () => {
  const none = text(renderToHtml(Insights, { jobId: 1, initialView: insights.none }));
  assert.match(none, /Get AI career insights Uses AI credits One request, only after you confirm\./);
  const available = text(renderToHtml(Insights, { jobId: 1, initialView: insights.available }));
  assert.match(available, /Regenerate Uses AI credits One request, only after you confirm\. Remove Free - no AI request\./);
});

// ---------------------------------------------------------------- match display (Northwind)
// Real responses of this backend (backend/test_phase3g_display.py): the
// Northwind Apps Backend Developer Intern posting from the 3F screenshots
// 01 and 05 - "Python or Java", "Django or Flask", Docker (three required
// qualifications, five technologies); AWS and Redis preferred.

const display = JSON.parse(read("./testing/fixtures/display_3g.json"));
const JobListItem = (await compileModule(here("./components/discover/JobListItem.jsx"))).default;
const JobDetailsPanel = (await compileModule(here("./components/discover/JobDetailsPanel.jsx"))).default;
const LocalMatch = (await compileModule(here("./components/discover/LocalMatch.jsx"))).default;
const LocalGuidance = (await compileModule(here("./components/discover/LocalGuidance.jsx"))).default;
const { TrendsContent } = await compileModule(here("./components/discover/JobTrendsDrawer.jsx"));
const { toListJobs } = await import("./discovery.js");
const { postingRequirements, requirementsSummary } = await import("./requirements.js");
const { requirementCountText } = await import("./localMatch.js");
const { preferenceUse } = await import("./profileWorkspace.js");
const noop = () => {};
const idle = { busy: false, message: "", error: "", run: noop };

test("3G Northwind (view 01): the card says 2 of 3 and names only Python and Flask as matched", () => {
  const [row] = toListJobs([display.list_job], "recommended");
  const html = text(renderToHtml(JobListItem, { job: row, selected: false, onSelect: noop, now: new Date("2026-12-17") }));
  assert.match(html, /2 of 3 required qualifications matched/);
  assert.match(html, /Matched: Python · Flask/);
  assert.doesNotMatch(html, /Java|Django|5 required/);
});

test("3G Northwind (view 05): the posting section counts 3 required qualifications naming 5 technologies", () => {
  const found = postingRequirements(display.details.requirements);
  assert.deepEqual(found.requiredQualifications.map((item) => item.value), ["Python or Java", "Django or Flask", "Docker"]);
  assert.deepEqual(found.preferredQualifications.map((item) => item.value), ["AWS", "Redis"]);
  assert.equal(requirementsSummary(found), "3 required (5 technologies) · 2 preferred");
  // The two "or" groups are qualifications, not "Either / or" extras.
  assert.deepEqual(found.choices.map((item) => item.value), []);

  const html = renderToHtml(JobDetailsPanel, { job: display.details, tab: "recommended", reanalyze: idle });
  const plain = text(html);
  assert.match(plain, /What the posting asks for/);
  assert.match(plain, /3 required \(5 technologies\) · 2 preferred/);
  assert.doesNotMatch(plain, /5 required\b/);
  assert.match(plain, /Required qualifications 3/);
  assert.match(plain, /5 technologies named; one of several options counts once\./);
  assert.match(plain, /Preferred qualifications 2/);
});

test("3G Northwind: the match details and the count line agree - 2 of 3 through Python and Flask", () => {
  const raw = display.details;
  assert.equal(requirementCountText(raw.local_match), "3 required qualifications · 5 individual technologies mentioned (one of several options counts once)");
  const html = text(renderToHtml(LocalMatch, { job: raw, onOpenProfile: noop }));
  assert.match(html, /2 of 3 required qualifications are matched: Python \(for Python or Java\) and Flask \(for Django or Flask\)/);
  assert.doesNotMatch(html, /used Java|used Django/);
});

test("3G Northwind: guidance names Python and Flask and keeps required and preferred apart", () => {
  const guidance = display.details.local_match.guidance;
  const html = text(renderToHtml(LocalGuidance, { guidance, application: null }));
  // Requirements already met are listed by the skill that meets them.
  assert.match(html, /Already shown: Python \(for Python or Java\), Flask \(for Django or Flask\)\. Be ready to explain how you used them\./);
  assert.match(html, /How you used Python in Course Planner \(project\)\. How you used Flask in Course Planner \(project\)\./);
  assert.doesNotMatch(html, /Already shown: Python or Java|used Java|used Django|how you used Python or Java/);
  const steps = Object.fromEntries(guidance.skill_gaps.map((gap) => [gap.text, gap.step]));
  assert.equal(steps["Python or Java"], "Be ready to explain how you used Python from Course Planner (project).");
  assert.equal(steps["Django or Flask"], "Be ready to explain how you used Flask from Course Planner (project).");
  const preferred = guidance.skill_gaps.filter((gap) => gap.class === "preferred");
  assert.deepEqual(preferred.map((gap) => gap.text), ["AWS", "Redis"]);
  assert.ok(preferred.every((gap) => !/required/i.test(gap.label)));
});

test("3G trends: required outright vs accepted as an option; actual frequencies; the scope is explained", () => {
  const options = display.trends_options;
  assert.match(options.headline, /6 postings require Python and 2 more accept it as an option/);
  const html = text(renderToHtml(TrendsContent, { trends: display.trends }));
  assert.doesNotMatch(html, /Often required/);
  // Phase 3G.1: skills are one compact table (postings, outright or as an
  // option, and your evidence), so the separate "not yet shown" list and
  // the long per-row note became columns. Same facts, fewer words.
  assert.match(html, /Skill Postings Your evidence/);
  assert.match(html, /Docker 1 of 4 No evidence/);
  assert.match(html, /4 postings counted: 4 in Recommended\. Skipped search results are never saved/);
  assert.match(html, /Python 4 of 4 \(1 as an option\) Verified/);
  assert.match(html, /No evidence in your profile does not mean you lack a skill/);
  // Python is shown in the candidate's project: neither it nor Java (its alternative) is a gap.
  assert.ok(!display.trends.skills_to_review.some((row) => ["Python", "Java"].includes(row.name)));
});

test("3G preferences: the note follows the chosen mode at once (flexible, strict, warn, exclude)", () => {
  assert.match(preferenceUse("work_arrangements", { work_arrangements: "prefer" }).text, /In matching \(flexible\): .* ranked lower in Best match order - still shown/);
  // Phase 3G.1: shorter wording ("stays in your results" -> "stays"); the same meaning.
  assert.match(preferenceUse("work_arrangements", { work_arrangements: "only" }).text, /In matching \(strict\): .* Other saved > Filtered out - kept, never deleted\. A posting that does not say stays, shown as unknown\./);
  assert.match(preferenceUse("excluded_keywords", { excluded_keywords: "warn" }).text, /stays in your results, marked with a warning and ranked lower/);
  assert.match(preferenceUse("excluded_keywords", {}).text, /moves to Other saved > Filtered out/);
  for (const key of ["employment_types", "preferred_locations", "work_arrangements", "excluded_keywords"]) {
    assert.doesNotMatch(preferenceUse(key, {}).text, /exact position|#\d|top \d/i);
  }
  // The edit form reads the note from the mode being edited, not the saved one.
  const card = read("./components/profile/ProfileSectionCard.jsx");
  assert.match(card, /noteFor\(field\.key, form\.preference_modes\)/);
  assert.match(read("./pages/ProfilePage.jsx"), /fieldNotes=\{preferenceUse\}/);
});

test("3G copy: no internal phase names in what users read; earlier AI analyses start folded", () => {
  for (const file of sourceFiles(here("."))) {
    const lines = readFileSync(file, "utf8").split("\n").filter((line) => !/^\s*(\/\/|\*|\/\*|\{\/\*)/.test(line));
    for (const line of lines) assert.doesNotMatch(line, /\(Phase 3[A-Z]\)|"[^"]*Phase \d[^"]*"/, `${file}: ${line.trim()}`);
  }
  assert.match(read("./components/discover/JobDetailsPanel.jsx"), /title="Earlier AI analysis \(historical\)" icon=\{History\} collapsible defaultOpen=\{false\}/);
  assert.match(read("./components/applications/ApplicationAnalysis.jsx"), /<Disclosure title="Earlier AI analysis \(historical\)"/);
});

test("3G insights: statements about you come from the checked facts, never the AI's words", async () => {
  const { insightSections } = await import("./careerInsights.js");
  const content = insights.available.insight.content;
  const sections = insightSections(content);
  const fit = sections.find((section) => section.key === "fit").items[0];
  assert.deepEqual(fit.evidence, [
    "Python: met through Python - Course Planner (Academic project)",
    "PostgreSQL: met through PostgreSQL - Course Planner (Academic project)",
  ]);
  assert.equal(fit.advice, "");
  assert.equal(fit.replaced, true);
  const overview = sections.find((section) => section.key === "role_overview");
  assert.match(overview.postingFacts, /^Software Engineering Intern at Example Co/);
  // The rendered card: the checked line, never the AI's statement.
  const html = text(renderToHtml(InsightsModule.InsightContent, { content }));
  assert.match(html, /Checked against your profile: Python: met through Python - Course Planner \(Academic project\)/);
  assert.doesNotMatch(html, /Your project work shows/);
  assert.match(html, /From the posting: Software Engineering Intern at Example Co/);
  assert.ok(!JSON.stringify(sections).includes("Your project work shows"));
});

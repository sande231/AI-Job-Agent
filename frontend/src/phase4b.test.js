// Phase 4B: duplicate postings in Discover - one card per opportunity,
// its sources, possible duplicates and the person's decisions (asked
// first, undoable), and the Find & Save run summary. Synthetic data only.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

import { discoverySummary, toListJob } from "./discovery.js";
import {
  confirmation,
  duplicateInfo,
  oneCardPerOpportunity,
  possibleText,
  reviewCount,
  runSummaryText,
  safeLink,
  sourceFacts,
  sourcesText,
} from "./duplicates.js";
import { compileComponent, renderToHtml } from "./testing/compileComponent.js";

const here = (path) => fileURLToPath(new URL(path, import.meta.url));
const read = (path) => readFileSync(here(path), "utf8");
const text = (html) => html.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim();

const job = (id, duplicates) => ({ id, title: `Data Analyst ${id}`, company: "Example Co", status: "Discovered", duplicates });

const SOURCES = {
  opportunity_id: 1,
  representative: true,
  sources: 2,
  source_ids: [1, 2],
  possible_duplicates: 1,
  grouped_by_you: false,
  representative_chosen_by_you: false,
  application_in_opportunity: null,
  sources_detail: [
    { id: 1, title: "Data Analyst", source: "Employer Feed", source_type: "Employer's job system", location: "Baltimore, MD",
      job_url: "https://jobs.example.com/acme/jobs/123456", posted_at: "2026-12-01T08:00:00Z", description_partial: false,
      requisition_id: "R-1001", representative: true, application: null, why: [] },
    { id: 2, title: "Data Analyst", source: "Board B", source_type: "Job board", location: "Baltimore, MD",
      job_url: "javascript:alert(1)", posted_at: null, description_partial: true, requisition_id: "R-1001",
      representative: false, application: { id: 9, status: "Saved" }, why: ["Same employer requisition ID."] },
  ],
  possible: [
    { id: 5, title: "Data Analyst", source: "Board C", source_type: "Job board", location: "Towson, MD",
      job_url: "https://board-c.example.com/view/5555555", representative: true, application: null,
      why: ["Same job title at the same employer.", "Similar job description, different locations. Review before grouping."] },
  ],
};

// ---------------------------------------------------------------- helpers

test("4B: one card per opportunity - the posting shown for it; older responses keep every job", () => {
  const jobs = [job(1, { representative: true, sources: 2 }), job(2, { representative: false, sources: 2 }), job(3), job(4, null)];
  assert.deepEqual(oneCardPerOpportunity(jobs).map((j) => j.id), [1, 3, 4]);
  assert.deepEqual(duplicateInfo(job(3)), { opportunityId: 3, representative: true, sources: 1, possible: 0, groupedByYou: false });
  assert.equal(duplicateInfo(job(1, { sources: -4, possible_duplicates: "x" })).sources, 1);
});

test("4B: short, plain wording - no confidence figures", () => {
  assert.equal(sourcesText(1), "");
  assert.equal(sourcesText(3), "Available through 3 sources");
  assert.equal(possibleText(0), "");
  assert.equal(possibleText(1), "May be the same job as 1 other saved posting");
  assert.equal(possibleText(2), "May be the same job as 2 other saved postings");
  assert.equal(reviewCount({ opportunities_to_review: 4 }), 4);
  assert.equal(reviewCount(null), 0);
  for (const kind of ["group", "different", "separate", "representative"]) {
    const ask = confirmation(kind, { sources: 3, title: "Data Analyst" });
    assert.match(ask.message, /undo/i, kind);
    assert.doesNotMatch(`${ask.title} ${ask.message}`, /%|confidence|probab/i, kind);
  }
  assert.match(confirmation("group").message, /stays saved, with its own match and application/);
  assert.match(confirmation("separate", { sources: 3 }).message, /other 2 sources/);
});

test("4B: only http(s) links are offered, never fetched", () => {
  assert.equal(safeLink("https://jobs.example.com/p/1"), "https://jobs.example.com/p/1");
  for (const bad of ["javascript:alert(1)", "data:text/html,x", "/relative", "", null, 7, "ftp://example.com/x"]) {
    assert.equal(safeLink(bad), null, String(bad));
  }
  assert.deepEqual(sourceFacts(SOURCES.sources_detail[1]), ["Job board", "Baltimore, MD", "Short excerpt only", "Requisition R-1001"]);
});

test("4B: list rows say how many sources and possible duplicates a saved job has", async () => {
  const saved = toListJob(job(1, { representative: true, sources: 3, possible_duplicates: 2 }), "recommended");
  assert.equal(saved.sources, 3);
  assert.equal(saved.possibleDuplicates, 2);
  const live = toListJob(job(1, { sources: 3, possible_duplicates: 2 }), "live");
  assert.equal(live.sources, 1);
  assert.equal(live.possibleDuplicates, 0);

  const Row = await compileComponent(here("components/discover/JobListItem.jsx"));
  const html = text(renderToHtml(Row, { job: saved, selected: false, onSelect() {}, onKeyDown() {} }));
  assert.match(html, /Available through 3 sources/);
  assert.match(html, /May be the same job as 2 other saved postings/);
  const single = toListJob(job(4), "recommended");
  assert.doesNotMatch(text(renderToHtml(Row, { job: single, selected: false, onSelect() {}, onKeyDown() {} })), /sources|same job/);
});

// ---------------------------------------------------------------- sources section

test("4B: the sources section - summary, an accessible toggle, possible duplicates with their reasons", async () => {
  const Sources = await compileComponent(here("components/discover/DuplicateSources.jsx"));
  const html = renderToHtml(Sources, { jobId: 1, duplicates: SOURCES, onChanged() {} });
  const plain = text(html);
  assert.match(plain, /Available through 2 sources\. Details and match shown from Employer Feed\./);
  assert.match(html, /aria-expanded="false"/);
  assert.match(html, /aria-controls="/);
  assert.match(plain, /View all sources/);
  assert.match(plain, /Possible duplicates: 1 saved posting may be the same job\./);
  assert.match(plain, /Group as one job/);
  assert.match(plain, /These are different jobs/);
  assert.match(plain, /Similar job description, different locations\. Review before grouping\./);
  // "Shown for this job" only for this job's own sources, never for a possible duplicate (another job).
  const possibleHtml = html.slice(html.indexOf("Possible duplicates:"));
  assert.doesNotMatch(possibleHtml, /Shown for this job/);
  // (The job's own sources are collapsed here; only the possible list turns the badge off.)
  assert.equal((read("components/discover/DuplicateSources.jsx").match(/shownBadge=\{false\}/g) || []).length, 1);
  assert.match(html, /rel="noopener noreferrer"/);
  assert.doesNotMatch(html, /javascript:/);
  assert.doesNotMatch(plain, /\d+\s?%|confidence/i);
  // Nothing to show for a job with one source and no possible duplicates.
  const lone = renderToHtml(Sources, { jobId: 3, duplicates: { sources: 1, sources_detail: [{ id: 3 }], possible: [] } });
  assert.equal(lone, "");
});

test("4B: the message of a decision and its Undo grouping survive the reload that follows", async () => {
  // The page keeps the last decision (the details are reloaded after it) and gives it back.
  const Sources = await compileComponent(here("components/discover/DuplicateSources.jsx"));
  const kept = renderToHtml(Sources, { jobId: 1, duplicates: SOURCES, onChanged() {}, done: { text: "Grouped as one job.", actionId: 7 } });
  assert.match(text(kept), /Grouped as one job\./);
  assert.match(text(kept), /Undo grouping/);
  assert.match(kept, /role="status"/);
  const none = renderToHtml(Sources, { jobId: 1, duplicates: SOURCES, onChanged() {}, done: null });
  assert.doesNotMatch(text(none), /Undo grouping/);
  const page = read("pages/DiscoverJobsPage.jsx");
  assert.match(page, /duplicateDone=\{duplicateDone\}/);
  assert.match(page, /setDuplicateDone\(done \? \{ \.\.\.done, jobId: id \} : null\)/);
  assert.match(read("components/discover/JobDetailsPanel.jsx"), /duplicateDone\?\.jobId === item\.id/);
});

test("4B: the review drawer and its controls are labelled", async () => {
  const Drawer = await compileComponent(here("components/discover/DuplicateReviewDrawer.jsx"));
  const html = renderToHtml(Drawer, { open: true, onClose() {}, onChanged() {} });
  assert.match(html, /role="dialog"/);
  assert.match(html, /aria-labelledby="dup-review-title"/);
  assert.match(text(html), /Review possible duplicates/);
  assert.match(text(html), /nothing is deleted, and every decision can be undone/);
  assert.match(text(html), /no AI/);
  assert.equal(renderToHtml(Drawer, { open: false, onClose() {} }), "");
  const source = read("components/discover/DuplicateReviewDrawer.jsx");
  assert.match(source, /Group selected jobs/);
  assert.match(source, /<legend/);
  assert.match(source, /htmlFor=\{id\}/);
});

test("4B: Discover shows one card per opportunity, loads the review only when opened, and refreshes after a decision", () => {
  const page = read("pages/DiscoverJobsPage.jsx");
  assert.match(page, /oneCardPerOpportunity\(result\.jobs/);
  // Phase 4D.1 (changed assertion): still loaded only when opened, now through
  // lazyDrawer (DrawerLoader.jsx), which shows a message if it cannot load.
  assert.match(page, /const loadReview = \(\) => import\("\.\.\/components\/discover\/DuplicateReviewDrawer"\)/);
  assert.match(page, /lazyDrawer\(\.\.\.DRAWERS\[key\]\)/);
  assert.match(page, /Review possible duplicates/);
  assert.match(page, /onDuplicatesChanged=\{duplicatesChanged\}/);
  // Decisions are made only from a button and a confirmation (no request on load).
  const sources = read("components/discover/DuplicateSources.jsx");
  assert.doesNotMatch(sources, /useEffect/);
  assert.match(sources, /<ConfirmDialog/);
  assert.match(sources, /Undo grouping/);
  for (const label of ["View all sources", "Separate posting", "Show this posting", "Group as one job", "These are different jobs"]) {
    assert.match(sources, new RegExp(label), label);
  }
});

// ---------------------------------------------------------------- run summary (correction A)

const RUN = {
  searches: { planned: 4, finished: 1, failed: 1, not_tried: 2 },
  postings: { received: 5, unusable: 1, repeated_in_search: 0, without_link: 0, checked: 4, already_saved: 1,
              saved_postings: 3, sources_of_saved_jobs: 1, sources_found_together: 1, new_jobs: 1 },
  partial: true,
  partial_message: "Some searches did not finish. The 4 postings found before that were kept and the new ones saved. Nothing was retried automatically.",
};

test("4B: the run summary separates searches, postings and sources, with details folded away", async () => {
  const run = runSummaryText(RUN);
  assert.equal(run.headline, "1 of 4 searches finished · 1 new job saved · 2 more sources of the same jobs · 1 already saved");
  assert.deepEqual(run.rows.find(([label]) => label === "Searches not tried"), ["Searches not tried", 2]);
  assert.equal(run.rows.length, 12);
  assert.equal(runSummaryText(null), null);
  assert.equal(runSummaryText({}).headline, "0 of 0 searches finished · 0 new jobs saved");

  const summary = discoverySummary({ jobs_checked: 4, saved_count: 3, skipped_jobs: [], partial: true, run_summary: RUN });
  const Summary = await compileComponent(here("components/discover/DiscoverySummary.jsx"));
  const html = renderToHtml(Summary, {
    preferences: [], onEditPreferences() {}, onPreview() {}, onDiscover() {}, onDismissRun() {}, lastRun: summary,
  });
  const plain = text(html);
  assert.match(plain, /Some searches did not finish\. The 4 postings found before that were kept/);
  assert.match(plain, /1 of 4 searches finished/);
  assert.match(plain, /Show details/);
  assert.match(html, /aria-expanded="false"/);
  // The headline counts new jobs like the counts below it (3 postings saved: 1 new job, 2 more sources).
  assert.equal(summary.newJobs, 1);
  assert.match(plain, /Discovery incomplete · 4 jobs checked · 1 new job saved · 0 skipped/);
  const withMatches = text(renderToHtml(Summary, {
    preferences: [], onEditPreferences() {}, onPreview() {}, onDiscover() {}, onDismissRun() {},
    lastRun: { ...summary, recommended: 2 },
  }));
  assert.match(withMatches, /2 of the saved postings are in “Recommended”/);
});

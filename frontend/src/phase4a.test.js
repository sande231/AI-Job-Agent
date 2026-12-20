// Phase 4A: what the Discover page says about a search - incomplete
// results, results left out, sample versus live jobs - checked on the
// backend's real responses (testing/fixtures/discovery_4a.json, written by
// backend/test_phase4a_discovery.py).
import assert from "node:assert/strict";
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

import { SAMPLE_SOURCE, discoverySummary, isSampleJob, providerNotes, sourceText, toListJob } from "./discovery.js";
import { compileComponent, renderToHtml } from "./testing/compileComponent.js";

const here = (path) => fileURLToPath(new URL(path, import.meta.url));
const read = (path) => readFileSync(here(path), "utf8");
const text = (html) => html.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim();
const fixture = JSON.parse(read("./testing/fixtures/discovery_4a.json"));

test("4A: an incomplete run says so, names the job board and keeps the jobs", () => {
  const response = fixture.incomplete_find_and_save;
  assert.equal(response.partial, true);
  const summary = discoverySummary({ ...response, saved_jobs: [], skipped_jobs: [] });
  assert.equal(summary.incomplete, true);
  assert.deepEqual(summary.providerNotes, [
    "Incomplete results from Adzuna: Adzuna is limiting requests right now. The search was not retried automatically. Try again later. 1 of 4 searches finished. The jobs it returned were kept.",
  ]);
});

test("4A: results that could not be used are counted, singular and plural", () => {
  assert.deepEqual(providerNotes(fixture.preview_with_unusable), [
    "3 results from the job board could not be used (no title, or no safe link) and were left out.",
  ]);
  assert.deepEqual(providerNotes({ unusable_postings: 1 }), [
    "1 result from the job board could not be used (no title, or no safe link) and was left out.",
  ]);
});

test("4A: a complete or empty search has no notes", () => {
  assert.deepEqual(providerNotes(fixture.preview_empty), []);
  assert.deepEqual(providerNotes({}), []);
  assert.deepEqual(providerNotes(null), []);
  assert.deepEqual(providerNotes({ providers: "nonsense", unusable_postings: "3" }), []);
});

test("4A: a second job board that failed while another answered is named", () => {
  const notes = providerNotes({
    providers: [
      { name: "Adzuna", status: "ok", failure: null },
      { name: "Other Board", status: "auth_failed", failure: "auth_failed", message: "Other Board did not accept this server's search credentials." },
    ],
  });
  assert.deepEqual(notes, ["Other Board could not be searched: Other Board did not accept this server's search credentials."]);
});

test("4A: the rate-limit error the page shows is the backend's own message", () => {
  const error = fixture.rate_limited_error.error;
  assert.equal(error.code, "job_search_error");
  assert.deepEqual(error.details, { reason: "rate_limited", provider: "adzuna" });
  assert.match(error.message, /not retried automatically/);
});

test("4A: sample jobs are marked as sample data; live and saved sources are told apart", () => {
  assert.equal(fixture.sample_save.data_kind, "sample");
  assert.deepEqual(fixture.sample_save.sources, [SAMPLE_SOURCE]);
  const sample = { title: "Software Engineering Intern", source: SAMPLE_SOURCE };
  assert.equal(isSampleJob(sample), true);
  assert.equal(toListJob(sample, "recommended").sample, true);
  assert.equal(sourceText(sample, "recommended"), "Sample Jobs - sample data for trying the app, not a live posting");
  const live = { title: "Backend Intern", source: "Adzuna" };
  assert.equal(toListJob(live, "live").sample, false);
  assert.equal(sourceText(live, "live"), "Adzuna - live result, not saved");
  assert.equal(sourceText(live, "recommended"), "Adzuna");
  assert.equal(sourceText({}, "live"), "");
});

test("4A: the run summary shows 'Discovery incomplete' with the note, in the warning style", async () => {
  const Summary = await compileComponent(here("components/discover/DiscoverySummary.jsx"));
  const props = { preferences: [], onEditPreferences() {}, onPreview() {}, onDiscover() {}, onDismissRun() {} };
  const incomplete = discoverySummary({ ...fixture.incomplete_find_and_save, saved_jobs: [], skipped_jobs: [] });
  const html = renderToHtml(Summary, { ...props, lastRun: incomplete });
  assert.match(html, /class="run-summary is-incomplete"/);
  assert.match(text(html), /Discovery incomplete/);
  assert.match(text(html), /Incomplete results from Adzuna/);
  const complete = discoverySummary({ jobs_checked: 1, saved_count: 1, saved_jobs: [], skipped_jobs: [] });
  const done = renderToHtml(Summary, { ...props, lastRun: complete });
  assert.match(text(done), /Discovery complete/);
  assert.doesNotMatch(done, /is-incomplete/);
});

test("4A: a sample job's row says it is not a live posting", async () => {
  const Row = await compileComponent(here("components/discover/JobListItem.jsx"));
  const job = toListJob({ id: 1, title: "Software Engineering Intern", company: "Future Tech", source: SAMPLE_SOURCE }, "other");
  const html = text(renderToHtml(Row, { job, selected: false, onSelect() {}, onKeyDown() {} }));
  assert.match(html, /Sample job - not a live posting/);
  const live = toListJob({ id: 2, title: "Backend Intern", company: "Example", source: "Adzuna" }, "other");
  assert.doesNotMatch(text(renderToHtml(Row, { job: live, selected: false, onSelect() {}, onKeyDown() {} })), /Sample job/);
});

test("4A: the page offers no control for a provider that is not implemented", () => {
  const files = [];
  const walk = (dir) => {
    for (const name of readdirSync(dir)) {
      const path = join(dir, name);
      if (statSync(path).isDirectory()) {
        if (name !== "testing") walk(path);
      } else if (/\.(jsx?|css)$/.test(name) && !name.endsWith(".test.js")) {
        files.push(path);
      }
    }
  };
  walk(here("."));
  const source = files.map((path) => readFileSync(path, "utf8")).join("\n");
  for (const name of ["Greenhouse", "Lever", "Ashby", "USAJOBS", "provider-select", "providerSelect"]) {
    assert.equal(source.includes(name), false, `${name} appears in the app`);
  }
});

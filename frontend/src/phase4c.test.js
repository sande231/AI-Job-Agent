// Phase 4C: freshness, availability and per-source salary in Discover.
// Synthetic responses shaped like the backend's (GET /discovered-jobs and
// /discovered-jobs/{id}); no backend calls, no network.

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

import { DEFAULT_FILTERS, activeFilterChips, cardFreshness, filterJobs, filterOptions, toListJob } from "./discovery.js";
import {
  availabilitySentence,
  formatStated,
  formatStatedDate,
  freshnessOf,
  freshnessRows,
  opportunitySentence,
  sourceFreshnessLine,
} from "./freshness.js";
import { payText } from "./requirements.js";
import { SALARY_CONFLICT_TEXT } from "./salary.js";
import { compileComponent, compileModule, renderToHtml } from "./testing/compileComponent.js";

const here = (path) => fileURLToPath(new URL(path, import.meta.url));
const read = (path) => readFileSync(here(path), "utf8");
const text = (html) => html.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim();

function fresh(availability, more = {}) {
  const age = more.age || "unknown";
  const state =
    availability === "closed" || availability === "possibly_closed"
      ? availability
      : age === "older"
        ? "older_posting"
        : availability === "recently_observed"
          ? "recently_observed"
          : "unknown";
  return {
    availability,
    age,
    state,
    posted: null,
    closes: null,
    status: null,
    first_seen_at: "2026-12-01T15:00:00Z",
    last_seen_at: availability === "recently_observed" ? "2026-12-18T15:00:00Z" : null,
    evidence: null,
    source: "Board A",
    ...more,
  };
}

function raw(id, freshness, extra = {}) {
  return {
    id,
    title: `Data Analyst Intern ${id}`,
    company: "Example Analytics",
    location: "Baltimore, MD",
    source: "Board A",
    posting_facts: { work_arrangements: [], employment_type: "Internship", posted_at: null, salary: null },
    duplicates: { sources: 1, possible_duplicates: 0 },
    freshness,
    opportunity_freshness: { availability: freshness.availability, age: freshness.age, state: freshness.state, supported_by: id, supported_by_source: "Board A", sources: 1 },
    ...extra,
  };
}

const POSTED_OLD = { date: "2026-10-01", precision: "date", text: "2026-10-01", source: "Board A", in_future: false };
const POSTED_NEW = { date: "2026-12-10", precision: "datetime", text: "2026-12-10T08:00:00Z", source: "Board A", in_future: false };

const JOBS = [
  raw(1, fresh("recently_observed", { posted: POSTED_NEW, age: "recent" })),
  raw(2, fresh("unknown", { posted: POSTED_OLD, age: "older" })),
  raw(3, fresh("possibly_closed", { evidence: { kind: "absent", source: "Board A", at: "2026-12-05T15:00:00Z", searches: 2, days: ["2026-12-04", "2026-12-05"] } })),
  raw(4, fresh("closed", { closes: { date: "2026-12-01", precision: "date", text: "2026-12-01", source: "Employer Feed", passed: true }, evidence: { kind: "closing_date", source: "Employer Feed", at: "2026-12-02T12:00:00Z", stated: "2026-12-01", still_listed: true } })),
  raw(5, fresh("unknown", { first_seen_at: null })),
];

// ---------------------------------------------------------------- reading

test("4C: freshness is read from the response; stated dates never move a day", () => {
  const item = toListJob(JOBS[1], "recommended");
  assert.equal(item.freshness.state, "older_posting");
  assert.equal(formatStatedDate(item.freshness.posted.date), "Oct 1, 2026");   // in every time zone
  assert.equal(item.postedAt.toISOString(), "2026-10-01T00:00:00.000Z");
  assert.equal(freshnessOf({}), null);
  assert.equal(freshnessOf({ freshness: { availability: "maybe" } }), null);
});

test("4C: a stated time with its zone is a moment (shown in the reader's zone); a date alone is shown as written", () => {
  const closes = freshnessOf({ freshness: fresh("recently_observed", { closes: { date: "2027-01-02", precision: "datetime", text: "2027-01-01T23:59:00-05:00", source: "Feed", passed: false } }) }).closes;
  const moment = new Date("2027-01-01T23:59:00-05:00");
  assert.equal(formatStated(closes), moment.toLocaleDateString("en-US", { year: "numeric", month: "short", day: "numeric" }));
  const dateOnly = freshnessOf({ freshness: fresh("recently_observed", { closes: { date: "2027-01-01", precision: "date", text: "2027-01-01", source: "Feed", passed: false } }) }).closes;
  assert.equal(formatStated(dateOnly), "Jan 1, 2027");
  const noZone = freshnessOf({ freshness: fresh("recently_observed", { posted: { date: "2026-12-01", precision: "no_time_zone", text: "2026-12-01T23:30:00", source: "Feed" } }) }).posted;
  assert.equal(formatStated(noZone), "Dec 1, 2026");
  assert.equal(formatStated(null), "");
});

test("4C: availability says what it is based on and never promises a job is open", () => {
  const [seen, , absent, closed, unknown] = JOBS.map((job) => freshnessOf(job));
  // "Seen" is a moment of this app's own: shown in the reader's time zone.
  const seenDay = new Date("2026-12-18T15:00:00Z").toLocaleDateString("en-US", { year: "numeric", month: "short", day: "numeric" });
  assert.equal(availabilitySentence(seen), `Seen in a search on ${seenDay} (Board A).`);
  assert.equal(
    availabilitySentence(absent),
    "May be closed: 2 complete searches that found it before did not return it (Dec 4, 2026 and Dec 5, 2026; dates in UTC). The link was not checked.",
  );
  assert.equal(
    availabilitySentence(closed),
    "Closed: Employer Feed states a closing date of Dec 1, 2026. It was still listed in a search after that date.",
  );
  assert.match(availabilitySentence(unknown), /^Availability unknown: this app has not seen it in a search/);
  assert.equal(availabilitySentence(unknown, { sample: true }), "Sample job: availability does not apply.");
  for (const job of JOBS) assert.doesNotMatch(availabilitySentence(freshnessOf(job)), /still open|is open|guarantee|\d+\s?%/i);
});

test("4C: the source's dates and this app's dates are labelled apart", () => {
  const rows = freshnessRows(freshnessOf(JOBS[1]));
  assert.deepEqual(rows.map((row) => row.label), ["Posted", "Closing date", "First found by this app", "Last seen in a search"]);
  assert.equal(rows[0].value, "Oct 1, 2026 (stated by Board A)");
  assert.equal(rows[1].value, "Not stated by the source");
  assert.equal(freshnessRows(freshnessOf(JOBS[4]))[2].value, "Not recorded (saved before this app recorded it)");
  assert.deepEqual(freshnessRows(freshnessOf(JOBS[4]), { sample: true }).map((row) => row.label), ["Posted", "Closing date"]);
});

test("4C: an opportunity names the source behind its availability", () => {
  const opportunity = {
    availability: "recently_observed", sources: 2, supportedBySource: "Board B", byAvailability: { closed: 1, recently_observed: 1 },
  };
  assert.equal(opportunitySentence(opportunity), "Across 2 sources: still seen in a search - based on Board B, although one source is closed.");
  assert.equal(opportunitySentence({ ...opportunity, sources: 1 }), "");
  assert.match(opportunitySentence({ availability: "closed", sources: 2, supportedBySource: "Board B", byAvailability: {} }), /every source is closed/);
  assert.equal(sourceFreshnessLine(freshnessOf(JOBS[3])), "Posting date not stated · closing date passed");
});

// ---------------------------------------------------------------- filters

test("4C: every job is shown by default; posting-date and availability filters narrow on purpose", () => {
  const jobs = JOBS.map((job) => toListJob(job, "recommended"));
  assert.equal(filterJobs(jobs, DEFAULT_FILTERS).length, 5);
  assert.deepEqual(filterJobs(jobs, { postingDates: ["older"] }).map((job) => job.id), [2]);
  assert.deepEqual(filterJobs(jobs, { postingDates: ["unknown"] }).map((job) => job.id), [3, 4, 5]);
  assert.deepEqual(filterJobs(jobs, { availability: ["possibly_closed", "closed"] }).map((job) => job.id), [3, 4]);
  const options = filterOptions(jobs);
  assert.deepEqual(options.postingDates.map((o) => [o.value, o.count]), [["recent", 1], ["older", 1], ["unknown", 3]]);
  assert.deepEqual(options.availability.map((o) => [o.value, o.count]), [["recently_observed", 1], ["possibly_closed", 1], ["closed", 1], ["unknown", 2]]);
  const chips = activeFilterChips({ postingDates: ["older"], availability: ["closed"] });
  assert.deepEqual(chips.map((chip) => chip.label), ["Posted over 30 days ago", "Closed"]);
  assert.deepEqual(chips[0].clear({ ...DEFAULT_FILTERS, postingDates: ["older"] }).postingDates, []);
});

test("4C: a card follows its opportunity, not only its own source", () => {
  const job = toListJob(raw(9, fresh("closed"), { opportunity_freshness: { availability: "recently_observed", age: "unknown", state: "recently_observed", supported_by: 10, sources: 2 } }), "recommended");
  assert.equal(cardFreshness(job).availability, "recently_observed");
});

// ---------------------------------------------------------------- components

test("4C: a card shows one chip only for older, may-be-closed and closed jobs, and says Posted", async () => {
  // Phase 4C.1: "N days ago" counts the reader's calendar days, so this check is pinned to the zone its times were written for (UTC); phase4c1.test.js covers six zones.
  const zone = process.env.TZ;
  process.env.TZ = "UTC";
  try {
    const Row = await compileComponent(here("components/discover/JobListItem.jsx"));
    const now = new Date("2026-12-20T12:00:00Z");
    const render = (job) => text(renderToHtml(Row, { job: toListJob(job, "recommended"), selected: false, onSelect() {}, onKeyDown() {}, now }));
    const seen = render(JOBS[0]);
    assert.match(seen, /Posted 10 days ago/);
    assert.doesNotMatch(seen, /Older posting|May be closed|Closed|Availability/);
    const older = render(JOBS[1]);
    assert.match(older, /Older posting/);
    assert.match(older, /Posted Oct 1, 2026/);
    assert.doesNotMatch(older, /Over a month ago/);
    assert.match(render(JOBS[2]), /May be closed/);
    assert.match(render(JOBS[3]), /Closed/);
    assert.doesNotMatch(render(JOBS[4]), /unknown|Posted/i);   // nothing repeated for unknown availability
  } finally {
    if (zone === undefined) delete process.env.TZ;
    else process.env.TZ = zone;
  }
});

test("4C: the details section labels dates apart and has accessible structure", async () => {
  const Details = await compileComponent(here("components/discover/FreshnessDetails.jsx"));
  const html = renderToHtml(Details, { freshness: freshnessOf(JOBS[3]), opportunity: null });
  assert.match(html, /<section class="jd-freshness" aria-labelledby="[^"]+">/);
  assert.match(html, /<h3 id="[^"]+" class="jd-freshness-title">/);
  assert.match(html, /<dl class="jd-freshness-dates">/);
  assert.match(text(html), /Closing date Dec 1, 2026 \(stated by Employer Feed\) - passed/);
  assert.match(text(html), /First found by this app/);
  assert.equal(renderToHtml(Details, { freshness: null }), "");
  const panel = read("components/discover/JobDetailsPanel.jsx");
  assert.match(panel, /<FreshnessDetails freshness=\{item\.freshness\}/);
});

test("4C: salaries are shown as each source states them and a difference is named", async () => {
  assert.equal(payText({ kind: "salary", min: 25, max: 25, currency: "USD", period: "hour" }), "$25 per hour");
  // Phase 4D.1 (changed assertion): a pay amount with no stated period now says so
  // (was "$85,000 – $95,000 (currency not stated)", silent about the period).
  assert.equal(payText({ kind: "salary", min: 85000, max: 95000, currency: null, symbol: "$", period: null }), "$85,000 – $95,000 (currency and period not stated)");
  assert.equal(payText({ kind: "salary", min: 200, max: 200, currency: null, period: "day" }), "200 per day (currency not stated)");
  const Sources = await compileComponent(here("components/discover/DuplicateSources.jsx"));
  const duplicates = {
    sources: 2,
    sources_detail: [{ id: 1, source: "Employer Feed", representative: true }, { id: 2, source: "Board B" }],
    possible: [],
  };
  const salary = {
    statements: [],
    opportunity: {
      statements: [
        { origin: "provider", job_id: 1, min: 52000, max: 61000, currency: "USD", period: "year", kind: "salary" },
        { origin: "provider", job_id: 2, min: 25, max: 25, currency: "USD", period: "hour", kind: "salary" },
      ],
      sources: 2,
      conflict: "periods_differ",
    },
  };
  const plain = text(renderToHtml(Sources, { jobId: 1, duplicates, salary, sourceFreshness: {}, onChanged() {} }));
  // A source's posting date is said once: on its dates line when it has one.
  const { SourceItem } = await compileModule(here("components/discover/DuplicateSources.jsx"));
  const entry = { id: 1, source: "Employer Feed", representative: true, posted_at: "2026-12-10T00:00:00Z", location: "Baltimore, MD" };
  const dated = text(renderToHtml(SourceItem, {
    entry, freshness: fresh("recently_observed", { posted: { date: "2026-12-10", precision: "date", text: "2026-12-10", source: "Employer Feed" } }),
  }));
  assert.equal((dated.match(/Posted /g) || []).length, 1, dated);
  assert.match(dated, /Posted Dec 10, 2026/);
  // Without Phase 4C facts (an older response), the Phase 4B line keeps its date.
  assert.equal((text(renderToHtml(SourceItem, { entry })).match(/Posted /g) || []).length, 1);
  assert.match(plain, new RegExp(SALARY_CONFLICT_TEXT.periods_differ.replace(/[.()]/g, "\\$&")));
  assert.doesNotMatch(plain, /per year.*per hour.*=|converted to|annualized/i);
  for (const value of Object.values(SALARY_CONFLICT_TEXT)) assert.doesNotMatch(value, /\d+\s?%|confidence/i);
});

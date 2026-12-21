// Phase 4C.1: date consistency and grouped posting accuracy.
// - A job with several sources shows one posting date everywhere: the
//   earliest any source states (what its chip and filters use), naming
//   that source when it is not the one shown.
// - "N days ago" is counted in the calendar the date is shown in; where
//   that would contradict the frozen UTC rule, only the date is shown.
// Synthetic responses only. Every time-zone test runs in six zones.

import assert from "node:assert/strict";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

import { cardFreshness, filterJobs, toListJob } from "./discovery.js";
import {
  REPOST_NOTE,
  availabilitySentence,
  calendarDaysSince,
  formatStated,
  foundBeforePosted,
  freshnessOf,
  freshnessRows,
  postedPhrase,
  relativePosted,
} from "./freshness.js";
import { compileComponent, renderToHtml } from "./testing/compileComponent.js";

const here = (path) => fileURLToPath(new URL(path, import.meta.url));
const text = (html) => html.replace(/<[^>]+>/g, " ").replace(/&#x27;/g, "'").replace(/\s+/g, " ").trim();

const ZONES = ["UTC", "America/New_York", "America/Los_Angeles", "Asia/Kathmandu", "Pacific/Pago_Pago", "Pacific/Kiritimati"];

// Runs fn once per zone (Node applies a new TZ at once), then restores it.
function inEveryZone(fn) {
  const saved = process.env.TZ;
  try {
    for (const zone of ZONES) {
      process.env.TZ = zone;
      fn(zone);
    }
  } finally {
    if (saved === undefined) delete process.env.TZ;
    else process.env.TZ = saved;
  }
}

// The instant of a wall-clock time in a zone (independent of the code under test).
function wall(zone, y, m, d, h = 12, mi = 0) {
  let guess = Date.UTC(y, m - 1, d, h, mi);
  for (let i = 0; i < 3; i += 1) {
    const parts = Object.fromEntries(
      new Intl.DateTimeFormat("en-US", { timeZone: zone, hourCycle: "h23", year: "numeric", month: "numeric", day: "numeric", hour: "numeric", minute: "numeric" })
        .formatToParts(new Date(guess)).map((p) => [p.type, Number(p.value)]),
    );
    const shown = Date.UTC(parts.year, parts.month - 1, parts.day, parts.hour % 24, parts.minute);
    guess += Date.UTC(y, m - 1, d, h, mi) - shown;
  }
  return new Date(guess);
}

// Calendar days between two Y-M-D dates, computed apart from the code under test.
const between = (a, b) => Math.round((Date.UTC(...b) - Date.UTC(...a)) / 86400000);
const ymdIn = (zone, date) => {
  const p = Object.fromEntries(new Intl.DateTimeFormat("en-US", { timeZone: zone, year: "numeric", month: "numeric", day: "numeric" }).formatToParts(date).map((x) => [x.type, Number(x.value)]));
  return [p.year, p.month - 1, p.day];
};

const posted = (date, precision = "date", textValue = date, source = "Feed") => ({ date, precision, text: textValue, source });

function freshness(extra = {}) {
  return {
    availability: "recently_observed", age: "recent", state: "recently_observed",
    posted: null, closes: null, status: null, first_seen_at: "2026-11-10T15:00:00Z", last_seen_at: "2026-12-18T15:00:00Z",
    evidence: null, source: "Employer Feed", ...extra,
  };
}

// A grouped job: the employer feed (shown) states Dec 1; Board B states Oct 1.
function grouped({ earliestFromOther = true } = {}) {
  const own = posted("2026-12-01", "date", "2026-12-01", "Employer Feed");
  const earliest = earliestFromOther
    ? { date: "2026-10-01", job_id: 2, source: "Board B", precision: "date", text: "2026-10-01" }
    : { date: "2026-12-01", job_id: 1, source: "Employer Feed", precision: "date", text: "2026-12-01" };
  const age = earliestFromOther ? "older" : "recent";
  return {
    id: 1, title: "Platform Intern", company: "Example Corp", location: "Baltimore, MD", source: "Employer Feed",
    posting_facts: { work_arrangements: [], employment_type: "Internship" },
    duplicates: { sources: 2, possible_duplicates: 0, representative: true },
    freshness: freshness({ posted: own, age: "recent" }),
    opportunity_freshness: {
      availability: "recently_observed", age, state: age === "older" ? "older_posting" : "recently_observed",
      supported_by: 1, supported_by_source: "Employer Feed", earliest_posted: earliest, sources: 2, by_availability: { recently_observed: 2 },
    },
  };
}

// ---------------------------------------------------------------- grouped job dates

test("4C.1: a grouped job's card, chip and filters use the same earliest date, naming its source", async () => {
  const Row = await compileComponent(here("components/discover/JobListItem.jsx"));
  const job = toListJob(grouped(), "recommended");
  const now = new Date("2026-12-21T17:00:00Z");
  const card = text(renderToHtml(Row, { job, selected: false, onSelect() {}, onKeyDown() {}, now }));
  assert.match(card, /Older posting/);
  // The date on the facts line; its source on the sources line (never cut off by the two-line facts line).
  assert.match(card, /Posted Oct 1, 2026 Older posting/);
  assert.match(card, /Available through 2 sources · earliest date from Board B/);
  assert.doesNotMatch(card, /Dec 1, 2026|Posted \d+ days ago/);   // was "Posted Dec 1, 2026" beside "Older posting"
  assert.equal(cardFreshness(job).age, "older");
  assert.deepEqual(filterJobs([job], { postingDates: ["older"] }).map((j) => j.id), [1]);
  assert.deepEqual(filterJobs([job], { postingDates: ["recent"] }), []);
  assert.equal(job.postedAt.toISOString().slice(0, 10), "2026-10-01");   // "Newest" sorts on the same date
});

test("4C.1: when the shown source has the earliest date, no other source is named", () => {
  const job = toListJob(grouped({ earliestFromOther: false }), "recommended");
  inEveryZone((zone) => assert.equal(postedPhrase(job.posting, wall(zone, 2026, 12, 11, 12)), "Posted 10 days ago", zone));
});

test("4C.1: the details distinguish the earliest date, the shown source's date and this app's dates", async () => {
  const job = toListJob(grouped(), "recommended");
  const rows = freshnessRows(job.freshness, { opportunity: job.opportunityFreshness });
  assert.deepEqual(rows.map((row) => row.label), [
    "Earliest posting date (all sources)", "This source's posting date", "Closing date", "First found by this app", "Last seen in a search",
  ]);
  assert.equal(rows[0].value, "Oct 1, 2026 (stated by Board B)");
  assert.equal(rows[1].value, "Dec 1, 2026 (stated by Employer Feed)");
  // A posting alone keeps the one "Posted" row.
  const alone = freshnessRows(freshnessOf({ freshness: freshness({ posted: posted("2026-12-01") }) }));
  assert.equal(alone[0].label, "Posted");
  // The header says what the card says.
  const Panel = await compileComponent(here("components/discover/JobDetailsPanel.jsx"));
  const header = text(renderToHtml(Panel, { job: grouped(), tab: "recommended" }));
  assert.match(header, /Posted Oct 1, 2026 \(earliest source: Board B\)/);
  assert.match(header, /Earliest posting date \(all sources\) Oct 1, 2026 \(stated by Board B\)/);
  assert.match(header, /This source's posting date Dec 1, 2026 \(stated by Employer Feed\)/);
});

test("4C.1: card and details header give the same date and count for the same posting, in every zone", async () => {
  const Row = await compileComponent(here("components/discover/JobListItem.jsx"));
  const Panel = await compileComponent(here("components/discover/JobDetailsPanel.jsx"));
  const now = new Date();
  const fiveDays = new Date(now.getTime() - 5 * 86400000 - 3600000).toISOString().replace(/\.\d+Z$/, "Z");
  const raw = { ...grouped({ earliestFromOther: false }), duplicates: { sources: 1 }, opportunity_freshness: undefined,
    freshness: freshness({ posted: posted(fiveDays.slice(0, 10), "datetime", fiveDays, "Employer Feed") }) };
  inEveryZone((zone) => {
    const job = toListJob(raw, "recommended");
    const card = text(renderToHtml(Row, { job, selected: false, onSelect() {}, onKeyDown() {}, now }));
    const header = text(renderToHtml(Panel, { job: raw, tab: "recommended" }));
    const shown = formatStated(job.posting.value);
    const count = relativePosted(job.posting.value, job.posting.age, now);
    assert.match(card, new RegExp(`Posted ${count}`), zone);
    assert.match(header, new RegExp(`Posted ${shown} · ${count}`), zone);
    // The count is the days between the date shown and today, in this zone.
    assert.equal(calendarDaysSince(job.posting.value, now), between(ymdIn(zone, new Date(fiveDays)), ymdIn(zone, now)), zone);
  });
});

// ---------------------------------------------------------------- calendar days

test("4C.1: date-only values are never shifted; moments are counted in the reader's calendar", () => {
  const dateOnly = freshnessOf({ freshness: freshness({ posted: posted("2026-12-01") }) }).posted;
  const moment = freshnessOf({ freshness: freshness({ posted: posted("2026-12-07", "datetime", "2026-12-07T02:00:00Z") }) }).posted;
  inEveryZone((zone) => {
    const now = wall(zone, 2026, 12, 20, 12);
    assert.equal(formatStated(dateOnly), "Dec 1, 2026", zone);
    assert.equal(calendarDaysSince(dateOnly, now), 19, zone);
    const shownDay = ymdIn(zone, new Date("2026-12-07T02:00:00Z"));
    assert.equal(calendarDaysSince(moment, now), between(shownDay, [2026, 11, 20]), zone);
  });
  // The case found in review: New York at noon, Dec 6 (local) to Dec 20 is 14 days (was "13 days ago").
  process.env.TZ = "America/New_York";
  try {
    assert.equal(`${formatStated(moment)} · ${relativePosted(moment, "recent", wall("America/New_York", 2026, 12, 20, 12))}`, "Dec 6, 2026 · 14 days ago");
  } finally {
    delete process.env.TZ;
  }
});

test("4C.1: midnight, daylight saving, month, leap-year and year boundaries", () => {
  const day = (date) => freshnessOf({ freshness: freshness({ posted: posted(date) }) }).posted;
  inEveryZone((zone) => {
    // Midnight: one second before and after.
    assert.equal(relativePosted(day("2026-12-19"), "recent", wall(zone, 2026, 12, 19, 23, 59)), "today", zone);
    assert.equal(relativePosted(day("2026-12-19"), "recent", wall(zone, 2026, 12, 20, 0, 1)), "1 day ago", zone);
    // Daylight saving (US: Nov 1, 2026 and Mar 14, 2027; other zones have none on these days).
    assert.equal(calendarDaysSince(day("2026-10-31"), wall(zone, 2026, 11, 1, 23, 30)), 1, zone);
    assert.equal(calendarDaysSince(day("2027-03-13"), wall(zone, 2027, 3, 14, 3, 30)), 1, zone);
    assert.equal(calendarDaysSince(day("2027-03-01"), wall(zone, 2027, 3, 31, 12)), 30, zone);
    // Months, a leap year and a year.
    assert.equal(calendarDaysSince(day("2026-01-31"), wall(zone, 2026, 3, 1, 12)), 29, zone);
    assert.equal(calendarDaysSince(day("2028-02-28"), wall(zone, 2028, 3, 1, 12)), 2, zone);   // Feb 29, 2028
    assert.equal(calendarDaysSince(day("2027-02-28"), wall(zone, 2027, 3, 1, 12)), 1, zone);
    assert.equal(relativePosted(day("2026-12-31"), "recent", wall(zone, 2027, 1, 1, 0, 30)), "1 day ago", zone);
  });
});

test("4C.1: the 30-day line - the date alone whenever the reader's calendar and the UTC rule disagree", () => {
  const value = freshnessOf({ freshness: freshness({ posted: posted("2026-11-20") }) }).posted;
  inEveryZone((zone) => {
    const now = wall(zone, 2026, 12, 20, 12);   // 30 calendar days
    assert.equal(relativePosted(value, "recent", now), "30 days ago", zone);
    assert.equal(relativePosted(value, "older", now), "", zone);             // UTC says older: no "30 days ago"
    const later = wall(zone, 2026, 12, 21, 12);  // 31 calendar days
    assert.equal(relativePosted(value, "recent", later), "", zone);          // UTC says recent: no "31 days ago"
    assert.equal(relativePosted(value, "older", later), "", zone);
    assert.equal(postedPhrase({ value, age: "older", source: "Feed", otherSource: false }, now), "Posted Nov 20, 2026", zone);
  });
  // A date the reader's calendar puts in the future is shown alone.
  assert.equal(relativePosted(value, "recent", new Date("2026-11-19T12:00:00Z")), "");
});

test("4C.1: the 14-day line - 'over 14 days ago' only when the reader's calendar agrees", () => {
  const unknown = (seen) => freshnessOf({ freshness: freshness({ availability: "unknown", state: "unknown", last_seen_at: seen }) });
  inEveryZone((zone) => {
    const seen = wall(zone, 2026, 12, 6, 12);
    const exactly14 = availabilitySentence(unknown(seen.toISOString()), { now: wall(zone, 2026, 12, 20, 13) });
    assert.equal(exactly14, "Availability unknown: last seen in a search on Dec 6, 2026.", zone);
    const fifteen = availabilitySentence(unknown(seen.toISOString()), { now: wall(zone, 2026, 12, 21, 13) });
    assert.equal(fifteen, "Availability unknown: last seen in a search on Dec 6, 2026, over 14 days ago.", zone);
  });
});

// ---------------------------------------------------------------- first found before the posting date

test("4C.1: first found before the current posting date - a short note that claims no repost", async () => {
  assert.equal(REPOST_NOTE, "This job was first found before its current posting date. The source may have updated or reposted it.");
  const later = freshnessOf({ freshness: freshness({ posted: posted("2026-12-19"), first_seen_at: "2026-11-10T15:00:00Z" }) });
  const sameDay = freshnessOf({ freshness: freshness({ posted: posted("2026-11-10"), first_seen_at: "2026-11-10T15:00:00Z" }) });
  const before = freshnessOf({ freshness: freshness({ posted: posted("2026-10-01"), first_seen_at: "2026-11-10T15:00:00Z" }) });
  process.env.TZ = "UTC";
  try {
    assert.equal(foundBeforePosted(later), true);
    assert.equal(foundBeforePosted(sameDay), false);
    assert.equal(foundBeforePosted(before), false);
    assert.equal(foundBeforePosted(freshnessOf({ freshness: freshness({ posted: posted("2026-12-19"), first_seen_at: null }) })), false);
    // A stated time with its zone: found before it in the reader's calendar.
    assert.equal(foundBeforePosted(freshnessOf({ freshness: freshness({ posted: posted("2026-12-19", "datetime", "2026-12-19T08:00:00Z"), first_seen_at: "2026-12-18T15:00:00Z" }) })), true);
  } finally {
    delete process.env.TZ;
  }
  // A date alone: found late on Nov 10 in the Americas is Nov 11 in UTC - not before a posting dated Nov 11.
  const edge = freshnessOf({ freshness: freshness({ posted: posted("2026-11-11"), first_seen_at: "2026-11-11T02:00:00Z" }) });
  const dayBefore = freshnessOf({ freshness: freshness({ posted: posted("2026-11-11"), first_seen_at: "2026-11-10T20:00:00Z" }) });
  inEveryZone((zone) => {
    assert.equal(foundBeforePosted(edge), false, zone);
    assert.equal(foundBeforePosted(dayBefore), !["Asia/Kathmandu", "Pacific/Kiritimati"].includes(zone), zone);   // already Nov 11 there
  });
  process.env.TZ = "UTC";
  try {
    const Details = await compileComponent(here("components/discover/FreshnessDetails.jsx"));
    assert.match(text(renderToHtml(Details, { freshness: later })), new RegExp(REPOST_NOTE.replace(/[.()]/g, "\\$&")));
    assert.doesNotMatch(text(renderToHtml(Details, { freshness: before })), /first found before/);
    assert.doesNotMatch(text(renderToHtml(Details, { freshness: later, sample: true })), /first found before/);
  } finally {
    delete process.env.TZ;
  }
});

// Phase 4D: the compact list gives the same cards as the full list; Manage
// sources says counts with their units, never a score, and unknown as
// "Not recorded"; hidden sources; one shared "today" that moves at the
// local or UTC midnight and after sleep. Fixtures come from the backend
// (backend/test_phase4d_sources.py writes phase4d_lists.json).

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { mock, test } from "node:test";
import { fileURLToPath } from "node:url";

import { filterOptions, sortJobs, sortOptions, toListJob } from "./discovery.js";
import { oneCardPerOpportunity } from "./duplicates.js";
import { availabilityParts } from "./freshness.js";
import { NOT_RECORDED, SEARCH_ROWS, SECTIONS, amount, factAt, failureText, hiddenNote, hideEffectText, sourceSummary } from "./sources.js";
import { compileComponent, compileModule, renderToHtml } from "./testing/compileComponent.js";
import { dayKey, nextBoundary, refresh, todayState, todayStore } from "./useToday.js";

const here = (path) => fileURLToPath(new URL(path, import.meta.url));
const read = (path) => readFileSync(here(path), "utf8");
const fixture = JSON.parse(read("./testing/fixtures/phase4d_lists.json"));
const text = (html) => html.replace(/<[^>]+>/g, " ").replace(/&#x27;/g, "'").replace(/&quot;/g, '"').replace(/&amp;/g, "&").replace(/\s+/g, " ").trim();
const ZONES = ["UTC", "America/New_York", "America/Los_Angeles", "Asia/Kathmandu", "Pacific/Pago_Pago", "Pacific/Kiritimati"];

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

// ---------------------------------------------------------------- the compact list

// What only the details need (documented in docs/PHASE4D_SOURCE_RELIABILITY.md,
// "The compact list contract"): the raw row, the match's explanation and
// guidance, and the evidence behind freshness. Everything else a card,
// a filter or a sort reads must be the same.
const DETAIL_ONLY = {
  top: ["raw"],
  match: ["raw", "explanation", "guidance"],
  freshness: ["closes", "firstSeen", "lastSeen", "evidence"],
  opportunityFreshness: ["supportedBy", "supportedBySource", "byAvailability"],
};

function cardFacts(job) {
  const copy = { ...job };
  for (const key of DETAIL_ONLY.top) delete copy[key];
  if (copy.match) {
    copy.match = { ...copy.match };
    for (const key of DETAIL_ONLY.match) delete copy.match[key];
  }
  if (copy.freshness) {
    copy.freshness = { ...copy.freshness };
    for (const key of DETAIL_ONLY.freshness) delete copy.freshness[key];
  }
  if (copy.opportunityFreshness) {
    copy.opportunityFreshness = { ...copy.opportunityFreshness };
    for (const key of DETAIL_ONLY.opportunityFreshness) delete copy.opportunityFreshness[key];
  }
  return copy;
}

const cards = (response) => oneCardPerOpportunity(response.jobs).map((raw, index) => toListJob(raw, "recommended", index));

test("4D: the compact list is one row per job, and the page derives the same cards from it", () => {
  assert.equal(fixture.full.list_contract, "full-1");
  assert.equal(fixture.compact.list_contract, "compact-1");
  const full = cards(fixture.full);
  const compact = cards(fixture.compact);
  assert.equal(fixture.compact.jobs.length, full.length, "one row per job");
  assert.ok(fixture.full.jobs.length > full.length, "the fixture has a job with two sources");
  assert.deepEqual(compact.map(cardFacts), full.map(cardFacts));
  assert.deepEqual(filterOptions(compact), filterOptions(full));
  for (const option of sortOptions(full, "recommended")) {
    assert.deepEqual(sortJobs(compact, option.id).map((job) => job.id), sortJobs(full, option.id).map((job) => job.id), option.id);
  }
  assert.ok(JSON.stringify(fixture.compact).length < JSON.stringify(fixture.full).length / 2, "smaller");
  assert.ok(fixture.compact.jobs.every((row) => !("description" in row) && !("search_details" in row)));
});

test("4D: a compact card renders exactly like a full one in every zone", async () => {
  const Row = await compileComponent(here("components/discover/JobListItem.jsx"));
  const full = cards(fixture.full);
  const compact = cards(fixture.compact);
  inEveryZone((zone) => {
    const now = new Date("2026-12-21T17:00:00Z");
    full.forEach((job, index) => {
      const props = { selected: false, onSelect() {}, onKeyDown() {}, now };
      assert.equal(renderToHtml(Row, { ...props, job: compact[index] }), renderToHtml(Row, { ...props, job }), `${zone} ${job.id}`);
    });
  });
});

test("4D: the details wait for the full record of a compact row", async () => {
  const Details = await compileComponent(here("components/discover/SavedJobDetails.jsx"));
  const row = { ...fixture.compact.jobs[0], _compact: true };
  const html = renderToHtml(Details, { job: row });
  assert.match(html, /aria-busy="true"|is-skeleton|skeleton/);
  assert.doesNotMatch(text(html), new RegExp(row.title.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")));
  assert.match(read("./pages/DiscoverJobsPage.jsx"), /const LIST_PATH = "\/discovered-jobs\?view=compact"/);
  assert.match(read("./pages/DiscoverJobsPage.jsx"), /_compact: Boolean\(job\._compact\) && !\("description" in updated\)/);
});

// ---------------------------------------------------------------- hidden sources

test("4D: a hidden source leaves nothing on the cards; the list says how many postings are hidden", () => {
  const hidden = fixture.compact_hidden;
  assert.equal(hidden.visibility.hidden_postings, 2);
  assert.doesNotMatch(JSON.stringify(hidden.jobs), /Board A|board_a/);
  assert.equal(hiddenNote(hidden.visibility), "2 saved postings from hidden sources are not shown - kept, not deleted.");
  assert.equal(hiddenNote(fixture.compact.visibility), "");
  assert.equal(hiddenNote({ hidden_postings: 1 }), "1 saved posting from a hidden source is not shown - kept, not deleted.");
  const grouped = cards(hidden).find((job) => job.title === "Data Analyst Intern 1");
  assert.equal(grouped.sources, 1, "only the visible source is counted");
});

test("4D: every source hidden shows the way back on the page", () => {
  const page = read("./pages/DiscoverJobsPage.jsx");
  assert.match(page, /title="Every source is hidden"/);
  assert.match(page, /"\/sources\/restore-all", \{ method: "POST" \}/);
  assert.match(page, /Applications are not affected/);
});

// ---------------------------------------------------------------- Manage sources

test("4D: source facts are counts with units; unknown is Not recorded, never zero", () => {
  assert.equal(amount(3, "posting", "postings"), "3 postings");
  assert.equal(amount(0, "posting", "postings"), "0 postings");
  assert.equal(amount(null, "request", "requests"), NOT_RECORDED);
  assert.equal(amount(undefined, "request", "requests"), NOT_RECORDED);
  const words = JSON.stringify({ SECTIONS, SEARCH_ROWS });
  assert.doesNotMatch(words, /score|percent|%|rating|rank|trust|reliab|fraud|scam|broken link/i);
  for (const source of fixture.sources.sources) {
    for (const section of SECTIONS) {
      for (const [, path] of section.rows) assert.notEqual(factAt(source, path), undefined, `${source.key} ${path}`);
    }
    if (source.searches) for (const [, path] of SEARCH_ROWS) assert.notEqual(factAt(source, path), undefined, path);
    assert.equal(source.postings.links.confirmed_broken, 0);
  }
  assert.equal(failureText(null), "None recorded");
  assert.match(failureText({ at: "2026-12-01T15:00:00Z", kind: "rate_limited" }), /asked this app to wait$/);
  assert.match(failureText({ at: "2026-11-28T10:00:00Z", kind: null }), /outcome not recorded/);
});

test("4D: hiding is explained before it happens", () => {
  const source = fixture.sources.sources.find((entry) => entry.key === "board_a");
  const said = hideEffectText(source);
  assert.match(said, /^2 saved postings from Board A will no longer be shown in Discover Jobs, on the Dashboard or in job trends\./);
  assert.match(said, /1 job stays shown through another source\./);
  assert.match(said, /Nothing is deleted, and Find & Save still searches it\./);
  assert.match(sourceSummary(source), /^2 saved postings · last successful search /);
});

test("4D: a source card offers no link, and every section can be opened by keyboard", async () => {
  const module = await compileModule(here("components/discover/ManageSourcesDrawer.jsx"));
  const Drawer = module.default;
  const closed = renderToHtml(Drawer, { open: false, onClose() {} });
  assert.equal(closed, "");
  const loading = text(renderToHtml(Drawer, { open: true, onClose() {} }));
  assert.match(loading, /Loading sources/);
  assert.match(loading, /no job source is contacted and no link is visited/);
  const code = read("./components/discover/ManageSourcesDrawer.jsx");
  assert.doesNotMatch(code, /<a\s|href=/, "no links in the drawer");
  assert.match(code, /role="dialog"/);
  assert.match(code, /aria-modal="true"/);
  assert.match(code, /useDialogFocus\(open, panelRef, onClose\)/, "Escape closes it and focus returns");
  // Phase 4D.1 (changed assertion): still loaded only when opened, now through
  // lazyDrawer (DrawerLoader.jsx) like the other Discover drawers.
  assert.match(read("./pages/DiscoverJobsPage.jsx"), /const loadSources = \(\) => import\("\.\.\/components\/discover\/ManageSourcesDrawer"\)/, "loaded only when opened");
});

// ---------------------------------------------------------------- one shared today

test("4D: today moves at the earlier of the local and the UTC midnight", () => {
  inEveryZone((zone) => {
    const cases = [
      new Date("2026-12-21T12:00:00Z"),
      new Date("2026-03-08T06:30:00Z"), // New York: the night the clocks go forward
      new Date("2026-11-01T05:30:00Z"), // New York: the night the clocks go back
      new Date("2028-02-28T23:30:00Z"), // leap day next
      new Date("2026-12-31T23:59:00Z"), // year boundary
    ];
    for (const at of cases) {
      const next = nextBoundary(at);
      assert.ok(next > at, `${zone} ${at.toISOString()}`);
      assert.notEqual(dayKey(next), dayKey(at), `${zone}: the day changes at ${next.toISOString()}`);
      assert.equal(dayKey(new Date(next.getTime() - 2000)), dayKey(at), `${zone}: not before ${next.toISOString()}`);
      assert.ok(next.getTime() - at.getTime() <= 24 * 3600 * 1000 + 1000);
      assert.ok(next.getUTCSeconds() === 1 || next.getSeconds() === 1);
    }
  });
});

test("4D: one timer for every reader; a change of day reaches them; a page seen again checks the day", () => {
  mock.timers.enable({ apis: ["setTimeout", "Date"], now: new Date("2026-12-21T12:00:00Z").getTime() });
  const saved = { document: globalThis.document, window: globalThis.window, TZ: process.env.TZ };
  process.env.TZ = "America/New_York";
  const handlers = {};
  globalThis.document = {
    visibilityState: "visible",
    addEventListener: (name, fn) => (handlers[name] = fn),
    removeEventListener: (name) => delete handlers[name],
  };
  globalThis.window = { addEventListener: (name, fn) => (handlers[name] = fn), removeEventListener: (name) => delete handlers[name] };
  try {
    refresh();
    let calls = 0;
    const stopA = todayStore.subscribe(() => (calls += 1));
    const stopB = todayStore.subscribe(() => (calls += 1));
    assert.deepEqual(Object.keys(handlers).sort(), ["focus", "pageshow", "visibilitychange"]);
    assert.equal(todayState().listeners, 2);
    assert.equal(todayState().timer, true);
    const first = todayStore.snapshot();
    // 7 AM in New York now; at 7 PM (midnight UTC) the UTC day changes first.
    mock.timers.tick(12 * 3600 * 1000 - 5000);
    assert.equal(calls, 0);
    mock.timers.tick(10_000);
    assert.equal(calls, 2, "both readers, from one timer");
    assert.notEqual(todayStore.snapshot(), first);
    // Asleep: the clock jumps two days and the timer has not run yet.
    mock.timers.setTime(new Date("2026-12-23T15:00:00Z").getTime());
    handlers.visibilitychange();
    assert.equal(calls, 4, "the page seen again checks the day");
    handlers.focus();
    assert.equal(calls, 4, "same day: nothing to tell");
    stopA();
    stopB();
    assert.equal(todayState().listeners, 0);
    assert.equal(todayState().timer, false, "no timer while nothing reads it");
    assert.deepEqual(Object.keys(handlers), []);
  } finally {
    mock.timers.reset();
    if (saved.TZ === undefined) delete process.env.TZ;
    else process.env.TZ = saved.TZ;
    globalThis.document = saved.document;
    globalThis.window = saved.window;
  }
});

test("4D: the cards and the open details read the same today; no polling", () => {
  const page = read("./pages/DiscoverJobsPage.jsx");
  const panel = read("./components/discover/JobDetailsPanel.jsx");
  assert.match(page, /const now = useToday\(\);/);
  assert.match(panel, /const postedNow = useToday\(\);/);
  assert.doesNotMatch(page, /setHours\(24/, "the page keeps no timer of its own");
  for (const file of ["./useToday.js", "./pages/DiscoverJobsPage.jsx", "./components/discover/JobDetailsPanel.jsx"]) {
    assert.doesNotMatch(read(file), /setInterval|apiRequest\([^)]*today/);
  }
});

test("4D: a long availability explanation shows its first sentence; the rest is one click away", async () => {
  assert.deepEqual(availabilityParts("Closed: Board B states a closing date of Nov 15, 2026. It was still listed in a search after that date."), {
    lead: "Closed: Board B states a closing date of Nov 15, 2026.",
    rest: "It was still listed in a search after that date.",
  });
  assert.deepEqual(availabilityParts("Seen in a search on Dec 2, 2026 (Board A)."), { lead: "Seen in a search on Dec 2, 2026 (Board A).", rest: "" });
  const Fresh = await compileComponent(here("components/discover/FreshnessDetails.jsx"));
  const raw = fixture.full.jobs.find((row) => row.freshness?.availability === "closed");
  const job = toListJob(raw, "recommended");
  const html = renderToHtml(Fresh, { freshness: job.freshness, opportunity: job.opportunityFreshness, now: new Date("2026-12-21T17:00:00Z") });
  assert.match(html, /aria-expanded="false"/);
  assert.match(html, /hidden=""/);
  assert.match(text(html), /More about availability/);
});

// ---------------------------------------------------------------- narrow cards

test("4D: on narrow screens the label sits below the title, and desktop is unchanged", () => {
  const css = read("./styles/discover.css");
  const narrow = css.slice(css.indexOf("@media (max-width: 479px)"));
  assert.match(narrow, /\.job-row-main \{\s*display: contents;/);
  // The mark spans 30 rows: a row gap would leave a blank band under the card's text.
  assert.match(narrow, /\.job-row \{\s*grid-template-columns: auto minmax\(0, 1fr\);\s*row-gap: 0;/);
  assert.match(narrow, /\.job-row-main > \.job-row-title \{\s*order: 1;/);
  assert.match(narrow, /\.job-row-side \{\s*order: 2;/);
  assert.match(narrow, /font-size: var\(--text-xs\)/, "no smaller than 12px");
  // The card's 11px lines (skills, tags, status, empty label) are 12px on a phone.
  assert.match(narrow, /\.job-row \.job-row-tech,\s*\.job-row \.job-row-tag,\s*\.job-row \.job-row-status,\s*\.job-row \.match-pill\.is-empty \{\s*font-size: var\(--text-xs\);/);
  assert.match(css, /\.job-row \{\s*position: relative;\s*display: grid;\s*grid-template-columns: auto minmax\(0, 1fr\) auto;/, "desktop grid as before");
});

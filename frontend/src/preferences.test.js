import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import test from "node:test";

import { FIT_FIELDS, fitItems, fitSummary, planSummary } from "./preferences.js";
import { compileComponent, renderToHtml } from "./testing/compileComponent.js";

const FIT = {
  job_title: { status: "match", detail: 'Title matches "Backend Engineer".' },
  location: { status: "unknown", detail: "Listed in Boston, MA - not one of your locations." },
  work_arrangement: { status: "conflict", detail: "The posting says Onsite; you chose Remote." },
  employment_type: { status: "not_set", detail: "" },
  industry: { status: "unknown", detail: "The posting does not mention your industries." },
};

test("fit items keep a fixed order and hide preferences that are not set", () => {
  assert.deepEqual(fitItems(FIT).map((i) => [i.key, i.text]), [
    ["job_title", "Matches"],
    ["location", "Not confirmed"],
    ["work_arrangement", "Conflicts"],
    ["industry", "Not confirmed"],
  ]);
  assert.deepEqual(FIT_FIELDS.map((f) => f.key), ["job_title", "location", "work_arrangement", "employment_type", "industry"]);
});

test("unknown is never shown as a match; bad input shows nothing", () => {
  assert.ok(fitItems(FIT).filter((i) => i.status === "unknown").every((i) => i.text === "Not confirmed"));
  for (const bad of [null, undefined, "x", {}, { location: { status: "weird" } }]) {
    assert.deepEqual(fitItems(bad), []);
  }
});

test("plan summary says what was searched and what was left out", () => {
  const text = planSummary({
    searches: [{ keyword: "ML intern", where: "Austin, TX" }, { keyword: "ML intern remote", where: null }],
    not_searched: { titles: ["Data intern"], locations: [] },
    notes: ["Adzuna has no remote filter: remote jobs are recognized from the posting text, when it says so."],
  });

  assert.equal(
    text,
    'Searched "ML intern" in Austin, TX, "ML intern remote". ' +
      "Not searched this time (limit of 2 searches): Data intern. " +
      "Adzuna has no remote filter: remote jobs are recognized from the posting text, when it says so.",
  );
  assert.equal(planSummary(undefined), "");
});

test("job details render each preference with its state and reason", async () => {
  // Phase 2B's PreferenceMatch replaced the Phase 1 PreferenceFit chips
  // (removed in Phase 2G.10); the same facts are checked here.
  const PreferenceMatch = await compileComponent(fileURLToPath(new URL("./components/discover/PreferenceMatch.jsx", import.meta.url)));
  const html = renderToHtml(PreferenceMatch, { fit: FIT });

  assert.ok(html.includes("Matches: 1 · Conflicts: 1 · Not confirmed: 2"));
  assert.match(html, /is-match[^>]*>.*?Job title<\/span><span class="preference-state">Matches</);
  assert.match(html, /is-conflict[^>]*>.*?Work arrangement<\/span><span class="preference-state">Conflicts</);
  assert.match(html, /is-unknown[^>]*>.*?Location<\/span><span class="preference-state">Not confirmed</);
  assert.ok(!html.includes("Employment type"), "a preference that is not set is not shown");
  // Reasons are one click away, never guessed.
  assert.ok(html.includes("The posting says Onsite; you chose Remote."));
  assert.match(html, /<ul id="[^"]+" class="preference-reasons" hidden="">/);
  assert.ok(html.includes(">Show reasons</button>"));

  const none = renderToHtml(PreferenceMatch, { fit: null, onEditPreferences: () => {} });
  assert.ok(none.includes("No job preferences are set, so fit is not checked."));
});

test("fit summary counts each status and names the conflicts", () => {
  assert.deepEqual(fitSummary(fitItems(FIT)), {
    match: 1,
    conflict: 1,
    unknown: 2,
    conflictLabels: ["Remote / hybrid / onsite"],
  });
});

test("job details show preference fit; list rows only name conflicts", () => {
  const read = (path) => readFileSync(fileURLToPath(new URL(path, import.meta.url)), "utf8");

  // Phase 2B: the details panel (Discover, Dashboard, Applications) shows
  // every preference; the compact list rows only show conflicts.
  assert.match(read("./components/discover/JobDetailsPanel.jsx"), /<PreferenceMatch fit=\{job\?\.preference_fit\}/);
  assert.match(read("./components/discover/JobListItem.jsx"), /Conflicts: \{job\.conflicts\.join/);
  assert.doesNotMatch(read("./components/discover/JobListItem.jsx"), /PreferenceMatch|PreferenceFit/);
});

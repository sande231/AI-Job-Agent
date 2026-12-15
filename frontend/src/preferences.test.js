import assert from "node:assert/strict";
import { fileURLToPath } from "node:url";
import test from "node:test";

import { FIT_FIELDS, fitItems, planSummary } from "./preferences.js";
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

test("the chips render readable labels and reasons", async () => {
  const PreferenceFit = await compileComponent(fileURLToPath(new URL("./components/PreferenceFit.jsx", import.meta.url)));
  const html = renderToHtml(PreferenceFit, { fit: FIT });

  assert.ok(html.includes("Title: <strong>Matches</strong>"));
  assert.ok(html.includes("Remote / hybrid / onsite: <strong>Conflicts</strong>"));
  assert.ok(html.includes("Location: <strong>Not confirmed</strong>"));
  assert.ok(html.includes("The posting says Onsite; you chose Remote."));
  assert.ok(!html.includes("Internship / full-time"));
  assert.equal(renderToHtml(PreferenceFit, { fit: null }), "");
});

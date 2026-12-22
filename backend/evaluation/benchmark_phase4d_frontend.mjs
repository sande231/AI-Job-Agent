// Phase 4D frontend benchmark: what the Discover page does with the full
// list (Phase 4C.1, GET /discovered-jobs) and the compact list (Phase 4D,
// ?view=compact) at each size, from the responses benchmark_phase4d.py
// wrote with --dump. Node, not a browser: parsing, deriving the cards,
// filtering, sorting and rendering the list to HTML (a proxy for the
// page's own render; the DOM and layout are not measured here).
//
//   node --expose-gc backend/evaluation/benchmark_phase4d_frontend.mjs DUMP_DIR OUT.json [runs]
//
// Median of the runs (3 by default). heap_mb: the heap held by the parsed
// response and its cards (after a garbage collection), the closest Node
// gives to what the page keeps.

import { readFileSync, writeFileSync, existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { performance } from "node:perf_hooks";

const FRONTEND = fileURLToPath(new URL("../../frontend/src/", import.meta.url));
const { DEFAULT_FILTERS, filterJobs, filterOptions, sortJobs, sortOptions, savedTabForJob, toListJobs } = await import(`${FRONTEND}discovery.js`);
const { oneCardPerOpportunity } = await import(`${FRONTEND}duplicates.js`);
const { compileComponent, renderToHtml } = await import(`${FRONTEND}testing/compileComponent.js`);
const JobList = await compileComponent(`${FRONTEND}components/discover/JobList.jsx`);

const [dumpDir, outPath, runsText] = process.argv.slice(2);
const RUNS = Number(runsText || 3);
const SIZES = [100, 1000, 5000, 10000, 20000];
const STATUSES = new Set(["Discovered", "Review", "Needs review", "Low match", "Saved", "Applied", "Analysis failed"]);
const median = (values) => [...values].sort((a, b) => a - b)[Math.floor(values.length / 2)];

function time(fn) {
  const started = performance.now();
  const value = fn();
  return [value, performance.now() - started];
}

function once(text) {
  globalThis.gc?.();
  const base = process.memoryUsage().heapUsed;
  const out = {};
  const [body, parse] = time(() => JSON.parse(text));
  out.parse_ms = parse;
  const [cards, derive] = time(() => {
    const saved = oneCardPerOpportunity(body.jobs || [])
      .filter((job) => STATUSES.has(job.status))
      .map((job) => ({ ...job, _tab: savedTabForJob(job) }));
    return toListJobs(saved.filter((job) => job._tab === "recommended"), "recommended")
      .concat(toListJobs(saved.filter((job) => job._tab === "other"), "other"));
  });
  out.derive_ms = derive;
  out.cards = cards.length;
  globalThis.gc?.();
  out.heap_mb = (process.memoryUsage().heapUsed - base) / 1e6;
  [, out.options_ms] = time(() => filterOptions(cards));
  [, out.filter_ms] = time(() => filterJobs(cards, { ...DEFAULT_FILTERS, query: "data" }));
  const sorts = sortOptions(cards, "recommended");
  [, out.sort_ms] = time(() => sorts.forEach((option) => sortJobs(cards, option.id)));
  const now = new Date("2026-12-21T17:00:00Z");
  [, out.render_ms] = time(() => renderToHtml(JobList, { jobs: cards, selectedKey: null, onSelect() {}, label: "Jobs", now }));
  return out;
}

const results = {};
for (const size of SIZES) {
  for (const kind of ["full", "compact"]) {
    const path = `${dumpDir}/${kind}_${size}.json`;
    if (!existsSync(path)) continue;
    const text = readFileSync(path, "utf8");
    const runs = Array.from({ length: RUNS }, () => once(text));
    const merged = { bytes: Buffer.byteLength(text), runs: RUNS };
    for (const key of Object.keys(runs[0])) merged[key] = Math.round(median(runs.map((run) => run[key])) * 100) / 100;
    results[`${kind}_${size}`] = merged;
    console.log(kind, size, merged);
  }
}
writeFileSync(outPath, `${JSON.stringify({ node: process.version, runs: RUNS, results }, null, 1)}\n`);

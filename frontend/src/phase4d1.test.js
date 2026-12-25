// Phase 4D.1: pay shown as the posting states it (this job's pay, the extras
// apart, what is not this job's pay named as such); link availability
// "Not checked"; the Discover drawers survive a failed load; the sort
// control stays inside the list panel on a phone. The pay fixture comes
// from the backend (backend/test_phase4d1_salary.py writes phase4d1_pay.json).

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

import { COMPENSATION_LABELS, payText, postingRequirements } from "./requirements.js";
import { SECTIONS } from "./sources.js";
import { SLOW_MS, SLOW_TEXT } from "./useSlow.js";
import { compileModule, renderToHtml } from "./testing/compileComponent.js";

const here = (path) => fileURLToPath(new URL(path, import.meta.url));
const read = (path) => readFileSync(here(path), "utf8");
const fixture = JSON.parse(read("./testing/fixtures/phase4d1_pay.json"));
const text = (html) => html.replace(/<[^>]+>/g, " ").replace(/&#x27;/g, "'").replace(/&quot;/g, '"').replace(/&amp;/g, "&").replace(/\s+/g, " ").trim();

function payRows(key) {
  const reading = postingRequirements(fixture.examples[key].requirements);
  const labels = new Set(["Pay", "Not this job's pay", "Other compensation", ...Object.values(COMPENSATION_LABELS)]);
  return reading.facts.filter((row) => labels.has(row.label)).map((row) => [row.label, row.value]);
}

// ---------------------------------------------------------------- pay

test("4D.1: the four Phase 4D false claims are never shown as the job's pay", () => {
  // Phase 4D.2 (changed assertion): was "4d1.2". The posting reader is 4d2.1; its pay readings are the
  // same (the pay reader stays 4d1.2), so every row below is unchanged.
  // Phase 4D.2.1 (changed assertion): was "4d2.1"; the posting reader is 4d21.1 (the pay reader is unchanged).
  // Phase 4D.2.2 (changed assertion): was "4d21.1"; the posting reader is 4d21.2 (the pay reader is
  // unchanged, and every pay row below is the same).
  // Phase 4D.2.3 (changed assertion): was "4d21.2"; rules 4d21.3 (qualification accuracy finalization).
  // Phase 4D.2.4 (changed assertion): was "4d21.3"; rules 4d21.4 (qualification safety finalization).
  // Phase 4D FINAL (changed assertion): was "4d21.4"; rules 4d21.5 (qualification safety containment).
  assert.equal(fixture.rules_version, "4d21.5");
  assert.deepEqual(payRows("commission"), [
    ["Pay", "$18 per hour (currency not stated)"],
    ["Commission", "up to $2,000 commission per month (currency not stated)"],
  ]);
  assert.deepEqual(payRows("other_role"), [
    ["Pay", "$34 per hour (currency not stated)"],
    ["Not this job's pay", "$150,000 a year: another role's or other employees' pay"],
  ]);
  assert.deepEqual(payRows("future_pay"), [
    ["Pay", "$25 per hour (currency not stated)"],
    ["Not this job's pay", "$85,000: future pay (after a conversion, graduation or raise)"],
  ]);
  assert.deepEqual(payRows("tuition"), [
    ["Pay", "$20 per hour (currency not stated)"],
    ["Education assistance", "up to $5,250 education assistance per year (currency not stated)"],
  ]);
});

test("4D.1: stated formats, commission only and unknowns are shown as written", () => {
  assert.deepEqual(payRows("formats"), [
    ["Pay", "$22 per hour"],
    ["Pay", "€2,000 one-time payment"],
    ["Allowance", "A$65 allowance per day"],
  ]);
  assert.deepEqual(payRows("indian"), [["Pay", "₹25,000 stipend per month"]]);
  assert.deepEqual(payRows("dollars_range"), [["Pay", "15 – 18 dollars per hour (currency not stated)"]]);
  assert.deepEqual(payRows("commission_only"), [["Pay", "Commission only: the posting states no base pay"]]);
  assert.deepEqual(payRows("unknown_currency"), [["Pay", "$16 per hour (currency not stated)"]]);
  assert.deepEqual(payRows("unknown_period"), [["Pay", "$4,000 (period not stated)"]]);
});

test("4D.1: an amount is never converted, and nothing missing is filled in", () => {
  assert.equal(payText({ kind: "salary", min: null, max: 30, currency: null, symbol: "$", period: "hour" }), "up to $30 per hour (currency not stated)");
  assert.equal(payText({ kind: "salary", min: 40000, max: null, currency: "INR", period: "month" }), "at least ₹40,000 per month");
  assert.equal(payText({ kind: "one_time", min: 5000, max: 5000, currency: null, symbol: "$", period: "total" }), "$5,000 one-time payment (currency not stated)");
  assert.equal(payText({ kind: "bonus", min: 1000, max: 1000, currency: null, symbol: "$", period: null }), "$1,000 bonus (currency not stated)");
  for (const example of Object.values(fixture.examples)) {
    for (const item of example.requirements.compensation) {
      if (!item.currency) assert.match(payText(item), /currency not stated|Commission only/);
    }
  }
});

// ---------------------------------------------------------------- links

test("4D.1: link availability is 'Not checked', never 'none broken'", () => {
  const links = SECTIONS.find((section) => section.rows.some((row) => row[1].startsWith("postings.links.")));
  assert.equal(links.availability, "Not checked");
  assert.match(links.note, /does not automatically visit job links/);
  const all = JSON.stringify(SECTIONS);
  assert.doesNotMatch(all, /Confirmed broken|none broken|working link|links work/i);
  // Separate counts: missing, invalid, unsafe and complete addresses.
  const paths = links.rows.map((row) => row[1]);
  for (const kind of ["valid", "invalid", "unsafe", "missing"]) {
    assert.ok(paths.includes(`postings.links.${kind}`), kind);
  }
  assert.equal(links.rows.find((row) => row[1] === "postings.links.valid")[0], "Complete web address");
  const drawer = read("./components/discover/ManageSourcesDrawer.jsx");
  assert.match(drawer, /<dt>Link availability<\/dt>/);
});

// ---------------------------------------------------------------- drawers that cannot load

test("4D.1: a drawer whose code cannot load says so, with Close and Try again", async () => {
  const loader = await compileModule(here("components/discover/drawerLoad.jsx"));
  for (const name of ["Trends", "Duplicate review", "Manage sources"]) {
    const failed = await loader.loadOrUnavailable(() => Promise.reject(new TypeError("Failed to fetch dynamically imported module")), name);
    const html = renderToHtml(failed.default, { onClose() {}, onRetry() {} });
    const words = text(html);
    assert.match(words, new RegExp(`${name} could not open`));
    assert.match(words, /Check your connection, then try again\. Nothing was changed\./);
    assert.match(words, /Try again/);
    assert.match(words, /Close/);
    assert.match(html, /role="alertdialog"/);
  }
  // A load that throws at once is caught too.
  const thrown = await loader.loadOrUnavailable(() => {
    throw new Error("offline");
  }, "Trends");
  assert.match(text(renderToHtml(thrown.default, { onClose() {} })), /Trends could not open/);
  // A load that works gives the drawer itself.
  const real = { default: () => null };
  assert.equal(await loader.loadOrUnavailable(() => Promise.resolve(real), "Trends"), real);
});

test("4D.1: a drawer that fails while showing is replaced by the message, and Try again resets it", async () => {
  const { DrawerBoundary } = await compileModule(here("components/discover/DrawerLoader.jsx"));
  assert.deepEqual(DrawerBoundary.getDerivedStateFromError(new Error("boom")), { failed: true });
  let retried = 0;
  const boundary = new DrawerBoundary({ name: "Trends", onClose() {}, onRetry: () => (retried += 1), children: "child" });
  assert.equal(boundary.render(), "child");
  let next = null;
  boundary.setState = (value) => (next = value);
  boundary.state = { failed: true };
  const shown = boundary.render();
  assert.equal(shown.props.name, "Trends");
  shown.props.onRetry();
  assert.deepEqual(next, { failed: false });
  assert.equal(retried, 1);
});

test("4D.1: every Discover drawer is loaded only when opened, guarded, and never retried on its own", () => {
  const page = read("./pages/DiscoverJobsPage.jsx");
  for (const file of ["JobTrendsDrawer", "DuplicateReviewDrawer", "ManageSourcesDrawer"]) {
    assert.match(page, new RegExp(`import\\("\\.\\./components/discover/${file}"\\)`), file);
  }
  assert.doesNotMatch(page, /\blazy\(\(\) => import/, "no drawer bypasses lazyDrawer");
  assert.equal((page.match(/<DrawerBoundary\b/g) || []).length, 3);
  // Closing or Try again makes a fresh lazy drawer (the next opening loads again).
  assert.equal((page.match(/onRetry=\{\(\) => reloadDrawer\("(trends|review|sources)"\)\}/g) || []).length, 6);
  assert.equal((page.match(/onClose=\{\(\) => closeDrawer\(set(Trends|Review|Sources)Open, "(trends|review|sources)"\)\}/g) || []).length, 6);
  // Focus returns to the button that opened it, even after Try again replaced the message.
  assert.match(page, /drawerOpener\.current = document\.activeElement;/);
  assert.match(page, /if \(lost && opener\?\.isConnected\) opener\.focus\(\);/);
  assert.equal((page.match(/openDrawer\(set(Trends|Review|Sources)Open\)/g) || []).length, 5);
  const loader = read("./components/discover/DrawerLoader.jsx") + read("./components/discover/drawerLoad.jsx");
  for (const code of [loader, read("./useSlow.js")]) {
    assert.doesNotMatch(code, /setInterval|apiRequest|fetch\(/, "nothing retries or sends on its own");
  }
  for (const file of ["JobTrendsDrawer", "DuplicateReviewDrawer", "ManageSourcesDrawer"]) {
    const code = read(`./components/discover/${file}.jsx`);
    assert.match(code, /Try again/, file);
    assert.match(code, /useSlow\(/, file);
    // A retry only reads again: it is never a POST of a change.
    const retry = code.slice(code.indexOf("Try again") - 600, code.indexOf("Try again"));
    assert.doesNotMatch(retry, /method: "POST"/, file);
    assert.match(code, /useDialogFocus\(open, panelRef, onClose\)/, `${file}: Escape closes it and focus returns`);
  }
  assert.ok(SLOW_MS >= 5000);
  assert.match(SLOW_TEXT, /keep waiting/);
});

test("4D.1: a stale answer never replaces a newer one, and closing stops listening", () => {
  for (const file of ["JobTrendsDrawer", "DuplicateReviewDrawer", "ManageSourcesDrawer"]) {
    const code = read(`./components/discover/${file}.jsx`);
    assert.match(code, /let active = true;[\s\S]*?return \(\) => \{\s*active = false;/, file);
  }
  // Trends: each answer is kept with the request it answers.
  assert.match(read("./components/discover/JobTrendsDrawer.jsx"), /result\.key === requestKey/);
});

// ---------------------------------------------------------------- 320px sort

function rule(css, selector, within = css) {
  const at = within.indexOf(`${selector} {`);
  assert.ok(at >= 0, selector);
  return within.slice(at, within.indexOf("}", at));
}

test("4D.1: the job count and the sort control wrap inside the list panel", () => {
  const css = read("./styles/discover.css");
  assert.match(rule(css, ".toolbar-row.is-status"), /flex-wrap: wrap;/);
  assert.doesNotMatch(rule(css, ".toolbar-row.is-status"), /flex-wrap: nowrap/);
  const sort = rule(css, ".sort-field");
  assert.match(sort, /min-width: 0;/);
  assert.match(sort, /max-width: 100%;/);
  assert.match(rule(css, ".sort-field select"), /max-width: 100%;/);
  const phone = css.slice(css.indexOf("@media (max-width: 479px) {"));
  assert.match(rule(css, ".toolbar-row.is-status .sort-field", phone), /flex: 1 1 100%;/);
  // Text no smaller than the minimum (12px).
  assert.match(rule(css, ".sort-label"), /font-size: var\(--text-xs\);/);
  assert.match(read("./styles/tokens.css"), /--text-xs: 12px;/);
});

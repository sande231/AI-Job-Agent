// Design-system helpers and the reusable components in components/ui.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { fileURLToPath } from "node:url";

import { compileComponent, compileModule, renderToHtml } from "./testing/compileComponent.js";
import { firstName, initials, statusTone } from "./ui.js";

const here = (path) => fileURLToPath(new URL(path, import.meta.url));
const read = (path) => readFileSync(here(path), "utf8");

const Button = await compileComponent(here("./components/ui/Button.jsx"));
const StatusBadge = await compileComponent(here("./components/ui/StatusBadge.jsx"));
const StatCard = await compileComponent(here("./components/ui/StatCard.jsx"));
const DashboardWidget = await compileComponent(here("./components/ui/DashboardWidget.jsx"));
const EmptyState = await compileComponent(here("./components/ui/EmptyState.jsx"));
const skeletonModule = await compileModule(here("./components/ui/LoadingSkeleton.jsx"));
const Avatar = await compileComponent(here("./components/ui/Avatar.jsx"));

const FakeIcon = () => null;

test("initials use the first and last word, never invented letters", () => {
  assert.equal(initials("Alex Example"), "AE");
  assert.equal(initials("  alex  "), "A");
  assert.equal(initials("Mary Ann van Example"), "ME");
  assert.equal(initials("Élodie Ünal"), "ÉÜ");
  assert.equal(initials(""), "");
  assert.equal(initials(null), "");
  assert.equal(initials("— 123"), "");
});

test("first name is the first word with letters", () => {
  assert.equal(firstName("Alex Example"), "Alex");
  assert.equal(firstName("   "), "");
  assert.equal(firstName(undefined), "");
  assert.equal(firstName("Dr. Alex"), "Dr.");
});

test("each status has a tone; unknown ones are neutral", () => {
  assert.equal(statusTone("Offer"), "success");
  assert.equal(statusTone("Rejected"), "error");
  assert.equal(statusTone("Interview"), "ai");
  assert.equal(statusTone("Applied"), "primary");
  assert.equal(statusTone("Saved"), "neutral");
  assert.equal(statusTone("Something new"), "neutral");
  assert.equal(statusTone(undefined), "neutral");
});

test("buttons have a type, a variant and accessible icon-only text", () => {
  const html = renderToHtml(Button, { variant: "primary", icon: FakeIcon }, "Save");
  assert.match(html, /^<button type="button" class="btn btn-primary btn-md">/);
  assert.ok(html.includes("Save</button>"));

  const iconOnly = renderToHtml(Button, { iconOnly: true, icon: FakeIcon, variant: "ghost" }, "Refresh");
  assert.ok(iconOnly.includes('<span class="sr-only">Refresh</span>'));
  assert.ok(iconOnly.includes("btn-icon-only"));

  const submit = renderToHtml(Button, { type: "submit", disabled: true }, "Send");
  assert.ok(submit.includes('type="submit"') && submit.includes("disabled"));
});

test("a status badge always shows its text", () => {
  const html = renderToHtml(StatusBadge, { status: "Offer" });
  assert.ok(html.includes("tone-success"));
  assert.ok(html.includes(">Offer</span>"));
  assert.ok(renderToHtml(StatusBadge, {}).includes("Unknown"));
});

test("a stat card is a plain card, or one button when it opens a page", () => {
  const plain = renderToHtml(StatCard, { label: "Interviews", value: 2, hint: "1 upcoming", icon: FakeIcon });
  assert.match(plain, /^<div class="ui-stat-card">/);
  assert.ok(plain.includes(">Interviews<") && plain.includes(">2<") && plain.includes(">1 upcoming<"));

  const clickable = renderToHtml(StatCard, { label: "Saved Jobs", value: 3, onClick: () => {}, actionLabel: "Open Applications" });
  assert.match(clickable, /^<button type="button" class="ui-stat-card is-interactive"/);
  assert.ok(clickable.includes('aria-label="Saved Jobs: 3. Open Applications"'));
});

test("a widget is a labelled section with optional actions", () => {
  const html = renderToHtml(DashboardWidget, { title: "Upcoming interviews", description: "Next 2", actions: "View all" }, "body");
  const id = html.match(/aria-labelledby="([^"]+)"/)[1];
  assert.ok(html.includes(`<h2 id="${id}" class="widget-title">Upcoming interviews</h2>`));
  assert.ok(html.includes('<div class="widget-actions">View all</div>'));
  assert.ok(html.includes('<div class="widget-body">body</div>'));
});

test("empty and error states; errors are announced", () => {
  const empty = renderToHtml(EmptyState, { title: "No interviews yet", description: "They appear here." });
  assert.ok(!empty.includes('role="alert"'));
  assert.ok(empty.includes("No interviews yet") && empty.includes("They appear here."));

  const error = renderToHtml(EmptyState, { title: "Unable to load", tone: "error", action: "Try Again" });
  assert.ok(error.includes('role="alert"') && error.includes("Try Again"));
});

test("skeletons are hidden from screen readers, which hear the label", () => {
  const html = renderToHtml(skeletonModule.default, { label: "Loading dashboard...", lines: 2 });
  assert.ok(html.includes('role="status"') && html.includes('aria-busy="true"'));
  assert.ok(html.includes('<span class="sr-only">Loading dashboard...</span>'));
  assert.equal(html.split('aria-hidden="true"').length - 1, 2);
  assert.ok(renderToHtml(skeletonModule.SkeletonBlock, { width: 40, height: 10 }).includes("width:40px"));
});

test("the avatar shows initials, or an icon when there is no name", () => {
  assert.ok(renderToHtml(Avatar, { name: "Alex Example" }).includes(">AE</span>"));
  assert.ok(renderToHtml(Avatar, { name: "" }).includes("<svg"));
});

test("tokens define the requested palette, and components use variables", () => {
  const tokens = read("./styles/tokens.css").toLowerCase();
  for (const [name, value] of [
    ["--color-primary", "#2563eb"], ["--color-sidebar", "#0f172a"], ["--color-bg", "#f8fafc"],
    ["--color-card", "#ffffff"], ["--color-text", "#0f172a"], ["--color-text-secondary", "#475569"],
    ["--color-border", "#e2e8f0"], ["--color-success", "#15803d"], ["--color-warning", "#b45309"],
    ["--color-error", "#dc2626"], ["--color-ai", "#7c3aed"],
  ]) {
    assert.match(tokens, new RegExp(`${name}: ${value};`), name);
  }

  const css = read("./styles/ui.css");
  assert.doesNotMatch(css, /#2563eb|#0f172a/i, "brand colors come from tokens");
  assert.match(read("./index.css"), /prefers-reduced-motion: reduce/);
  assert.doesNotMatch(read("./index.css"), /1126px|text-align: center/);
});

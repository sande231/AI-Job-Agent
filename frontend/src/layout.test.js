// The app frame: navigation config, sidebar, header, drawer, bottom bar.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { fileURLToPath } from "node:url";

import { compileComponent, compileModule, renderToHtml } from "./testing/compileComponent.js";

const here = (path) => fileURLToPath(new URL(path, import.meta.url));
const read = (path) => readFileSync(here(path), "utf8");

const nav = await compileModule(here("./components/layout/navigation.js"));
const Sidebar = await compileComponent(here("./components/layout/Sidebar.jsx"));
const TopHeader = await compileComponent(here("./components/layout/TopHeader.jsx"));
const mobile = await compileModule(here("./components/layout/MobileNavigation.jsx"));
const AppLayout = await compileComponent(here("./components/layout/AppLayout.jsx"));
const noop = () => {};
const count = (html, text) => html.split(text).length - 1;

test("navigation has exactly the five real pages", () => {
  assert.deepEqual(nav.NAV_ITEMS.map((item) => item.id), ["dashboard", "discover", "applications", "interviews", "profile"]);
  assert.deepEqual(nav.NAV_ITEMS.map((item) => item.label), ["Dashboard", "Discover Jobs", "Applications", "Interviews", "Profile & Resume"]);
  for (const id of nav.NAV_ITEMS.map((item) => item.id)) {
    assert.ok(read("./App.jsx").includes(`case "${id}"`), `App renders ${id}`);
  }
});

test("page titles and the highlighted item (job details follows its origin)", () => {
  assert.equal(nav.pageTitle("applications"), "Applications");
  assert.equal(nav.pageTitle("job-details"), "Job details");
  assert.equal(nav.pageTitle("nope"), "Dashboard");
  assert.equal(nav.activeNavItem("job-details", "applications"), "applications");
  assert.equal(nav.activeNavItem("job-details", "dashboard"), "dashboard");
  assert.equal(nav.activeNavItem("job-details", undefined), "discover");
  assert.equal(nav.activeNavItem("interviews", "discover"), "interviews");
});

test("the collapsed choice is remembered, and broken storage is harmless", () => {
  const store = new Map();
  const storage = { getItem: (k) => store.get(k) ?? null, setItem: (k, v) => store.set(k, v) };
  assert.equal(nav.readSidebarCollapsed(storage), false);
  nav.writeSidebarCollapsed(storage, true);
  assert.equal(store.get("jobAgent.sidebarCollapsed"), "true");
  assert.equal(nav.readSidebarCollapsed(storage), true);

  const broken = { getItem: () => { throw new Error("blocked"); }, setItem: () => { throw new Error("blocked"); } };
  assert.equal(nav.readSidebarCollapsed(broken), false);
  assert.doesNotThrow(() => nav.writeSidebarCollapsed(broken, true));
  assert.equal(nav.readSidebarCollapsed(null), false);
});

test("the sidebar marks the current page and shows the profile initials", () => {
  const html = renderToHtml(Sidebar, { activeItem: "applications", onNavigate: noop, collapsed: false, onToggleCollapsed: noop, profileName: "Alex Example" });

  assert.equal(count(html, 'class="nav-item'), 5);
  assert.equal(count(html, 'aria-current="page"'), 1);
  assert.match(html, /class="nav-item is-active" aria-current="page"><svg[^]*?<span class="nav-label">Applications<\/span>/);
  assert.ok(html.includes(">AE</span>") && html.includes("Alex Example"));
  assert.ok(html.includes('aria-expanded="true"') && html.includes("Collapse sidebar"));
  assert.ok(!html.includes("nav-tooltip"), "no tooltips while expanded");
  assert.ok(html.includes("AI Job Agent"));
});

test("collapsed: icons with tooltips; names stay for screen readers", () => {
  const html = renderToHtml(Sidebar, { activeItem: "dashboard", onNavigate: noop, collapsed: true, onToggleCollapsed: noop, profileName: "" });

  assert.ok(html.includes('class="sidebar is-collapsed"'));
  for (const label of ["Dashboard", "Discover Jobs", "Applications", "Interviews"]) {
    assert.ok(html.includes(`<span class="nav-label">${label}</span>`), label);
    assert.ok(html.includes(`<span class="nav-tooltip" aria-hidden="true">${label}</span>`), label);
  }
  assert.ok(html.includes('aria-expanded="false"') && html.includes('<span class="sr-only">Expand sidebar</span>'));
  assert.ok(html.includes("Your profile"), "neutral text when there is no name");
});

test("the header has a title, Refresh, profile shortcut and menu button", () => {
  const html = renderToHtml(TopHeader, { title: "Interviews", onRefresh: noop, onOpenProfile: noop, onOpenMenu: noop, menuOpen: false, profileName: "Alex Example" });

  assert.ok(html.includes('<p class="topbar-title">Interviews</p>'));
  assert.ok(html.includes('data-testid="header-refresh"') && html.includes("Refresh"));
  assert.ok(html.includes('aria-label="Open Profile &amp; Resume (Alex Example)"'));
  assert.ok(html.includes('aria-label="Open navigation menu"') && html.includes('aria-expanded="false"') && html.includes('aria-controls="mobile-drawer"'));
  assert.ok(!html.includes("topbar-connection"), "no warning while not disconnected");
  assert.ok(renderToHtml(TopHeader, { title: "X", actions: "ACTION" }).includes("ACTION"));
});

test("bottom navigation: five labelled buttons, current page marked", () => {
  const html = renderToHtml(mobile.BottomNavigation, { activeItem: "profile", onNavigate: noop });

  assert.equal(count(html, 'class="bottom-nav-item'), 5);
  assert.match(html, /class="bottom-nav-item is-active" aria-current="page" aria-label="Profile &amp; Resume"/);
  assert.ok(html.includes(">Home<") && html.includes(">Profile<"));
});

test("the drawer is a labelled modal dialog, rendered only when open", () => {
  assert.equal(renderToHtml(mobile.MobileDrawer, { open: false, onClose: noop, activeItem: "dashboard", onNavigate: noop }), "");

  const html = renderToHtml(mobile.MobileDrawer, { open: true, onClose: noop, activeItem: "interviews", onNavigate: noop, profileName: "Alex Example" });
  assert.ok(html.includes('role="dialog"') && html.includes('aria-modal="true"') && html.includes('id="mobile-drawer"'));
  assert.ok(html.includes('aria-label="Close navigation menu"'));
  assert.equal(count(html, 'class="drawer-item'), 5);
  assert.match(html, /class="drawer-item is-active" aria-current="page"><svg[^]*?<\/svg>Interviews/);
  assert.ok(html.includes("Backend") || html.includes("Checking backend"));

  const source = read("./components/layout/MobileNavigation.jsx");
  assert.match(source, /event\.key === "Escape"/);
  assert.match(source, /returnTo\?\.focus\(\)/);
  assert.match(source, /event\.key !== "Tab"/);
});

test("the layout has a skip link, one main area and every navigation", () => {
  const html = renderToHtml(AppLayout, { activeItem: "dashboard", title: "Dashboard", onNavigate: noop, onRefresh: noop, profileName: "" }, "PAGE");

  assert.ok(html.includes('<a class="skip-link" href="#main-content">Skip to content</a>'));
  assert.equal(count(html, "<main"), 1);
  assert.ok(html.includes('id="main-content" tabindex="-1">PAGE</main>'));
  assert.ok(html.includes('class="sidebar"') && html.includes('class="topbar"') && html.includes('class="bottom-nav"'));
});

test("responsive rules: sidebar from 1024px, drawer below, bottom bar below 768px", () => {
  const css = read("./styles/layout.css");
  assert.match(css, /@media \(max-width: 1023px\) \{\s*\.sidebar \{\s*display: none;/);
  assert.match(css, /@media \(max-width: 767px\)[^]*\.bottom-nav \{\s*position: fixed;/);
  assert.match(css, /\.app-main \{[^}]*max-width: var\(--content-max-width\);/);
  assert.match(css, /safe-area-inset-bottom/);
  assert.match(read("../index.html"), /<title>AI Job Agent<\/title>/);
});

test("on phones text-style targets are at least 24px tall (WCAG 2.2 target size)", () => {
  const css = readFileSync(new URL("./styles/ui.css", import.meta.url), "utf8");
  const block = css.slice(css.indexOf("Phase 2G.13"));
  for (const selector of [".link-button", ".next-action-item", ".app-card-open", ".iv-card-open"]) assert.ok(block.includes(selector), selector);
  assert.equal((block.match(/min-height: 24px;/g) || []).length, 2);
  // Focused fields scroll clear of the sticky bars.
  const layout = readFileSync(new URL("./styles/layout.css", import.meta.url), "utf8");
  assert.match(layout, /scroll-padding-top: calc\(var\(--header-height\)/);
  assert.match(layout, /scroll-padding-bottom: calc\(var\(--bottom-nav-height\)/);
});

test("below 360px the bottom bar labels are tightened, not shrunk, so 'Applications' fits at 320px", () => {
  const css = readFileSync(new URL("./styles/layout.css", import.meta.url), "utf8");
  const block = css.slice(css.lastIndexOf("@media (max-width: 359px)"));
  assert.match(block, /\.bottom-nav-item \{[^}]*letter-spacing: -0\.02em;/);
  assert.doesNotMatch(block, /font-size/);
});

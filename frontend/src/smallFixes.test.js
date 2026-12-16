// Connection indicator, collapsible panels on phones, panel summaries
// and plural wording. Components are compiled and rendered for real.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { afterEach, test } from "node:test";
import { fileURLToPath } from "node:url";

import {
  CONNECTION,
  apiRequest,
  checkConnection,
  getConnectionState,
  onConnectionChange,
} from "./api.js";
import { interviewSummary, notesSummary } from "./panelSummaries.js";
import { compileComponent, compileModule, renderToHtml } from "./testing/compileComponent.js";

const here = (path) => fileURLToPath(new URL(path, import.meta.url));
const read = (path) => readFileSync(here(path), "utf8");
const realFetch = globalThis.fetch;

afterEach(() => {
  globalThis.fetch = realFetch;
});

const respond = (status) => async () =>
  new Response(JSON.stringify({ message: "ok" }), {
    status,
    headers: { "Content-Type": "application/json" },
  });

const unreachable = async () => {
  throw new TypeError("Failed to fetch");
};

// ---------------- connection indicator ----------------

test("the connection state follows what really happens to requests", async () => {
  const seen = [];
  const stop = onConnectionChange((state) => seen.push(state));

  globalThis.fetch = unreachable;
  await assert.rejects(apiRequest("/applications"));
  assert.equal(getConnectionState(), CONNECTION.DISCONNECTED);

  // Any HTTP answer, even an error, means the backend is up.
  globalThis.fetch = respond(500);
  await assert.rejects(apiRequest("/applications"));
  assert.equal(getConnectionState(), CONNECTION.CONNECTED);

  globalThis.fetch = unreachable;
  assert.equal(await checkConnection(), CONNECTION.DISCONNECTED);

  globalThis.fetch = respond(200);
  assert.equal(await checkConnection(), CONNECTION.CONNECTED);

  stop();
  globalThis.fetch = unreachable;
  await checkConnection();

  // Listeners hear changes only, and nothing after unsubscribing.
  assert.deepEqual(seen, ["disconnected", "connected", "disconnected", "connected"]);
});

test("checkConnection asks the backend's light root route", async () => {
  const urls = [];
  globalThis.fetch = async (url) => {
    urls.push(url);
    return respond(200)();
  };

  await checkConnection();

  assert.equal(urls.length, 1);
  assert.match(urls[0], /\/$/);
});

test("the sidebar shows the real state, never a fixed 'connected'", async () => {
  const Sidebar = await compileComponent(here("./components/layout/Sidebar.jsx"));
  const html = renderToHtml(Sidebar, { activeItem: "dashboard", onNavigate: () => {}, profileName: "" });

  assert.ok(html.includes('role="status"'));
  assert.ok(html.includes("Checking backend..."), "starts as 'checking', not 'connected'");
  assert.match(read("./components/layout/useConnectionState.js"), /useSyncExternalStore\(\s*onConnectionChange,\s*getConnectionState/);
  // One app-wide check loop (start, every 30 s, focus / network changes).
  const layout = read("./components/layout/AppLayout.jsx");
  assert.match(layout, /checkConnection\(\)/);
  assert.match(layout, /setInterval\(check, CONNECTION_CHECK_INTERVAL_MS\)/);
  for (const event of ["focus", "online", "offline"]) {
    assert.ok(layout.includes(`window.addEventListener("${event}", check)`), event);
  }
});

test("each state has its own text and style", async () => {
  const { ConnectionStatus } = await compileModule(here("./components/layout/ConnectionStatus.jsx"));

  const text = (state) => renderToHtml(ConnectionStatus, { state });

  assert.ok(text("connected").includes("Backend connected"));
  assert.ok(text("connected").includes("connection-connected"));
  assert.ok(text("disconnected").includes("Backend not reachable"));
  assert.ok(text("disconnected").includes("connection-disconnected"));
  assert.ok(text("checking").includes("Checking backend..."));
  assert.ok(text("nonsense").includes("Checking backend..."));
  // Collapsed sidebar: dot only, text kept for screen readers.
  assert.ok(renderToHtml(ConnectionStatus, { state: "connected", compact: true }).includes('<span class="sr-only">Backend connected</span>'));
});

test("phones and tablets show the status only when the backend is unreachable", () => {
  assert.match(read("./components/layout/TopHeader.jsx"), /\{connection === "disconnected" && \(/);

  const css = read("./styles/layout.css");
  const tablet = css.slice(css.indexOf("@media (max-width: 1023px)"));
  assert.match(tablet, /\.sidebar \{\s*display: none;/);
  assert.match(tablet, /\.topbar-connection \{\s*display: inline-flex;/);
  assert.match(css, /\.topbar-menu-button,\n\.topbar-brand,\n\.topbar-connection \{\s*display: none;/);
});

// ---------------- collapsible Interview / Notes ----------------

test("on phones a panel starts closed with a summary; on desktop it is open", async () => {
  const Panel = await compileComponent(here("./components/CollapsiblePanel.jsx"));
  const props = { title: "Notes", summary: "No notes" };

  const phone = renderToHtml(Panel, { ...props, collapsible: true }, "secret draft");
  assert.ok(phone.includes('aria-expanded="false"'));
  assert.ok(phone.includes(">No notes</span>"));
  assert.match(phone, /<div id="[^"]+" hidden="">secret draft<\/div>/);

  const desktop = renderToHtml(Panel, { ...props, collapsible: false }, "secret draft");
  assert.ok(desktop.includes("<h3>Notes</h3>secret draft"));
  assert.ok(!desktop.includes("aria-expanded"));
  assert.ok(!desktop.includes("No notes"));
});

test("Applications details fold the long sections, and only on phones", () => {
  // Phase 2C: the details drawer replaced the per-card panels.
  const page = read("./pages/ApplicationsPage.jsx");
  const drawer = read("./components/applications/ApplicationDetailsDrawer.jsx");

  assert.match(page, /const phone = useMediaQuery\(PHONE_QUERY\);/);
  assert.match(read("./useMediaQuery.js"), /max-width: 767px/);
  // AI analysis, materials, saved preparation materials (submitted
  // applications, Phase 2D.5) and more actions fold on phones.
  assert.equal((drawer.match(/collapsible=\{phone\}/g) || []).length, 4);
  // The notes draft lives in the drawer, which asks before discarding it.
  assert.match(drawer, /const \[notesDraft, setNotesDraft\] = useState/);
  assert.match(drawer, /registerUnsaved\("application-notes"/);
  assert.match(drawer, /Discard unsaved notes\?/);
});

test("collapsed summaries are short and warn about unsaved work", () => {
  const app = { notes: "Recruiter said to expect a call next week about next steps.", interview_date: null };

  assert.equal(notesSummary(app, undefined), "Recruiter said to expect a call next wee...");
  assert.equal(notesSummary(app, app.notes), "Recruiter said to expect a call next wee...");
  assert.equal(notesSummary(app, "changed"), "Unsaved changes");
  assert.equal(notesSummary({ notes: "  " }, undefined), "No notes");
  assert.equal(notesSummary({ notes: null }, ""), "No notes");
  assert.equal(notesSummary({ notes: "Short" }, undefined), "Short");

  assert.equal(interviewSummary(app, ""), "Not scheduled");
  assert.equal(interviewSummary(app, "2026-12-18T14:00"), "New date picked - not saved yet");
  assert.equal(interviewSummary({ interview_date: "not a date" }, ""), "not a date");
  assert.ok(/2026/.test(interviewSummary({ interview_date: "2026-12-18 14:00:00" }, "")));
});

// ---------------- score badges and wording ----------------

test("score badges are fixed squares, so they stay circles on phones", () => {
  const css = read("./App.css");

  for (const [name, size] of [["application-match", 64], ["score", 60], ["analysis-score", 76], ["skipped-score", 58]]) {
    const rule = css.match(new RegExp(`\\n\\.${name} \\{([^}]*)\\}`))[1];
    assert.match(rule, new RegExp(`\\bwidth: ${size}px;`), name);
    assert.match(rule, new RegExp(`\\bheight: ${size}px;`), name);
    assert.match(rule, /flex: 0 0 auto;/, name);
    assert.doesNotMatch(rule, /min-width/, name);
  }
});

test("no '(s)' or fixed plurals next to counts", () => {
  for (const file of [
    "./pages/DashboardPage.jsx",
    "./pages/DiscoverJobsPage.jsx",
    "./pages/ApplicationsPage.jsx",
    "./components/FormAssistancePanel.jsx",
    "./components/profile/ResumeReviewPanel.jsx",
  ]) {
    const source = read(file);
    assert.doesNotMatch(source, /[a-z]\(s\)/, file);
    assert.doesNotMatch(source, /\?\? 0\} jobs to review/, file);
  }

  assert.match(read("./pages/DashboardPage.jsx"), /countLabel\(reviewCount, "job"\)/);
});

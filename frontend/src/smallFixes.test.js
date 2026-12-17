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

// ---------------- score badges and wording ----------------

test("score badges are fixed squares, so they stay circles on phones", () => {
  // Phase 2B's MatchScoreRing replaced the Phase 1 score badges (their
  // CSS was removed in Phase 2G.10): one size gives both width and
  // height, and the ring never shrinks in a flex row.
  const ring = read("./components/discover/MatchScoreRing.jsx");
  assert.match(ring, /style=\{\{ width: size, height: size \}\}/);
  assert.match(ring, /<svg width=\{size\} height=\{size\}/);
  const css = read("./styles/discover.css");
  const rule = css.match(/\n\.score-ring \{([^}]*)\}/)[1];
  assert.match(rule, /flex-shrink: 0;/);
  assert.doesNotMatch(rule, /min-width/);
});

test("no '(s)' or fixed plurals next to counts", () => {
  for (const file of [
    "./pages/DashboardPage.jsx",
    "./pages/DiscoverJobsPage.jsx",
    "./pages/ApplicationsPage.jsx",
    "./components/preparation/AnswersSection.jsx",
    "./components/preparation/PrivateQuestionsSection.jsx",
    "./components/interviewPrep/PracticeMode.jsx",
    "./components/profile/ResumeReviewPanel.jsx",
  ]) {
    const source = read(file);
    assert.doesNotMatch(source, /[a-z]\(s\)/, file);
    assert.doesNotMatch(source, /\?\? 0\} jobs to review/, file);
  }

  assert.match(read("./pages/DashboardPage.jsx"), /countLabel\(reviewCount, "job"\)/);
});

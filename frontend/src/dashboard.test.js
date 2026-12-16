// Dashboard data (real values only) and the dashboard widgets.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { afterEach, test } from "node:test";
import { fileURLToPath } from "node:url";

import {
  applicationActivity,
  formatAppliedDate,
  greeting,
  loadDashboardData,
  outcomeSummary,
  primaryMetrics,
  profileCompleteness,
  statusDistribution,
} from "./dashboardData.js";
import { compileComponent, renderToHtml } from "./testing/compileComponent.js";

const here = (path) => fileURLToPath(new URL(path, import.meta.url));
const read = (path) => readFileSync(here(path), "utf8");
const noop = () => {};
const realFetch = globalThis.fetch;

afterEach(() => {
  globalThis.fetch = realFetch;
});

const STATS = {
  applications_submitted: 6,
  awaiting_response: 1,
  not_yet_applied: 2,
  preparing: 1,
  interviews: 2,
  assessments: 1,
  offers: 1,
  rejections: 1,
  withdrawn: 0,
  response_rate: 83.3,
};

// ---------------- data ----------------

test("greeting uses the first name, with a neutral fallback", () => {
  assert.equal(greeting("Alex Example").title, "Welcome back, Alex");
  assert.equal(greeting("").title, "Welcome back");
  assert.equal(greeting(undefined).title, "Welcome back");
  assert.equal(greeting("Alex").subtitle, "Here's what's happening with your job search.");
});

test("the four headline metrics come straight from the stats", () => {
  const metrics = primaryMetrics(STATS, 2);

  assert.deepEqual(metrics.map((m) => [m.label, m.value]), [
    ["Applications Submitted", 6],
    ["Saved Jobs", 2],
    ["Interviews", 2],
    ["Response Rate", "83.3%"],
  ]);
  assert.deepEqual(metrics.map((m) => m.hint), [
    "1 awaiting a response",
    "1 being prepared",
    "2 upcoming",
    "Of 6 submitted applications",
  ]);
  assert.deepEqual(metrics.map((m) => m.page), ["applications", "applications", "interviews", "applications"]);
});

test("with no data the metrics are zero and say so (no invented rate)", () => {
  const metrics = primaryMetrics({}, 0);

  assert.deepEqual(metrics.map((m) => m.value), [0, 0, 0, "—"]);
  assert.deepEqual(metrics.map((m) => m.hint), ["None submitted yet", "Nothing saved yet", "None upcoming", "Shown once you apply"]);
  assert.equal(primaryMetrics({ applications_submitted: 1, awaiting_response: 0 }, 0)[0].hint, "0 awaiting a response");
  assert.equal(primaryMetrics({ not_yet_applied: 3, preparing: 0 }, 0)[1].hint, "Not applied yet");
});

test("assessments, offers, rejections and withdrawals stay visible", () => {
  assert.deepEqual(outcomeSummary(STATS).map((o) => [o.label, o.value]), [
    ["Assessments", 1], ["Offers", 1], ["Rejections", 1], ["Withdrawn", 0],
  ]);
  assert.deepEqual(outcomeSummary(undefined).map((o) => o.value), [0, 0, 0, 0]);
});

test("status distribution keeps lifecycle order and zero counts", () => {
  const { rows, total } = statusDistribution({ Interview: 2, Offer: 1, Saved: 1, Mystery: 9 });

  assert.deepEqual(rows.map((r) => r.status), ["Saved", "Preparing", "Applied", "Assessment", "Interview", "Offer", "Rejected", "Withdrawn"]);
  assert.deepEqual(rows.map((r) => r.count), [1, 0, 0, 0, 2, 1, 0, 0]);
  assert.equal(total, 4);
  assert.equal(statusDistribution(undefined).total, 0);
});

test("activity counts real applied dates per month, filling gaps with 0", () => {
  const today = new Date(2026, 11, 15);
  const apps = [
    { date_applied: "2026-10-15" },
    { date_applied: "2026-11-02" },
    { date_applied: "2026-11-25" },
    { date_applied: "2026-08-01" },
    { date_applied: null },
    { date_applied: "" },
    { date_applied: "2026-02-30" },
    { date_applied: "next week" },
  ];
  const result = applicationActivity(apps, today);

  assert.deepEqual(result.months.map((m) => [m.key, m.count]), [
    ["2026-08", 1], ["2026-09", 0], ["2026-10", 1], ["2026-11", 2], ["2026-12", 0],
  ]);
  assert.equal(result.months[0].fullLabel, "Aug 2026");
  assert.equal(result.dated, 4);
  assert.equal(result.undated, 4);
  assert.equal(result.outsideRange, 0);
});

test("activity: nothing dated means no chart; at most 12 months", () => {
  assert.deepEqual(applicationActivity([{ date_applied: null }], new Date(2026, 11, 15)), { months: [], dated: 0, undated: 1, outsideRange: 0 });
  assert.equal(applicationActivity(undefined).months.length, 0);

  const old = applicationActivity([{ date_applied: "2024-01-10" }, { date_applied: "2026-12-01" }], new Date(2026, 11, 15));
  assert.equal(old.months.length, 12);
  assert.equal(old.months[0].key, "2026-01");
  assert.equal(old.outsideRange, 1, "older dates are reported, not hidden silently");
});

test("applied dates read naturally; other text is kept", () => {
  assert.equal(formatAppliedDate("2026-10-15", "en-US"), "Oct 15, 2026");
  assert.equal(formatAppliedDate("someday", "en-US"), "someday");
  assert.equal(formatAppliedDate(null), "—");
});

test("profile completeness is read from the profile, never guessed", () => {
  assert.deepEqual(profileCompleteness({ completeness: { percent: 93.4, completed: 14, total: 15, missing: ["Location"] } }), {
    percent: 93, completed: 14, total: 15, missing: ["Location"],
  });
  assert.equal(profileCompleteness({ completeness: { percent: 140 } }).percent, 100);
  assert.equal(profileCompleteness(null), null);
  assert.equal(profileCompleteness({}), null);
});

// ---------------- loading ----------------

function fakeFetch(routes) {
  const calls = [];
  globalThis.fetch = async (url, options = {}) => {
    calls.push({ path: new URL(url).pathname, method: options.method || "GET" });
    const route = routes[new URL(url).pathname];
    if (route === "offline") {
      throw new TypeError("Failed to fetch");
    }
    const [status, body] = route || [404, { error: { message: "Not found", code: "not_found" } }];
    return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
  };
  return calls;
}

test("the dashboard only reads: GET /dashboard, /applications, /profile", async () => {
  const calls = fakeFetch({
    "/dashboard": [200, { application_stats: STATS }],
    "/applications": [200, { applications: [{ id: 1, date_applied: "2026-11-02" }] }],
    "/profile": [200, { name: "Alex Example", completeness: { percent: 80 } }],
  });

  const data = await loadDashboardData();

  assert.deepEqual(calls.map((c) => `${c.method} ${c.path}`).sort(), ["GET /applications", "GET /dashboard", "GET /profile"]);
  assert.equal(data.loading, false);
  assert.equal(data.error, "");
  assert.equal(data.applications.length, 1);
  assert.equal(data.profile.name, "Alex Example");
  assert.equal(data.profileMissing, false);
});

test("no profile yet (404) is not an error; other failures stay local", async () => {
  fakeFetch({
    "/dashboard": [200, { application_stats: {} }],
    "/applications": [500, { error: { message: "Something went wrong on the server. Please try again.", code: "internal_error" } }],
  });

  const data = await loadDashboardData();

  assert.ok(data.dashboard);
  assert.equal(data.profileMissing, true);
  assert.equal(data.profileError, "");
  assert.equal(data.applications, null);
  assert.equal(data.applicationsError, "Something went wrong on the server. Please try again.");
});

test("if /dashboard cannot be loaded, a safe message is returned", async () => {
  fakeFetch({ "/dashboard": "offline", "/applications": "offline", "/profile": "offline" });

  const data = await loadDashboardData();

  assert.equal(data.dashboard, null);
  assert.match(data.error, /Cannot reach the AI Job Agent server/);
  assert.equal(data.profileMissing, false);
  assert.match(data.profileError, /Cannot reach/);
});

// ---------------- widgets ----------------

const TopJobs = await compileComponent(here("./components/dashboard/TopJobs.jsx"));
const Upcoming = await compileComponent(here("./components/dashboard/UpcomingInterviews.jsx"));
const Recent = await compileComponent(here("./components/dashboard/RecentApplications.jsx"));
const Completeness = await compileComponent(here("./components/dashboard/ProfileCompletenessWidget.jsx"));
const QuickActions = await compileComponent(here("./components/dashboard/QuickActions.jsx"));
const Skeleton = await compileComponent(here("./components/dashboard/DashboardSkeleton.jsx"));
// Recharts is loaded by Node itself (its CommonJS dependencies cannot be
// bundled into the test module).
const Pipeline = await compileComponent(here("./components/dashboard/PipelineChart.jsx"), {
  recharts: import.meta.resolve("recharts"),
});

test("top jobs: score, status and a labelled button; empty state offers Discover", () => {
  const html = renderToHtml(TopJobs, { jobs: [{ id: 1, title: "Data Intern", company: "Example Co", location: "Remote", match_score: 78, status: "Discovered" }], onViewJob: noop, onDiscover: noop });

  assert.ok(html.includes('aria-label="View analysis: Data Intern at Example Co"'));
  assert.ok(html.includes("78<span class=\"score-pill-unit\">%</span>"));
  assert.ok(html.includes(">Discovered</span>") && html.includes("Example Co · Remote"));

  const empty = renderToHtml(TopJobs, { jobs: [], onViewJob: noop, onDiscover: noop });
  assert.ok(empty.includes("No recommended jobs yet") && empty.includes("Discover jobs"));
  assert.ok(renderToHtml(TopJobs, { jobs: [{ id: 2, title: "T", company: "C", match_score: null, status: "Review" }], onViewJob: noop }).includes("score-pill is-empty"));
});

test("upcoming interviews: date block plus time; unreadable dates kept as text", () => {
  const html = renderToHtml(Upcoming, { interviews: [
    { id: 1, title: "Systems Intern", company: "Demo Networks", interview_date: "12/17/2026 at 10:00 AM" },
    { id: 2, title: "API Intern", company: "Example Cloud", interview_date: "next Tuesday" },
  ], onOpen: noop });

  assert.ok(html.includes('<span class="date-block-day">17</span>'));
  assert.match(html, /Demo Networks · 10:00\s?AM/);
  assert.ok(html.includes("Example Cloud · next Tuesday"));
  assert.ok(html.includes("date-block is-unknown"));
  assert.ok(renderToHtml(Upcoming, { interviews: [], onOpen: noop }).includes("No upcoming interviews"));

  const many = Array.from({ length: 6 }, (_, i) => ({ id: i, title: `T${i}`, company: "C", interview_date: "2026-12-20 10:00:00" }));
  assert.ok(renderToHtml(Upcoming, { interviews: many, onOpen: noop }).includes("+2 more on the Interviews page"));
});

test("recent applications: a real table with headers; not-applied rows say so", () => {
  const html = renderToHtml(Recent, { applications: [
    { id: 1, title: "ML Intern", company: "Example AI", status: "Rejected", match_score: null, date_applied: "2026-10-15" },
    { id: 2, title: "Data Intern", company: "Example Tech", status: "Saved", match_score: 81, date_applied: null },
  ] });

  for (const header of ["Position", "Status", "Match", "Applied"]) {
    assert.ok(html.includes(`>${header}</th>`), header);
  }
  assert.ok(html.includes('data-label="Position"'));
  assert.ok(html.includes(">Not applied yet</td>") && html.includes(">81%</td>") && html.includes(">—</td>"));
  assert.ok(renderToHtml(Recent, { applications: [] }).includes("No applications yet"));
});

test("profile completeness: meter, missing items, upload prompt and errors", () => {
  const html = renderToHtml(Completeness, { completeness: { percent: 60, completed: 9, total: 15, missing: ["Phone", "Location", "GitHub", "Portfolio", "Headline"] }, onOpenProfile: noop });

  assert.ok(html.includes('role="progressbar"') && html.includes('aria-valuenow="60"'));
  assert.ok(html.includes("width:60%") && html.includes("meter tone-fair"));
  assert.ok(html.includes(">Phone</li>") && html.includes(">+1 more</li>") && html.includes("Complete profile"));

  const empty = renderToHtml(Completeness, { missingProfile: true, completeness: { percent: 0, completed: 0, total: 11, missing: ["Full name"] }, onOpenProfile: noop });
  assert.ok(empty.includes("Upload resume") && empty.includes("Complete manually"));
  assert.ok(empty.includes("0 of 11 items") && empty.includes('aria-valuenow="0"'));
  assert.doesNotMatch(empty, /Your profile is complete|0 of 0/);
  // Without criteria: still no success message and no "0 of 0".
  const bare = renderToHtml(Completeness, { missingProfile: true, completeness: null, onOpenProfile: noop });
  assert.ok(bare.includes("Upload resume"));
  assert.doesNotMatch(bare, /Your profile is complete|0 of 0/);
  assert.doesNotMatch(renderToHtml(Completeness, { completeness: { percent: 0, completed: 0, total: 0, missing: [] }, onOpenProfile: noop }), /Your profile is complete/);
  assert.ok(renderToHtml(Completeness, { error: "Cannot reach the server", onOpenProfile: noop }).includes('role="alert"'));
  assert.ok(renderToHtml(Completeness, { completeness: { percent: 100, completed: 15, total: 15, missing: [] }, onOpenProfile: noop }).includes("Your profile is complete."));
});

test("quick actions only open the four working pages", () => {
  const html = renderToHtml(QuickActions, { onNavigate: noop });
  assert.equal(html.split('class="item-row"').length - 1, 4);
  for (const label of ["Discover jobs", "Review applications", "Prepare for interviews", "Update profile &amp; resume"]) {
    assert.ok(html.includes(label), label);
  }
  const source = read("./components/dashboard/QuickActions.jsx");
  assert.doesNotMatch(source, /apiRequest|fetch\(/, "no requests from quick actions");
});

test("the loading skeleton is announced and hidden from screen readers", () => {
  const html = renderToHtml(Skeleton, {});
  assert.ok(html.includes('role="status"') && html.includes('aria-busy="true"'));
  assert.ok(html.includes('<span class="sr-only">Loading dashboard...</span>'));
  assert.ok(!html.includes("Applications Submitted"), "no fake numbers while loading");
});

test("the pipeline chart gives screen readers the same numbers as a table", () => {
  const rows = [{ status: "Saved", count: 2 }, { status: "Offer", count: 0 }];
  const html = renderToHtml(Pipeline, { rows, onOpen: noop });

  assert.ok(html.includes('<div class="chart-frame" aria-hidden="true">'));
  assert.ok(html.includes("<caption>Applications by status</caption>"));
  assert.ok(html.includes('<th scope="row">Saved</th><td>2</td>') && html.includes('<th scope="row">Offer</th><td>0</td>'));
});

test("the page: email check only on click, charts lazy, no invented numbers", () => {
  const page = read("./pages/DashboardPage.jsx");
  const effect = page.slice(page.indexOf("useEffect(() => {"), page.indexOf("const reload"));

  assert.ok(!effect.includes("/emails/process"), "the effect only loads read-only data");
  assert.equal(page.split('"/emails/process"').length - 1, 1);
  assert.match(page, /onClick=\{handleCheckRecruitingEmails\}/);
  assert.match(page, /lazy\(\(\) => import\("\.\.\/components\/dashboard\/PipelineChart"\)\)/);
  assert.match(page, /lazy\(\(\) => import\("\.\.\/components\/dashboard\/ActivityChart"\)\)/);
  assert.doesNotMatch(page, /Math\.random|growth|trend:\s*[+-]?\d/i);
  assert.match(page, /Unable to load dashboard/);
  assert.match(page, /Try Again/);
});

test("chart colors mirror the design tokens", async () => {
  const { CHART } = await import("./components/dashboard/chartTheme.js");
  const tokens = read("./styles/tokens.css").toLowerCase();

  assert.match(tokens, new RegExp(`--color-primary: ${CHART.bar};`));
  assert.match(tokens, new RegExp(`--color-primary-hover: ${CHART.barHover};`));
  assert.match(tokens, new RegExp(`--color-border: ${CHART.grid};`));
  assert.match(tokens, new RegExp(`--color-text-secondary: ${CHART.text};`));
  assert.match(tokens, new RegExp(`--color-text: ${CHART.textStrong};`));
});

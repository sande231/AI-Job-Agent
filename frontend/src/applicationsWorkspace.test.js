// Phase 2C: Applications workspace components, rendered to HTML with
// synthetic data, plus source checks for the safety rules (no automatic
// AI calls, no browser dialogs, nothing private in browser storage).
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

import { compileComponent, renderToHtml } from "./testing/compileComponent.js";

const here = (path) => fileURLToPath(new URL(path, import.meta.url));
const read = (path) => readFileSync(here(path), "utf8");
const noop = () => {};
const NOW = new Date(2026, 11, 15, 10, 0);

const SAVED = { id: 1, title: "Backend Platform Intern", company: "Example Cloud", location: "Baltimore, MD", status: "Saved", match_score: 84, deadline: "2026-12-20", analysis_job_id: 11, notes: "" };
const MANUAL = { id: 2, title: "Platform Support Intern", company: "Demo Networks", location: null, status: "Saved", match_score: null, analysis_job_id: null };
const APPLIED_NO_DATE = { id: 5, title: "Cloud Intern", company: "Northwind Labs", location: "Towson, MD", status: "Applied", match_score: 72, date_applied: null };
const INTERVIEW = { id: 7, title: "Software Engineer Intern", company: "Example Systems", status: "Interview", match_score: 68, date_applied: "2026-11-30", interview_date: "2026-12-18 14:00:00", notes: "Ask about the team" };
const LONG = { id: 9, title: "Machine Learning Engineering Intern - Clinical Decision Support Platform (Summer 2027)", company: "International Consortium for Applied Healthcare Machine Learning Research", status: "Saved", match_score: 91 };

// ---------------------------------------------------------------- summary + toolbar

test("summary: Submitted is a separate, labelled total; stages are toggle buttons", async () => {
  const Summary = await compileComponent(here("components/applications/ApplicationSummary.jsx"));
  const html = renderToHtml(Summary, { applications: [SAVED, MANUAL, APPLIED_NO_DATE, INTERVIEW], filters: { statuses: ["Saved"] }, onSelect: noop });

  assert.match(html, /role="group" aria-label="Filter by stage"/);
  assert.match(html, /is-submitted[^"]*" aria-pressed="false"[^>]*>.*?>2<.*?Submitted.*?all stages/);
  assert.match(html, /is-saved is-active" aria-pressed="true"/);
  assert.match(html, /1 currently Applied \(waiting for a response\)/);
  assert.ok(!html.includes("Older status"), "no older-status item without older statuses");
});

test("toolbar: search, filters, sort presets, view switch, review count, add", async () => {
  const Toolbar = await compileComponent(here("components/applications/ApplicationsToolbar.jsx"));
  const props = {
    filters: { query: "", statuses: ["Offer"], submitted: false, match: "70", appliedFrom: "", appliedTo: "", deadline: "any", interview: "any", missingDate: false, needsReview: false },
    onFiltersChange: noop, sort: { key: "match", dir: "desc" }, onSortChange: noop, view: "table", onViewChange: noop,
    onOpenFilters: noop, filtersOpen: false, onReview: noop, reviewCount: 4, onAdd: noop, shown: 3, total: 15,
  };
  const html = renderToHtml(Toolbar, props);

  assert.match(html, /placeholder="Search applications"/);
  assert.match(html, /<option value="match" selected="">Highest match<\/option>/);
  assert.match(html, /role="radiogroup" aria-label="View"/);
  assert.match(html, /role="radio" aria-checked="true" tabindex="0"[^>]*>.*?Table/);
  assert.match(html, /class="filters-count">2</);
  assert.match(html, /class="review-count">4</);
  assert.match(html, /3 of 15 applications/);
  assert.match(html, />Offer<svg/);
  assert.match(html, /70%\+ match/);

  const custom = renderToHtml(Toolbar, { ...props, sort: { key: "title", dir: "asc" } });
  assert.match(custom, /<option value="custom" selected="">Column sort<\/option>/);
});

// ---------------------------------------------------------------- table + cards

test("table: sortable headers, one row per application, empty values shown honestly", async () => {
  const Table = await compileComponent(here("components/applications/ApplicationTable.jsx"));
  const html = renderToHtml(Table, {
    applications: [SAVED, MANUAL, APPLIED_NO_DATE, INTERVIEW],
    sort: { key: "applied", dir: "desc" }, onSort: noop, now: NOW, isPending: (id) => id === 5, selectedId: 7,
    onOpen: noop, onMove: noop, onDelete: noop,
  });

  assert.equal((html.match(/<tr class="app-row/g) || []).length, 4);
  assert.match(html, /aria-sort="descending"><button type="button" class="sort-header is-active">Applied/);
  assert.match(html, /aria-sort="none"><button type="button" class="sort-header">Company/);
  // No score: a dash with an accessible "Not analyzed", never a ring or 0%.
  assert.match(html, /class="match-pill is-empty"[^>]*>—<span class="sr-only">Not analyzed<\/span>/);
  assert.ok(!html.includes("score-ring"));
  assert.ok(!html.includes(">0%<"));
  // Submitted without a date: "Missing"; not applied: a dash.
  assert.match(html, /col-applied"><span class="text-warning"[^>]*>Missing<\/span>/);
  assert.match(html, /app-row is-busy" aria-busy="true"/);
  assert.match(html, /app-row is-selected"/);
  assert.match(html, /<th scope="row" class="col-title"><button type="button" class="app-row-open" title="Software Engineer Intern - Example Systems">/);
  assert.match(html, /Prepare for interview/);
  assert.match(html, /aria-haspopup="menu" aria-expanded="false"/);
});

test("cards: long titles keep a tooltip; key date and next action come from stored data", async () => {
  const Card = await compileComponent(here("components/applications/ApplicationCard.jsx"));
  const long = renderToHtml(Card, { application: LONG, now: NOW, onOpen: noop, onMove: noop, onDelete: noop });
  assert.ok(long.includes(`title="${LONG.title} - ${LONG.company}"`));
  assert.match(long, /Prepare application/);
  assert.ok(!long.includes("Due"), "no deadline invented");

  const interview = renderToHtml(Card, { application: INTERVIEW, now: NOW, onOpen: noop, onMove: noop, onDelete: noop });
  assert.match(interview, /Interview Fri, Dec 18, 2:00/);
  assert.match(interview, /Prepare for interview<\/span><\/button>/, "date not repeated in the next action");

  const missing = renderToHtml(Card, { application: APPLIED_NO_DATE, now: NOW, onOpen: noop, onMove: noop, onDelete: noop });
  assert.match(missing, /Applied date not recorded/);
  assert.match(missing, /Add the date you applied/);
});

test("board: lifecycle columns with icon, label and count; cards draggable unless saving", async () => {
  const Board = await compileComponent(here("components/applications/ApplicationBoard.jsx"));
  const legacy = { id: 14, title: "Legacy Tracker Intern", company: "Old Records Inc", status: "Pending Review", match_score: 55 };
  const html = renderToHtml(Board, {
    applications: [SAVED, MANUAL, APPLIED_NO_DATE, INTERVIEW, legacy], now: NOW, isPending: (id) => id === 7, selectedId: null,
    onOpen: noop, onMove: noop, onDelete: noop,
  });

  const columns = [...html.matchAll(/data-status="([^"]+)"/g)].map((match) => match[1]);
  assert.deepEqual(columns, ["Saved", "Preparing", "Applied", "Assessment", "Interview", "Offer", "Rejected", "Withdrawn", "Older status"]);
  assert.match(html, /<\/svg>Saved<\/h3><span class="board-column-count" aria-label="2 applications">2<\/span>/);
  assert.equal((html.match(/No applications/g) || []).length, 5, "empty columns (Preparing, Assessment, Offer, Rejected, Withdrawn) say so");
  assert.equal((html.match(/draggable="true"/g) || []).length, 4);
  assert.match(html, /app-card is-board is-busy" aria-busy="true" draggable="false"/);
  // Status badges only where the column does not already say it.
  assert.equal((html.match(/class="status-badge /g) || []).length, 1);
  assert.match(html, /use the card&#x27;s actions menu and choose Move to/);
});

// ---------------------------------------------------------------- dialogs

test("Mark as Applied: says nothing is sent, today by default, no future dates", async () => {
  const Dialog = await compileComponent(here("components/applications/MarkAppliedDialog.jsx"));
  const html = renderToHtml(Dialog, { application: SAVED, busy: false, error: "", onConfirm: noop, onCancel: noop });
  const today = new Date().toLocaleDateString("en-CA");

  assert.match(html, /role="alertdialog" aria-modal="true"/);
  assert.match(html, /Nothing is sent from this app/);
  assert.ok(html.includes(`max="${today}"`) && html.includes(`value="${today}"`) && html.includes('min="2000-01-01"'));
  // Cancel is the default focus; confirm is the primary button.
  assert.match(html, /data-autofocus="true">Cancel<\/button><button type="button" class="btn btn-primary btn-md">Mark as Applied/);
});

test("confirmation: destructive tone, busy state and inline errors", async () => {
  const Confirm = await compileComponent(here("components/ui/ConfirmDialog.jsx"));
  const html = renderToHtml(Confirm, { open: true, tone: "danger", title: "Delete this application?", message: "Cannot be undone.", confirmLabel: "Delete application", busy: true, error: "Server said no", onConfirm: noop, onCancel: noop });

  assert.match(html, /confirm-dialog tone-danger/);
  assert.match(html, /role="alert">.*Server said no/);
  assert.match(html, /disabled="">Saving...<\/button>/);
  assert.equal(renderToHtml(Confirm, { open: false, onConfirm: noop, onCancel: noop }), "");
});

// ---------------------------------------------------------------- drawer

const drawerProps = (application, extra = {}) => ({
  application, now: NOW, phone: false, busy: false, onClose: noop, onRequestMove: noop, onRequestMarkApplied: noop,
  onRequestDelete: noop, onMarkPreparing: noop, onSaveNotes: noop, onCorrectDate: noop, onScheduleInterview: noop,
  onGenerateMaterials: noop, onViewAnalysis: noop, onOpenReview: noop, onNavigate: noop, ...extra,
});

test("drawer, not applied: overview, status, analysis, preparation, interview locked, notes, materials, delete apart", async () => {
  const Drawer = await compileComponent(here("components/applications/ApplicationDetailsDrawer.jsx"));
  const html = renderToHtml(Drawer, drawerProps(SAVED));

  // Phase 3F: "Job match" (until then "AI analysis"; the local match comes first).
  for (const title of ["Overview", "Status and dates", "Job match", "Preparation", "Interview", "Notes", "Application materials", "More actions"]) {
    assert.ok(html.includes(`</svg>${title}</h3>`), title);
  }
  assert.match(html, /role="dialog" aria-modal="true"/);
  assert.match(html, /Close details/);
  assert.match(html, /Mark as Applied/);
  assert.match(html, /<option value="Interview" disabled="">Interview - mark as applied first<\/option>/);
  assert.match(html, /Mark the job as applied before scheduling an interview/);
  assert.ok(!html.includes("data-interview-input"));
  // Phase 2D.4: preparation happens in the workspace, not inside the drawer.
  assert.match(html, /are in the preparation workspace/);
  assert.ok(!html.includes("form-assistance"));
  assert.ok(!html.includes("Prepare Application"));
  assert.match(html, /<span class="credit-badge">Uses AI credits<\/span>/);
  assert.match(html, /there is no status history/);
  assert.match(html, /class="danger-zone"/);
  // The linked analysis loads by GET (skeleton until then) - never the AI.
  assert.match(html, /Loading the saved analysis/);
});

test("drawer, applied without a date: correct-date field, interview form, no preparation", async () => {
  const Drawer = await compileComponent(here("components/applications/ApplicationDetailsDrawer.jsx"));
  const html = renderToHtml(Drawer, drawerProps(APPLIED_NO_DATE, { reviewItem: { issues: [{ code: "missing_applied_date", message: "No applied date.", suggestion: "Add it." }] } }));

  assert.ok(!html.includes("Prepare Application"));
  assert.match(html, /data-applied-date/);
  assert.match(html, /No applied date is recorded/);
  assert.match(html, /data-interview-input/);
  assert.match(html, /Saving an interview also sets the status to Interview/);
  assert.match(html, /Review statuses flagged this record/);
  assert.match(html, /A 72% match score is stored with this application, but it is not linked to a saved analysis/);
  assert.ok(!html.includes("Open full analysis"));
});

test("drawer on phones: full-screen with Back; long sections fold", async () => {
  const Drawer = await compileComponent(here("components/applications/ApplicationDetailsDrawer.jsx"));
  const html = renderToHtml(Drawer, drawerProps(INTERVIEW, { phone: true }));

  assert.match(html, /Back to applications/);
  assert.ok(!html.includes("Close details"));
  assert.equal((html.match(/class="jd-section-toggle" aria-expanded="false"/g) || []).length, 3);
  assert.match(html, /Scheduled: Fri, Dec 18, 2:00/);
  assert.match(html, /Interview prep on the Interviews page/);
});

test("drawer opened from 'Add follow-up note' starts editing the notes", async () => {
  const Drawer = await compileComponent(here("components/applications/ApplicationDetailsDrawer.jsx"));
  const html = renderToHtml(Drawer, drawerProps(INTERVIEW, { initialAction: "notes" }));
  assert.match(html, /<textarea[^>]*data-notes-input="true"[^>]*>Ask about the team<\/textarea>/);
  assert.match(html, /No changes/);
});

test("notes: unsaved indicator, Save only when changed, inline error", async () => {
  const Notes = await compileComponent(here("components/applications/ApplicationNotes.jsx"));
  const editing = renderToHtml(Notes, { application: INTERVIEW, draft: "Ask about the team and the stack", onDraftChange: noop, onSave: noop, saving: false, error: "Server down", saved: false });
  assert.match(editing, /app-notes-state is-dirty">Unsaved changes/);
  assert.match(editing, /btn-primary btn-sm">Save notes/);
  assert.match(editing, /role="alert">.*Notes were not saved: Server down/);

  const same = renderToHtml(Notes, { application: INTERVIEW, draft: "Ask about the team", onDraftChange: noop, onSave: noop, saving: false, error: "", saved: false });
  assert.match(same, /disabled="">Save notes/);

  const viewing = renderToHtml(Notes, { application: INTERVIEW, draft: null, onDraftChange: noop, onSave: noop, saving: false, error: "", saved: true });
  assert.match(viewing, /role="status">.*Notes saved\./);
  assert.match(viewing, /Edit notes/);
});

// ---------------------------------------------------------------- states

test("page: loading skeleton first; filters panel and dialogs closed", async () => {
  const Page = await compileComponent(here("pages/ApplicationsPage.jsx"));
  const html = renderToHtml(Page, { onViewAnalysis: noop, onNavigate: noop });
  assert.match(html, /role="status" aria-busy="true"><span class="sr-only">Loading applications...<\/span>/);
  assert.match(html, /<h1 class="sr-only">Applications<\/h1>/);
  assert.ok(!html.includes("filter-drawer"));
  assert.ok(!html.includes("confirm-dialog"));
  assert.ok(!html.includes("Refresh"), "the shared header has Refresh");
});

// ---------------------------------------------------------------- safety (source)

const files = [
  "pages/ApplicationsPage.jsx",
  "useApplications.js",
  "components/applications/ApplicationDetailsDrawer.jsx",
  "components/applications/ApplicationStatusMenu.jsx",
  "components/applications/ApplicationTable.jsx",
  "components/applications/ApplicationTableRow.jsx",
  "components/applications/ApplicationCard.jsx",
  "components/applications/ApplicationsToolbar.jsx",
  "components/applications/ApplicationFilters.jsx",
  "components/applications/AddApplicationDialog.jsx",
  "components/applications/MarkAppliedDialog.jsx",
  "components/applications/StatusReviewPanel.jsx",
  "components/applications/ApplicationAnalysis.jsx",
];

test("no browser alert/confirm dialogs and no browser storage in the workspace", () => {
  for (const file of files) {
    const source = read(`./${file}`);
    assert.doesNotMatch(source, /\balert\(|window\.confirm|window\.prompt/, file);
    assert.doesNotMatch(source, /localStorage|sessionStorage|indexedDB|document\.cookie/, file);
  }
  // View, sort and filter choices are kept (via localPrefs); the search
  // text never is (filterPrefsToStore drops it).
  const page = read("./pages/ApplicationsPage.jsx");
  assert.equal((page.match(/writePref\(/g) || []).length, 2);
  assert.match(page, /writePref\(FILTERS_KEY, filterPrefsToStore\(next\)\);/);
  assert.match(page, /const next = \{ \.\.\.current, \.\.\.patch \};\n      writePref\(PREFS_KEY, next\);/);
  assert.match(page, /savePrefs\(\{ view: id \}\)/);
  assert.match(page, /savePrefs\(\{ sort \}\)/);
});

test("the AI is reachable only from the materials button", () => {
  const hook = read("./useApplications.js");
  assert.equal((hook.match(/generate-materials/g) || []).length, 1);
  assert.match(hook, /generate-materials\?confirm=true/);
  assert.doesNotMatch(hook, /interview-prep|form-assistance|reanalyze|\/emails/);

  // Effects only read the list and the status review.
  const effectStart = hook.indexOf("useEffect(() => {");
  const effect = hook.slice(effectStart, hook.indexOf("}, []);", effectStart));
  assert.match(effect, /apiRequest\("\/applications"\)/);
  assert.match(effect, /apiRequest\("\/applications\/status-review"\)/);
  assert.doesNotMatch(effect, /method|generate|POST|PUT/);

  const drawer = read("./components/applications/ApplicationDetailsDrawer.jsx");
  assert.equal((drawer.match(/onGenerateMaterials\(/g) || []).length, 1);
  // Phase 3G: the button opens a confirmation; only its Send button calls the AI.
  assert.match(drawer, /const generateMaterials = async \(consent\) => \{\n    setMaterialsConfirm\(false\);\n    setMaterialsState/);
  assert.match(drawer, /onClick=\{\(\) => setMaterialsConfirm\(true\)\}/);
  assert.doesNotMatch(drawer, /onClick=\{generateMaterials\}/);
  // Phase 3G.1: the shared dialog shows the server's preview (credits, one request, no retry) and passes its consent key.
  assert.match(drawer, /<AiConfirmDialog\s+open=\{materialsConfirm\}[\s\S]*?preview=\{\{ feature: AI_FEATURES\.MATERIALS, application_id: application\.id \}\}[\s\S]*?onConfirm=\{generateMaterials\}/);
  assert.match(drawer, /onGenerateMaterials\(application, consent\)/);
  for (const effectBody of drawer.split("useEffect(").slice(1)) {
    assert.doesNotMatch(effectBody.slice(0, effectBody.indexOf("}, [")), /onGenerate|onSave|onSchedule|onRequest|onMark|onCorrect/);
  }
  // The analysis section only reads (useSavedJob GET) and never reanalyzes.
  const analysis = read("./components/applications/ApplicationAnalysis.jsx");
  assert.doesNotMatch(analysis, /reanalyze\.run|\.run\(/);
});

test("changes: one request per application at a time, rollback on failure, backend decides", () => {
  const hook = read("./useApplications.js");
  const run = hook.slice(hook.indexOf("const run = useCallback"), hook.indexOf("const name = "));
  // Duplicate requests are refused before anything is sent.
  assert.ok(run.indexOf("if (pendingRef.current.has(id))") < run.indexOf("await request()"));
  // A failure puts the original record back.
  assert.match(run, /item\.id === id \? application : item/);
  // After a change the list is read again from the server.
  assert.ok(run.indexOf("await refresh()") > run.indexOf("await request()"));
  // Mark as Applied uses its own endpoint with the chosen date; nothing else marks Applied.
  assert.match(hook, /\/mark-applied`, \{ method: "POST", body: \{ date_applied: dateApplied \} \}/);
  assert.match(hook, /status: "Saved",\n          date_applied: null,/);

  const page = read("./pages/ApplicationsPage.jsx");
  const move = page.slice(page.indexOf("const requestMove"), page.indexOf("const requestMarkApplied"));
  assert.ok(move.indexOf('plan.type === "blocked"') < move.indexOf("data.changeStatus"));
  assert.ok(move.indexOf('plan.type === "mark-applied"') < move.indexOf("data.changeStatus"));
  assert.ok(move.indexOf('plan.type === "confirm"') < move.indexOf("data.changeStatus"));
  assert.match(move, /if \(data\.isPending\(application\.id\)\)/);
});

test("stacked dialogs: only the top one handles Escape and Tab", () => {
  const source = read("./useDialogFocus.js");
  assert.match(source, /if \(!isTopDialog\(panel\)\) \{\n        return;\n      \}/);
  assert.match(source, /if \(openDialogs\.length === 0\) \{\n        document\.body\.classList\.remove\("drawer-open"\);/);
});

// ---------------------------------------------------------------- dashboard links

test("Dashboard cards and the pipeline chart open matching application filters", async () => {
  const { primaryMetrics } = await import("./dashboardData.js");
  const { filtersForLink } = await import("./applications.js");
  const metrics = Object.fromEntries(primaryMetrics({ applications_submitted: 3, not_yet_applied: 2 }, 0).map((metric) => [metric.key, metric]));

  assert.equal(metrics.submitted.link, "submitted");
  assert.equal(filtersForLink(metrics.submitted.link).submitted, true);
  assert.deepEqual(filtersForLink(metrics.saved.link).statuses, ["Saved", "Preparing"]);
  assert.equal(metrics.interviews.page, "interviews", "Interviews keeps its own page (not redesigned yet)");

  const dashboard = read("./pages/DashboardPage.jsx");
  assert.match(dashboard, /onNavigate\(metric\.page, \{ link: metric\.link \}\)/);
  assert.match(dashboard, /onNavigate\("applications", \{ link: entry\?\.status/);

  const app = read("./App.jsx");
  assert.match(app, /const navigate = \(page, \{ link = null \} = \{\}\) => \{\n    if \(page !== activePage && !confirmLeave\(\)\) \{/);
  assert.match(app, /setApplicationsLink\(page === "applications" \? link : null\);/);
  assert.match(app, /link=\{applicationsLink\}/);
  // A link replaces the remembered filters; without one they return.
  const page = read("./pages/ApplicationsPage.jsx");
  assert.match(page, /if \(linked\) return remember\("applications:filters", linked\);/);
  assert.match(page, /const stored = readPref\(FILTERS_KEY, sanitizeFilterPrefs, DEFAULT_FILTERS\);\n    return recall\("applications:filters", stored\);/);
});

test("phones: screen-reader hints stay inside the scrolling summary chips (no page-wide overflow)", () => {
  const css = read("./styles/applications.css");
  assert.match(css, /\.app-summary-item \{\n  position: relative;/);
  assert.match(css, /\.app-table \.match-pill,\n\.app-card \.match-pill \{\n  position: relative;/);
});

// ---------------------------------------------------------------- Phase 2D.0 polish

test("summary explains what Submitted counts, by stage, without double counting", async () => {
  const Summary = await compileComponent(here("components/applications/ApplicationSummary.jsx"));
  const closed = renderToHtml(Summary, { applications: [SAVED, MANUAL, APPLIED_NO_DATE, INTERVIEW], filters: { statuses: [] }, onSelect: noop });
  assert.match(closed, /aria-expanded="false"[^>]*>.*?How is Submitted counted\?/);
  assert.match(closed, /class="app-summary-explainer" hidden="">/);
  assert.match(closed, /Submitted \(2\)<\/strong> counts every application you have sent, once, under the stage it is in now: <span>Applied 1<\/span><span> · Interview 1<\/span>/);
  assert.match(closed, /not extra ones\. Saved and Preparing are not included/);

  const active = renderToHtml(Summary, { applications: [SAVED, APPLIED_NO_DATE], filters: { statuses: [], submitted: true }, onSelect: noop });
  assert.doesNotMatch(active, /How is Submitted counted/, "no toggle while the explanation is shown anyway");
  assert.match(active, /class="app-summary-explainer">/);
});

test("drawer: Mark as Applied only once (not repeated in Next); analysis folds into sections", async () => {
  const drawer = read("./components/applications/ApplicationDetailsDrawer.jsx");
  assert.match(drawer, /exclude=\{\["mark-applied"\]\}/);
  const analysis = read("./components/applications/ApplicationAnalysis.jsx");
  // Phase 3B: the compact ring also takes the state label (no score shown
  // for "Not enough information" / "Needs review").
  assert.match(analysis, /<MatchScoreRing score=\{item\.score\} category=\{[^}]*\} size=\{56\} stroke=\{6\} \/>/);
  for (const title of ["Score breakdown", "Skills", "AI insights"]) {
    assert.match(analysis, new RegExp(`<Disclosure\\s+title="${title}"`));
  }
  const Disclosure = await compileComponent(here("components/ui/Disclosure.jsx"));
  const html = renderToHtml(Disclosure, { title: "Skills", summary: "3 matching · 1 missing" }, "inside");
  assert.match(html, /<button type="button" class="disclosure-toggle" aria-expanded="false" aria-controls="([^"]+)">.*<\/button><\/h4><div id="\1" class="disclosure-body" hidden="">inside<\/div>/);
});

test("board: a column strip with Previous / Next shows the board continues sideways", async () => {
  const Board = await compileComponent(here("components/applications/ApplicationBoard.jsx"));
  const html = renderToHtml(Board, { applications: [SAVED, MANUAL, INTERVIEW], now: NOW, isPending: () => false, selectedId: null, onOpen: noop, onMove: noop, onDelete: noop });
  assert.match(html, /<nav class="board-nav" aria-label="Board columns">/);
  assert.match(html, /aria-label="Previous column"[^>]*disabled=""|disabled=""[^>]*aria-label="Previous column"/);
  assert.match(html, /class="board-nav-chip[^"]*"[^>]*>Saved<span class="board-nav-count">2<\/span>/);
  assert.equal((html.match(/class="board-nav-chip/g) || []).length, 8);
  assert.match(html, /class="app-board-wrap more-right"/);
});

// Phase 2D.5: document library, plain-text export and final review.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

import { documentFileName, downloadText, plainText, safeFileName } from "./documentExport.js";
import { finalReviewIssues } from "./preparation.js";
import { compileComponent, renderToHtml } from "./testing/compileComponent.js";

const here = (path) => fileURLToPath(new URL(path, import.meta.url));
const code = (path) => readFileSync(here(path), "utf8").replace(/\/\*[\s\S]*?\*\//g, "").replace(/(^|[^:])\/\/.*$/gm, "$1");
const noop = () => {};

const APP = { id: 3, title: "Data Pipeline Intern", company: "Sample Health / Data", status: "Preparing", deadline: "2026-12-18", description: "x".repeat(600), job_url: "https://example.org/job", match_score: 92 };
const LETTER = { id: 1, doc_type: "cover_letter", slot: "", title: "Cover letter", review_state: "draft", current_version: 3, revision: 4, version_count: 3, updated_at: "2026-12-16T10:00:00+00:00", current: { version: 3, content: "Dear team,\nHello.", source: "user", outdated_reasons: ["profile"] } };
const ANSWER = { id: 2, doc_type: "answer", slot: "why_this_role", title: "Why do you want this position?", review_state: "reviewed", current_version: 1, revision: 1, version_count: 1, updated_at: "2026-12-16T10:00:00+00:00", current: { version: 1, content: "Because.", source: "user", outdated_reasons: [] } };
const ITEMS = [
  { id: "resume_reviewed", label: "Resume reviewed", optional: false },
  { id: "cover_letter", label: "Cover letter prepared", optional: true },
  { id: "final_review", label: "Final application review completed", optional: false },
];
const materials = (documents, extra = {}) => ({ status: "ready", documents, editable: true, reload: noop, update: noop, restore: noop, remove: noop, getDocument: noop, ...extra });

test("file names are safe and say what the file is", () => {
  assert.equal(documentFileName(LETTER, APP), "sample-health-data-data-pipeline-intern-cover_letter-v3.txt".replace("cover_letter", "cover-letter"));
  assert.equal(documentFileName(ANSWER, APP, "docx"), "sample-health-data-data-pipeline-intern-why-this-role-v1.docx");
  assert.equal(safeFileName(["../../etc", "passwd"], "txt"), "etc-passwd.txt");
  assert.equal(safeFileName([], "txt"), "document.txt");
  assert.equal(plainText("a\nb\n\n"), "a\r\nb\r\n");
});

test("download creates a local file (no request) and cleans up", () => {
  const made = [];
  const fakeDoc = { body: { appendChild: (el) => made.push(el) }, createElement: () => ({ click() { this.clicked = true; }, remove() { this.removed = true; }, style: {} }) };
  const urls = [];
  const fakeUrl = { createObjectURL: (blob) => { urls.push(blob); return "blob:local"; }, revokeObjectURL: noop };
  downloadText("letter.txt", "Hi", fakeDoc, fakeUrl);
  assert.equal(made[0].download, "letter.txt");
  assert.equal(made[0].href, "blob:local");
  assert.equal(made[0].clicked, true);
  assert.equal(made[0].removed, true);
  assert.equal(urls[0].type, "text/plain;charset=utf-8");
  assert.doesNotMatch(code("documentExport.js"), /fetch|apiRequest|XMLHttpRequest|private/i);
});

test("final review lists only real, outstanding facts", () => {
  const now = new Date(2026, 11, 16);
  const issues = finalReviewIssues({ application: APP, checklistItems: ITEMS, checklistValues: { resume_reviewed: "done", cover_letter: "not_applicable" }, documents: [LETTER, ANSWER], missing: ["LinkedIn"], answerWarnings: 1, unsaved: true, now });
  const kinds = issues.map((issue) => issue.kind);
  assert.deepEqual(kinds, ["unsaved", "checklist", "missing", "drafts", "outdated", "answer-warnings"]);
  assert.match(issues[1].text, /Final application review completed/);
  assert.doesNotMatch(issues[1].text, /Cover letter prepared/, "not-applicable items are not outstanding");
  assert.match(issues[3].text, /1 saved document is still marked as a draft: Cover letter/);

  const clean = finalReviewIssues({ application: APP, checklistItems: ITEMS, checklistValues: { resume_reviewed: "done", cover_letter: "done", final_review: "done" }, documents: [ANSWER], missing: [], now });
  assert.deepEqual(clean, []);
  const late = finalReviewIssues({ application: { ...APP, deadline: "2026-12-01", description: "short" }, checklistItems: [], checklistValues: {}, documents: [], missing: [], now });
  assert.deepEqual(late.map((issue) => issue.kind), ["description", "deadline"]);
});

test("document library: metadata, statuses, outdated warning, private answers never listed", async () => {
  const Section = await compileComponent(here("components/preparation/DocumentsSection.jsx"));
  const html = renderToHtml(Section, { application: APP, materials: materials([ANSWER, LETTER]), editable: true, onOpenSection: noop });
  assert.ok(html.indexOf("Cover letter") < html.indexOf("Why do you want this position?"), "cover letter first");
  assert.match(html, /Version 3 of 3/);
  // Phase 4D: the update time (2026-12-16T10:00:00+00:00) is shown in the
  // reader's zone, so its day is that zone's day. The test expected the UTC
  // day everywhere and failed in Pago Pago (Dec 15) and Kiritimati (Dec 17);
  // the page was right. Each zone's expected text is written out here.
  const UPDATED = {
    UTC: /Updated Dec 16, 2026, 10:00\sAM/,
    "America/New_York": /Updated Dec 16, 2026, 5:00\sAM/,
    "America/Los_Angeles": /Updated Dec 16, 2026, 2:00\sAM/,
    "Asia/Kathmandu": /Updated Dec 16, 2026, 3:45\sPM/,
    "Pacific/Pago_Pago": /Updated Dec 15, 2026, 11:00\sPM/,
    "Pacific/Kiritimati": /Updated Dec 17, 2026, 12:00\sAM/,
  };
  const zone = process.env.TZ;
  try {
    for (const [name, expected] of Object.entries(UPDATED)) {
      process.env.TZ = name;
      const shown = renderToHtml(Section, { application: APP, materials: materials([ANSWER, LETTER]), editable: true, onOpenSection: noop });
      assert.match(shown, expected, name);
    }
  } finally {
    if (zone === undefined) delete process.env.TZ;
    else process.env.TZ = zone;
  }
  assert.match(html, />Draft</);
  assert.match(html, />Reviewed</);
  assert.match(html, /May need review/);
  assert.match(html, /aria-expanded="false"/);
  assert.match(html, /Private answers are never documents/);
  const empty = renderToHtml(Section, { application: APP, materials: materials([]), editable: true, onOpenSection: noop });
  assert.match(empty, /No documents saved yet/);
  const failed = renderToHtml(Section, { application: APP, materials: materials([], { status: "error", error: "Offline" }), editable: true, onOpenSection: noop });
  assert.match(failed, /Saved documents could not be loaded: Offline/);
});

test("deleting needs a confirmation and passes confirm=true; editing saves a new version", () => {
  const section = code("components/preparation/DocumentsSection.jsx");
  assert.match(section, /onClick=\{\(\) => setDialog\("delete"\)\}/);
  assert.match(section, /confirmLabel="Delete document"/);
  assert.equal((section.match(/materials\.remove\(/g) || []).length, 1);
  assert.match(code("useMaterials.js"), /\$\{base\}\/\$\{documentId\}\?confirm=true`, \{ method: "DELETE" \}/);
  assert.match(section, /materials\.update\(doc\.id, \{ expected_revision: editing\.revision, content: editing\.text, new_version: true \}\)/);
});

test("final review: facts, tasks, documents, outstanding items, posting link, Mark as Applied", async () => {
  const Section = await compileComponent(here("components/preparation/FinalReviewSection.jsx"));
  const checklist = { status: "ready", items: ITEMS, values: { resume_reviewed: "done" }, saving: null, setItem: noop };
  const props = { application: APP, checklist, materials: materials([LETTER]), missing: [], answerWarnings: 0, unsaved: false, analysisJob: null, onOpenSection: noop, onMarkApplied: noop, now: new Date(2026, 11, 16) };
  const html = renderToHtml(Section, props);
  for (const text of ["Data Pipeline Intern", "92%", "Dec 18, 2026", "1 of 3 done (33%)", "Reviewed tasks", "Saved documents", "Still to check", "Open the original posting", "Mark as Applied...", "Mark final review as done", "Nothing is submitted from this app"]) {
    assert.ok(html.includes(text), text);
  }
  const blocked = renderToHtml(Section, { ...props, unsaved: true });
  assert.match(blocked, /disabled=""[^>]*>(?:(?!<\/button>).)*Mark as Applied\.\.\./s);
  assert.match(blocked, /Save or discard your unsaved changes first/);

  const done = renderToHtml(Section, { ...props, application: { ...APP, status: "Applied", date_applied: "2026-12-10" } });
  assert.doesNotMatch(done, /Mark as Applied\.\.\.|Mark final review as done/);
  assert.match(done, /Applied on Dec 10, 2026/);
});

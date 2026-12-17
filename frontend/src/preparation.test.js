// Phase 2D: Application Preparation workspace.
import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

import {
  PREP_SECTIONS,
  canPrepare,
  checklistProgress,
  sectionMarks,
  withItemState,
  descriptionNotice,
  mentionedSkills,
  missingPersonal,
  personalRows,
  relevantItems,
  sectionIndex,
  sectionsFor,
} from "./preparation.js";
import { clearPrepMemory, readPrepMemory, writePrepMemory } from "./prepMemory.js";
import { compileComponent, compileModule, renderToHtml } from "./testing/compileComponent.js";

const here = (path) => fileURLToPath(new URL(path, import.meta.url));
const read = (path) => readFileSync(here(path), "utf8");
// Source without comments (comments may name what the code avoids).
const code = (path) => read(path).replace(/\/\*[\s\S]*?\*\//g, "").replace(/(^|[^:])\/\/.*$/gm, "$1");
const noop = () => {};

const SAVED = { id: 1, title: "Backend Platform Intern", company: "Example Cloud", status: "Saved", match_score: 84, deadline: "2026-12-20", description: "x".repeat(600), job_url: "https://example.org/job", analysis_job_id: 11 };
const APPLIED = { ...SAVED, id: 2, status: "Applied", date_applied: "2026-12-01" };
const PROFILE = { name: "Alex Example", email: "alex@example.org", phone: "(555) 010-0199", location: null, education: "B.S. Computer Science", experience: ["Experience: Teaching assistant"], projects: ["Projects: Job tracker built with Python and SQL", "Projects: Portfolio site"] };

test("only Saved and Preparing applications can be prepared; others open read-only", () => {
  assert.equal(canPrepare(SAVED), true);
  assert.equal(canPrepare({ status: "Preparing" }), true);
  for (const status of ["Applied", "Assessment", "Interview", "Offer", "Rejected", "Withdrawn", "Pending Review", undefined]) {
    assert.equal(canPrepare({ status }), false, status);
  }
  assert.deepEqual(sectionsFor(SAVED).map((s) => s.id), PREP_SECTIONS.map((s) => s.id));
  assert.deepEqual(sectionsFor(APPLIED).map((s) => s.id), PREP_SECTIONS.filter((s) => !s.editableOnly).map((s) => s.id));
  assert.equal(sectionsFor(APPLIED).some((s) => s.id === "personal"), false, "no personal-information editing after submitting");
  assert.equal(sectionIndex(sectionsFor(APPLIED), "personal"), 0, "an unavailable section falls back to Overview");
});

test("personal rows: profile, edited-for-this-application or missing; nothing guessed", () => {
  const rows = personalRows(PROFILE, { phone: "(555) 010-0000", email: "alex@example.org" });
  const by = Object.fromEntries(rows.map((row) => [row.key, row]));
  assert.equal(by.name.source, "profile");
  assert.equal(by.phone.source, "edited");
  assert.equal(by.phone.value, "(555) 010-0000");
  assert.equal(by.phone.profileValue, "(555) 010-0199");
  assert.equal(by.email.source, "profile", "an 'edit' equal to the profile is not an edit");
  assert.equal(by.location.source, "missing");
  assert.equal(by.location.value, "");
  assert.deepEqual(missingPersonal(rows), ["Location", "LinkedIn", "GitHub", "Portfolio", "Expected graduation"]);
  assert.equal(personalRows(null).every((row) => row.source === "missing"), true, "no profile: everything missing, nothing invented");
  assert.equal(personalRows(PROFILE, { name: "  " }).find((row) => row.key === "name").source, "missing", "clearing a value for this application");
});

test("relevant experience and projects: only skills actually written there", () => {
  assert.deepEqual(mentionedSkills("Built a REST API in Python with SQL", ["Python", "SQL", "Java", "C++"]), ["Python", "SQL"]);
  assert.deepEqual(mentionedSkills("JavaScript only", ["Java"]), [], "whole words: Java is not JavaScript");
  assert.deepEqual(mentionedSkills("Wrote C++ and C# tools", ["C++", "C#"]), ["C++", "C#"]);
  const items = relevantItems(PROFILE.projects, ["SQL"]);
  assert.equal(items[0].text, "Job tracker built with Python and SQL", "prefix 'Projects:' removed, matching line first");
  assert.deepEqual(items[0].mentions, ["SQL"]);
  assert.deepEqual(items[1].mentions, []);
  assert.deepEqual(relevantItems(null, ["SQL"]), []);
});

test("an incomplete job description is pointed out", () => {
  assert.equal(descriptionNotice(SAVED, null).partial, false);
  assert.match(descriptionNotice({ description: "Short." }, null).text, /short \(6 characters\)/);
  assert.match(descriptionNotice(SAVED, { description: "x".repeat(900), posting_facts: { description_is_partial: true } }).text, /only provided an excerpt/);
});

test("working memory is per application and never browser storage", () => {
  writePrepMemory(5, "personal", { phone: "1" });
  assert.deepEqual(readPrepMemory(5, "personal"), { phone: "1" });
  assert.deepEqual(readPrepMemory(6, "personal"), {}, "another application starts empty");
  clearPrepMemory(5);
  assert.deepEqual(readPrepMemory(5, "personal"), {});
  for (const file of ["prepMemory.js", "preparation.js", "usePreparation.js", "pages/PreparationPage.jsx", "components/preparation/PersonalInfoSection.jsx"]) {
    assert.doesNotMatch(code(file), /localStorage|sessionStorage|indexedDB|document\.cookie|writePref/, file);
  }
});

test("opening the workspace only reads (GET) and never calls the AI or changes the status", () => {
  const hook = read("usePreparation.js");
  assert.doesNotMatch(hook, /method:/, "the loader makes no PUT/POST");
  assert.match(hook, /api\("\/applications"\)/);
  assert.match(hook, /api\(`\/applications\/\$\{applicationId\}\/analysis`\)/);
  const page = code("pages/PreparationPage.jsx");
  assert.doesNotMatch(page, /generate-materials|form-assistance|reanalyze/);
  // Mark as Applied: one call, only from the final review's confirmed date dialog.
  assert.equal((page.match(/mark-applied/g) || []).length, 1);
  assert.match(page, /const markApplied = async \(date\) => \{/);
  assert.match(page, /onMarkApplied=\{markApplied\}/);
  const final = code("components/preparation/FinalReviewSection.jsx");
  assert.match(final, /<MarkAppliedDialog application=\{application\} busy=\{dialog\.busy\} error=\{dialog\.error\} onConfirm=\{confirm\}/);
  assert.equal((final.match(/onMarkApplied\(/g) || []).length, 1);
  // Opening the posting is a plain link: no status change.
  assert.match(final, /href=\{application\.job_url\} target="_blank" rel="noopener noreferrer"/);
  // The only write: an explicit "Mark as Preparing" button.
  assert.equal((page.match(/method: "PUT"/g) || []).length, 1);
  assert.match(page, /const markPreparing = async \(\) => \{/);
  assert.match(page, /application\.status === "Saved" && \(/);
});

test("header: job facts, posting link that opens a new tab, Back", async () => {
  const Header = await compileComponent(here("components/preparation/PreparationHeader.jsx"));
  const html = renderToHtml(Header, { application: SAVED, now: new Date(2026, 11, 15), onBack: noop });
  assert.match(html, /Back to Applications/);
  assert.match(html, /<h1 class="prep-title">Backend Platform Intern<\/h1>/);
  assert.match(html, /Deadline Dec 20, 2026 \(in 5 days\)/);
  assert.match(html, /href="https:\/\/example\.org\/job" target="_blank" rel="noopener noreferrer"/);
  assert.match(html, /84%/);
  const done = renderToHtml(Header, { application: APPLIED, now: new Date(2026, 11, 15), onBack: noop });
  assert.match(done, /Application materials \(submitted\)/);
});

test("section navigation: list with aria-current plus a labelled select for phones", async () => {
  const Nav = await compileComponent(here("components/preparation/PreparationNav.jsx"));
  const html = renderToHtml(Nav, { sections: PREP_SECTIONS, current: "personal", onSelect: noop });
  assert.match(html, /<nav class="prep-nav" aria-label="Preparation sections">/);
  assert.match(html, /is-current" aria-current="step">.*Personal information/);
  assert.match(html, /<label for="([^"]+)">Section<\/label><\/div><select id="\1"/);
  const marked = renderToHtml(Nav, { sections: PREP_SECTIONS, current: "personal", onSelect: noop, marks: { personal: { tone: "warning", label: "Unsaved" }, answers: { tone: "warning", label: "Unsaved" } } });
  assert.match(marked, /Section<\/label><span class="prep-nav-mark tone-warning">Unsaved<\/span>/, "the current section's mark sits outside the select");
  assert.match(marked, /Unsaved changes in AI application answers\./, "other unsaved sections are named in full");
  assert.equal((html.match(/<option/g) || []).length, PREP_SECTIONS.length);
});

test("personal information: sources shown, copy and edit per field, profile link", async () => {
  const Section = await compileComponent(here("components/preparation/PersonalInfoSection.jsx"));
  const html = renderToHtml(Section, { applicationId: 1, profile: PROFILE, overrides: { phone: "(555) 010-0000" }, onOverridesChange: noop, onEditProfile: noop });
  assert.match(html, /Edit main profile/);
  assert.match(html, /This application only/);
  assert.match(html, /Profile: \(555\) 010-0199/);
  assert.match(html, /Missing from your profile: Location, LinkedIn, GitHub, Portfolio, Expected graduation/);
  assert.match(html, /aria-label="Copy Email"/);
  assert.match(html, /aria-label="Edit Phone for this application"/);
  assert.match(html, /never sent to the AI/);
});

test("resume review: no analysis is never shown as 'nothing missing'", async () => {
  const Section = await compileComponent(here("components/preparation/ResumeReviewSection.jsx"));
  const none = renderToHtml(Section, { application: { ...SAVED, analysis_job_id: null }, profile: PROFILE, analysis: { status: "none", job: null } });
  assert.match(none, /That does not mean nothing is missing/);
  assert.doesNotMatch(none, /ATS/);
  const job = { analysis_status: "complete", matching_skills: ["SQL"], missing_skills: ["Docker"], strengths: ["Testing"], gaps: ["No cloud work"], improvement_suggestions: ["Add a container project"], description: "Short", posting_facts: { description_is_partial: true } };
  const ready = renderToHtml(Section, { application: SAVED, profile: PROFILE, analysis: { status: "ready", job } });
  for (const text of ["Docker", "No cloud work", "Add a container project", "Important qualification gaps", "Mentions: SQL", "only provided an excerpt"]) {
    assert.ok(ready.includes(text), text);
  }
});

const ITEMS = [
  { id: "profile_reviewed", label: "Profile information reviewed", optional: false },
  { id: "resume_reviewed", label: "Resume reviewed", optional: false },
  { id: "requirements_reviewed", label: "Job requirements reviewed", optional: false },
  { id: "cover_letter", label: "Cover letter prepared", optional: true },
  { id: "final_review", label: "Final application review completed", optional: false },
];

test("preparation progress: real item states, optional items never penalize", () => {
  assert.deepEqual(checklistProgress(ITEMS, {}), { done: 0, total: 5, percent: 0 });
  assert.deepEqual(checklistProgress(ITEMS, { resume_reviewed: "done" }), { done: 1, total: 5, percent: 20 });
  const allRequired = { profile_reviewed: "done", resume_reviewed: "done", requirements_reviewed: "done", final_review: "done" };
  assert.deepEqual(checklistProgress(ITEMS, { ...allRequired, cover_letter: "not_applicable" }), { done: 4, total: 4, percent: 100 });
  assert.deepEqual(withItemState({ a: "done" }, "a", "todo"), {});
  assert.deepEqual(withItemState({}, "b", "not_applicable"), { b: "not_applicable" });
});

test("section marks only when every item of that section is settled", () => {
  assert.deepEqual(sectionMarks(ITEMS, { resume_reviewed: "done" }, PREP_SECTIONS), {});
  const marks = sectionMarks(ITEMS, { profile_reviewed: "done", resume_reviewed: "done", requirements_reviewed: "done" }, PREP_SECTIONS);
  assert.deepEqual(Object.keys(marks).sort(), ["personal", "resume"]);
  assert.equal(marks.personal.label, "Reviewed");
});

test("checklist: loaded with GET, saved only on a user's tick, item states only", () => {
  const hook = code("useChecklist.js");
  assert.equal((hook.match(/method: "PUT"/g) || []).length, 1);
  assert.match(hook, /const setItem = async \(id, itemState\) => \{/);
  assert.match(hook, /body: \{ expected_revision: revision\.current, checklist: next \}/);
  assert.match(hook, /values: before/, "a failed save puts the old state back");
  assert.doesNotMatch(hook, /localStorage|sessionStorage|answer|content/);
});

test("checklist component: labelled checkboxes, Not applicable only for optional items, 100% is not 'submitted'", async () => {
  const Checklist = await compileComponent(here("components/preparation/ReadinessChecklist.jsx"));
  const checklist = { status: "ready", items: ITEMS, values: { resume_reviewed: "done", cover_letter: "not_applicable" }, editable: true, saving: null, saveError: "", setItem: noop, reload: noop };
  const html = renderToHtml(Checklist, { checklist, applicationId: 4 });
  assert.match(html, /<input id="check-4-resume_reviewed" type="checkbox" checked=""/);
  assert.match(html, /<label for="check-4-profile_reviewed">Profile information reviewed<\/label>/);
  assert.equal((html.match(/aria-pressed/g) || []).length, 1, "only the optional item can be marked not applicable");
  assert.match(html, /Needed after all/);
  // One progress bar only (in the page header); the checklist shows the count.
  assert.doesNotMatch(html, /role="progressbar"/);
  assert.match(html, /<span class="prep-checklist-count">1 of 4 done<\/span>/);
  assert.match(html, /100% does not mean the application was submitted/);
  const { PrepProgress } = await compileModule(here("components/preparation/ReadinessChecklist.jsx"));
  const bar = renderToHtml(PrepProgress, { items: ITEMS, values: checklist.values, compact: true });
  assert.match(bar, /role="progressbar" aria-label="Preparation progress" aria-valuemin="0" aria-valuemax="100" aria-valuenow="25"/);
  // The "Not applicable" control sits beside the text, never inside the label.
  assert.match(html, /<div class="prep-check-text"><label for="check-4-cover_letter">Cover letter prepared<span class="prep-check-optional"> \(if needed\)<\/span><\/label><span class="prep-check-state">Not applicable<\/span><\/div><button/);

  const readOnly = renderToHtml(Checklist, { checklist: { ...checklist, editable: false }, applicationId: 4 });
  assert.equal((readOnly.match(/disabled=""/g) || []).length, ITEMS.length);
  assert.doesNotMatch(readOnly, /aria-pressed/);

  const failed = renderToHtml(Checklist, { checklist: { ...checklist, status: "error", error: "Backend offline" }, applicationId: 4 });
  assert.match(failed, /The checklist could not be loaded: Backend offline/);
  assert.match(failed, /Try again/);
});

test("expected graduation is shown and copied as a month name", () => {
  const rows = personalRows({ expected_graduation: "2027-05" });
  const row = rows.find((item) => item.key === "expected_graduation");
  assert.equal(row.label, "Expected graduation");
  assert.equal(row.value, "May 2027");
  assert.equal(row.source, "profile");
  // A value that is not YYYY-MM is shown as written.
  assert.equal(personalRows({ expected_graduation: "Spring 2027" }).find((item) => item.key === "expected_graduation").value, "Spring 2027");
});

// Phase 2G.1: replaces the panel-only check removed with FormAssistancePanel
// in 2G.10 - now for the whole app, including the live preparation workspace.
test("nothing in the app can submit an application or contact anyone", () => {
  const files = readdirSync(here("."), { recursive: true })
    .filter((file) => /\.(js|jsx)$/.test(file) && !/\.test\.js$|^testing\//.test(file));
  assert.ok(files.length > 50, "all source files are checked");
  const networkCalls = [];
  for (const file of files) {
    const source = code(file);
    // The only network call is api.js, to the local backend.
    if (/\bfetch\(|XMLHttpRequest|sendBeacon|new WebSocket|new EventSource/.test(source)) networkCalls.push(file);
    // No HTML form posts anywhere; every form is handled by the page.
    for (const form of source.match(/<form\b[^>]*>/g) || []) {
      assert.doesNotMatch(form, /\saction=|\smethod=/, `${file}: ${form}`);
      assert.match(form, /onSubmit=\{/, `${file}: a form without a local handler`);
    }
    assert.doesNotMatch(source, /mailto:|window\.open\(|location\.(assign|replace)\(|location\.href\s*=/, file);
    assert.doesNotMatch(source, />\s*(Submit application|Apply now|Send application|Auto-apply|I agree|I accept)\s*</i, file);
  }
  assert.deepEqual(networkCalls, ["api.js"]);
  // The workspace: no checkbox that could read as agreeing to anything, outside the
  // labelled readiness checklist.
  for (const file of files.filter((name) => name.startsWith("components/preparation/") && !name.endsWith("ReadinessChecklist.jsx"))) {
    assert.doesNotMatch(code(file), /type="checkbox"/, file);
  }
});

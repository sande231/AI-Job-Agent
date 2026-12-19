// Renders the real profile components (compiled with Rolldown) and
// checks what the user sees, plus source checks for the safety rules.
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import test from "node:test";
import { fileURLToPath } from "node:url";

import { profileStage } from "./profile.js";
import { compileComponent, renderToHtml } from "./testing/compileComponent.js";

const here = (path) => fileURLToPath(new URL(path, import.meta.url));

const SectionCard = await compileComponent(here("./components/profile/ProfileSectionCard.jsx"));
const SkillsSection = await compileComponent(here("./components/profile/SkillsSection.jsx"));
const ReviewPanel = await compileComponent(here("./components/profile/ResumeReviewPanel.jsx"));
const RecordsSection = await compileComponent(here("./components/profile/RecordsSection.jsx"));
const SummarySection = await compileComponent(here("./components/profile/SummarySection.jsx"));
const ResumeSection = await compileComponent(here("./components/profile/ResumeSection.jsx"));
const PrivacySection = await compileComponent(here("./components/profile/PrivacySection.jsx"));
const Overview = await compileComponent(here("./components/profile/ProfileOverview.jsx"));
const ProfilePage = await compileComponent(here("./pages/ProfilePage.jsx"));

const PROFILE = {
  version: 4,
  name: "Jane Doe",
  preferred_name: "Janie",
  headline: "CS student building AI tools",
  email: "jane@example.org",
  phone: null,
  location: "Baltimore, MD",
  location_parts: { city: "Baltimore", region: "MD", country: null },
  linkedin_url: "javascript:alert(1)",
  github_url: "https://github.com/jane",
  portfolio_url: null,
  website_url: null,
  career_goal: "I build backend tools.",
  skills: ["Python", "Docker", "Haskell"],
  languages: ["English"],
  language_details: { English: { note: "Native" } },
  sources: { name: "resume", email: "resume", phone: "manual", location: "manual", city: "manual", github_url: "resume" },
  skill_details: [
    { name: "Python", source: "resume", in_resume: true },
    { name: "Docker", source: "manual", in_resume: true },
    { name: "Haskell", source: "manual", in_resume: false },
  ],
  skill_categories: [
    { name: "Python", category: "programming_languages", note: null, chosen: false },
    { name: "Docker", category: "cloud_devops", note: "Used in 2 class projects", chosen: true },
    { name: "Haskell", category: "other", note: null, chosen: false },
  ],
  records_saved: { education: true, experience: false, projects: true, certifications: true },
  education_entries: [
    { id: "edu-1", legacy_text: null, school: "Example State University", degree: "Bachelor of Science", field_of_study: "Computer Science", minor: null, location: null, start: "2023-08", end: "2027-05", status: "in_progress", grade: "3.7", grade_scale: "4.0", coursework: ["Databases"], honors: [], description: null },
  ],
  experience_entries: [{ id: "legacy-exp-0", legacy_text: "Software Engineering Intern at Example Corp", organization: null, title: null, employment_type: null, location: null, work_setting: null, start: null, end: null, current: false, summary: null, achievements: [], skills: [] }],
  project_entries: [
    { id: "prj-1", legacy_text: null, name: "Course Planner", description: "Suggests schedules.", category: "academic", team: "team", role: "Backend", technologies: ["FastAPI"], start: "2025-09", end: "2025-12", repo_url: "javascript:alert(2)", demo_url: "https://planner.example.org", achievements: [], featured: true },
  ],
  certification_entries: [],
  completeness: {
    percent: 82,
    completed: 9,
    total: 11,
    missing: ["Phone", "Target job titles"],
    explanation: "11 items count equally; optional items are not counted. This shows how complete your profile is. It is not a match score, an ATS score or a prediction of being hired.",
    items: [
      { key: "name", label: "Full name", section: "personal", done: true, optional: false, why: "Used on applications." },
      { key: "phone", label: "Phone", section: "personal", done: false, optional: false, why: "Most application forms ask for it." },
      { key: "preferred_job_titles", label: "Target job titles", section: "preferences", done: false, optional: false, why: "Used to search for jobs." },
    ],
    optional: [{ key: "linkedin_url", label: "LinkedIn", section: "personal", done: false, optional: true }],
  },
  resume: { has_text: true, filename: "Jane Doe Resume - Final (3).pdf", uploaded_at: "2026-12-10T10:00:00+00:00", file_size: 48213, words: 420, characters: 2900, original_file_stored: false },
  has_resume: true,
  updated_at: "2026-12-15T10:00:00+00:00",
};

const noop = async () => ({});
const count = (html, text) => html.split(text).length - 1;

// ---------------------------------------------------------------- personal information

test("personal information shows values with where they came from", () => {
  const html = renderToHtml(SectionCard, { section: "identity", profile: PROFILE, onSave: noop });

  assert.ok(html.includes("Personal information"));
  assert.ok(html.includes(">Edit</button>"));
  assert.ok(html.includes(">Entered by you<")); // city
  assert.ok(html.includes(">Cleared by you<")); // phone
  assert.ok(html.includes(">Missing<")); // portfolio, website, country
  assert.ok(html.includes("Baltimore")); // city from the saved location line
  assert.ok(html.includes('href="https://github.com/jane"'));
  assert.ok(!html.includes('href="javascript:')); // unsafe link is plain text
  assert.ok(!html.includes("<input")); // view mode: no inputs until Edit
  assert.ok(html.includes('aria-label="Copy Email"'));
  assert.ok(html.includes('aria-label="Copy Full name"'));
  assert.ok(!html.includes('aria-label="Copy Phone number"')); // nothing to copy
  assert.ok(!html.includes("Unsaved changes"));
});

test("an empty profile shows every preference as missing, and what each one does", () => {
  const html = renderToHtml(SectionCard, { section: "job_preferences", profile: null, onSave: noop, fieldNotes: { preferred_job_titles: { tone: "used", text: "Used by Discover." }, excluded_keywords: { tone: "saved", text: "Not used yet." } } });

  assert.equal(count(html, ">Missing<"), 9);
  assert.equal(count(html, "Not provided"), 9);
  assert.ok(html.includes('class="profile-field-use tone-used"'));
  assert.ok(html.includes('class="profile-field-use tone-saved"'));
});

test("the identity form never asks for government, bank or immigration details", async () => {
  const { SECTIONS } = await import("./profile.js");
  const keys = SECTIONS.identity.fields.map((field) => field.key).join(" ");
  assert.doesNotMatch(keys, /ssn|passport|government|bank|visa|immigration|citizen|salary|gender|birth/i);
  assert.deepEqual(SECTIONS.identity.fields.map((field) => field.key), ["name", "preferred_name", "headline", "email", "phone", "city", "region", "country", "linkedin_url", "github_url", "portfolio_url", "website_url"]);
});

// ---------------------------------------------------------------- skills

test("skills are grouped by category and show who confirmed them", () => {
  const html = renderToHtml(SkillsSection, { profile: PROFILE, onSave: noop });

  assert.ok(html.includes("Only list skills you really have"));
  assert.ok(html.includes("Programming languages"));
  assert.ok(html.includes("Cloud &amp; DevOps"));
  // A short source on the chip; the full wording for screen readers.
  assert.ok(html.includes('Python<span class="profile-skill-source" aria-hidden="true">Resume</span><span class="sr-only">(From resume)</span>'));
  assert.ok(html.includes('Docker<span class="profile-skill-source" aria-hidden="true">You</span><span class="sr-only">(Added by you)</span>'));
  assert.ok(html.includes('Haskell<span class="profile-skill-source" aria-hidden="true">You · not in resume</span><span class="sr-only">(Added by you - not in resume)</span>'));
  assert.ok(html.includes("Resume</strong> = found in your resume"));
  // Small categories start open.
  assert.match(html, /<details class="profile-skill-group profile-skill-details" open="">/);
  assert.ok(html.includes("Used in 2 class projects"));
  assert.ok(html.includes("Native"));
  assert.doesNotMatch(html, /\d+%/); // no proficiency percentages
});

// ---------------------------------------------------------------- import review

const REVIEW = {
  import_id: 3,
  filename: "new.pdf",
  kept: ["portfolio_url"],
  fields: [
    { field: "email", label: "Email", current: "mine@example.org", proposed: "new@example.org", current_source: "manual", recommended: false },
    { field: "phone", label: "Phone", current: null, proposed: "410 555 0100", current_source: "manual", recommended: false },
    { field: "name", label: "Full name", current: "Jane Doe", proposed: "Jane Q Doe", current_source: "resume", recommended: true },
    { field: "projects", label: "Projects", current: ["A"], proposed: ["B"], current_source: "resume", recommended: true },
  ],
  skills: [
    { skill: "Docker", action: "add", recommended: true, reason: "Found in the new resume." },
    { skill: "React", action: "add", recommended: false, reason: "You removed this skill earlier." },
  ],
  unchanged: ["linkedin_url"],
  items: {
    projects: [
      { key: "projects-0", text: "Weather dashboard in React", match: null, duplicate_of: null, existing: null, recommended: true },
      {
        key: "projects-1", text: "Reporting tool in Python for weekly survey summaries", match: "possible",
        duplicate_of: "Survey Reporting Tool (Academic project). Turns survey exports into weekly reports.",
        existing: { id: "prj-1", title: "Survey Reporting Tool", text: "Survey Reporting Tool (Academic project). Turns survey exports into weekly reports." },
        recommended: false,
      },
      { key: "projects-2", text: "Course Planner", match: "exact", duplicate_of: "Course Planner", existing: { id: "prj-2", title: "Course Planner", text: "Course Planner" }, recommended: false },
    ],
  },
};

test("re-upload review: keep, use or edit; manual values are kept by default", () => {
  const html = renderToHtml(ReviewPanel, { review: REVIEW, onApply: noop, onDiscard: noop });

  assert.ok(html.includes("Nothing has"));
  assert.ok(html.includes("new.pdf"));
  assert.match(html, /checked="" id="review-field-email-keep"|id="review-field-email-keep"[^>]*checked=""/);
  assert.doesNotMatch(html, /id="review-field-email"[^>]*checked=""/);
  assert.match(html, /checked="" id="review-field-name"|id="review-field-name"[^>]*checked=""/);
  assert.ok(html.includes("You entered the current value yourself."));
  assert.ok(html.includes("You cleared this field on purpose."));
  assert.ok(html.includes("You removed this skill earlier."));
  // Edit manually only for contact fields; records are offered one by one,
  // never as a replacement of the whole list.
  assert.ok(html.includes('id="review-field-email-edit"'));
  assert.ok(!html.includes('id="review-field-projects'));
  // New records one by one; a possible duplicate is shown beside the saved
  // record with "Keep existing only" chosen; exact ones are only listed.
  assert.match(html, /checked="" id="review-item-projects-projects-0"|id="review-item-projects-projects-0"[^>]*checked=""/);
  assert.ok(html.includes("Possible duplicate - compare before adding."));
  assert.ok(html.includes("In your profile") && html.includes("In the new resume"));
  assert.ok(html.includes("Survey Reporting Tool"));
  assert.match(html, /checked=""[^>]*\/>\s*Keep existing only|Keep existing only/);
  assert.doesNotMatch(html, /name="review-item-projects-projects-1-choice"[^>]*checked=""[^>]*\/>\s*Also add/);
  assert.ok(html.includes("1 record from the new resume is already in your profile"));
  assert.ok(!html.includes('id="review-item-projects-projects-2"'), "exact duplicates are not offered");
  assert.ok(html.includes("Already the same in your profile, nothing to do: LinkedIn"));
  assert.ok(html.includes("your saved values stay: Portfolio"));
  assert.ok(html.includes("Use new resume + 3 selected changes")); // name, 1 project, Docker
  assert.ok(html.includes("Discard new resume"));
});

// ---------------------------------------------------------------- records

test("records show compact cards; unfinished degrees never say completed", () => {
  const html = renderToHtml(RecordsSection, { kind: "education", profile: PROFILE, onSave: noop });
  assert.ok(html.includes("Example State University"));
  assert.ok(html.includes("Bachelor of Science in Computer Science"));
  assert.ok(html.includes("Expected May 2027"));
  assert.ok(!/Completed/.test(html));
  assert.ok(html.includes('aria-expanded="false"'));
  assert.ok(html.includes("Move Example State University up"));
  assert.ok(html.includes("Remove Example State University"));
  assert.ok(html.includes("Add education"));
});

test("older lines are shown as they were, with a note", () => {
  const html = renderToHtml(RecordsSection, { kind: "experience", profile: PROFILE, onSave: noop });
  assert.ok(html.includes("Software Engineering Intern at Example Corp"));
  assert.ok(html.includes("kept exactly as written"));
  assert.ok(html.includes("projects count just as much"));
});

test("projects: featured, duplicate, safe links only", () => {
  const html = renderToHtml(RecordsSection, { kind: "projects", profile: PROFILE, onSave: noop });
  assert.ok(html.includes("Featured"));
  assert.ok(html.includes("Duplicate Course Planner"));
  assert.ok(html.includes('href="https://planner.example.org/"'));
  assert.ok(!html.includes('href="javascript:'));
});

test("an empty record section offers to add one", () => {
  const html = renderToHtml(RecordsSection, { kind: "certifications", profile: PROFILE, onSave: noop });
  assert.ok(html.includes("Nothing here yet."));
  assert.ok(html.includes("Add certification or award"));
  assert.ok(html.includes("nothing is checked with the issuer"));
});

// ---------------------------------------------------------------- summary

test("summary: text, copy and an AI suggestion that asks first", () => {
  let calls = 0;
  const api = async () => {
    calls += 1;
    return {};
  };
  const html = renderToHtml(SummarySection, { profile: PROFILE, onSave: noop, api });
  assert.ok(html.includes("I build backend tools."));
  assert.ok(html.includes('aria-label="Copy summary"'));
  assert.ok(html.includes("Suggest with AI"));
  assert.ok(html.includes("asks first, uses AI credits"));
  assert.ok(!html.includes("alertdialog")); // the confirmation opens only on click
  assert.equal(calls, 0); // rendering never calls the AI
});

// ---------------------------------------------------------------- resume

test("resume section: file details, extracted text is not the original", () => {
  const html = renderToHtml(ResumeSection, { profile: PROFILE, active: false, api: noop });
  assert.ok(html.includes("Jane Doe Resume - Final (3).pdf"));
  assert.ok(html.includes("47 KB"));
  assert.ok(html.includes("Text extracted"));
  assert.ok(html.includes("Preview extracted text"));
  assert.ok(html.includes("PDF only, up to 5 MB"));
  assert.ok(html.includes("Original PDF"));
  assert.ok(html.includes("Not stored"));
  assert.ok(html.includes("not the original document"));
  assert.doesNotMatch(html, /\.docx|Word document/i); // no unsupported formats advertised
});

test("resume section without a resume, and while a review is pending", () => {
  const html = renderToHtml(ResumeSection, { profile: { ...PROFILE, resume: { has_text: false } }, reviewPending: true, api: noop });
  assert.ok(html.includes("No resume text on file"));
  assert.ok(html.includes("A new upload is waiting for your review - finish that first."));
  assert.match(html, /<input[^>]*disabled=""[^>]*id="resume-file"|id="resume-file"[^>]*disabled=""/);
});

// ---------------------------------------------------------------- overview and privacy

test("overview: transparent completeness, missing items link to their section", () => {
  const html = renderToHtml(Overview, { profile: PROFILE, onOpen: () => {} });
  assert.ok(html.includes("82%"));
  assert.ok(html.includes('aria-valuenow="82"'));
  assert.ok(html.includes("9 of 11 items"));
  assert.ok(html.includes("not a match score"));
  assert.ok(html.includes("Most application forms ask for it."));
  assert.ok(html.includes("Optional - not counted"));
  assert.ok(html.includes("Add phone"));
  assert.ok(html.includes("Jane Doe Resume - Final (3).pdf"));
  assert.doesNotMatch(html, /ATS score:|hiring probability|match %/i);
});

const EMPTY_COMPLETENESS = {
  percent: 0, completed: 0, total: 11, explanation: "Every item counts the same.",
  missing: ["Full name", "Email"],
  items: [
    { key: "name", label: "Full name", section: "personal", done: false, optional: false },
    { key: "email", label: "Email", section: "personal", done: false, optional: false },
  ],
  optional: [],
};

test("overview without a profile offers both ways to start and never claims success", () => {
  const html = renderToHtml(Overview, { profile: null, emptyCompleteness: EMPTY_COMPLETENESS, onOpen: () => {} });
  assert.ok(html.includes("Let&#x27;s set up your profile.") || html.includes("Let's set up your profile."));
  assert.ok(html.includes("Upload resume"));
  assert.ok(html.includes("Complete manually"));
  assert.ok(html.includes("0 of 11 items"));
  assert.ok(html.includes("Add full name"));
  assert.doesNotMatch(html, /0 of 0|Everything that counts is filled in/);
});

test("overview without criteria says so instead of 0 of 0", () => {
  const html = renderToHtml(Overview, { profile: null, emptyCompleteness: null, onOpen: () => {} });
  assert.ok(html.includes("The checklist could not be loaded."));
  assert.doesNotMatch(html, /0 of 0|Everything that counts is filled in/);
});

test("profile stages: loading, unavailable, empty, partial and complete", () => {
  assert.equal(profileStage({ loading: true }), "loading");
  assert.equal(profileStage({ error: "offline" }), "unavailable");
  assert.equal(profileStage({ profile: null, completeness: EMPTY_COMPLETENESS }), "empty");
  assert.equal(profileStage({ profile: {}, completeness: { completed: 7, total: 11 } }), "partial");
  assert.equal(profileStage({ profile: {}, completeness: { completed: 11, total: 11 } }), "complete");
  assert.equal(profileStage({ profile: {}, completeness: { completed: 0, total: 0 } }), "partial");
});

test("privacy section says what is stored, sent and never sent", () => {
  const html = renderToHtml(PrivacySection, {});
  assert.ok(html.includes("The PDF file itself is never stored."));
  assert.ok(html.includes("never in browser storage"));
  assert.ok(html.includes("Never sent to the AI"));
  assert.ok(html.includes("Job preferences."));
  assert.ok(html.includes("saving your profile and uploading a resume never use AI"));
  assert.doesNotMatch(html, /OPENAI|API_KEY|sk-|\.env|ADZUNA/i); // never shows secrets or settings
});

test("the page shows a loading state first", () => {
  const html = renderToHtml(ProfilePage, {});
  assert.ok(html.includes("Loading your profile..."));
  assert.ok(html.includes('aria-busy="true"'));
});

// ---------------------------------------------------------
// Source checks
// ---------------------------------------------------------

const read = (path) => readFileSync(here(path), "utf8");
const page = read("./pages/ProfilePage.jsx");
const app = read("./App.jsx");
const profileDir = here("./components/profile/");
const componentFiles = readdirSync(profileDir).filter((name) => name.endsWith(".jsx")).map((name) => `./components/profile/${name}`);
const profileFiles = [page, ...componentFiles.map(read), read("./profile.js"), read("./profileWorkspace.js")].join("\n");

test("loading the page only reads (no AI, no writes)", () => {
  const load = page.slice(page.indexOf("async function fetchProfileState"), page.indexOf("function PageSkeleton"));
  assert.doesNotMatch(load, /method:/);
  assert.doesNotMatch(profileFiles, /reanalyze|\/form-assistance|generate-materials|interview-prep|ai-match|live-discover|discover-and-save/);
  // The only AI request: the summary suggestion, sent with confirm=true from the dialog.
  const ai = profileFiles.match(/\/profile\/summary\/suggest/g) || [];
  assert.equal(ai.length, 1);
  assert.match(read("./components/profile/SummarySection.jsx"), /onConfirm=\{suggest\}/);
  // Phase 3G.1: with the confirmation dialog's consent key.
  assert.match(read("./components/profile/SummarySection.jsx"), /body: \{ confirm: true, text: original \|\| null, consent \}/);
});

test("profile drafts are never put in browser storage or the address bar", () => {
  assert.doesNotMatch(profileFiles, /localStorage|sessionStorage|indexedDB|caches\.|writePref|history\.(push|replace)State|location\.(hash|search)\s*=/);
});

test("navigation and the header's Refresh ask before discarding unsaved edits", () => {
  assert.ok(app.includes("onNavigate={navigate}"));
  assert.ok(app.includes("onRefresh={refresh}"));
  const navigate = app.slice(app.indexOf("const navigate"), app.indexOf("const refresh"));
  assert.ok(navigate.includes("confirmLeave()"));
  const refresh = app.slice(app.indexOf("const refresh"), app.indexOf("useEffect("));
  assert.ok(refresh.includes("confirmLeave()"));
  assert.match(page, /installBeforeUnload\(\)/);
});

test("every editor registers unsaved edits and asks before discarding", () => {
  for (const file of ["ProfileSectionCard", "SkillsSection", "RecordsSection", "SummarySection"]) {
    const source = read(`./components/profile/${file}.jsx`);
    assert.match(source, /registerUnsaved\(/, file);
    assert.match(source, /dirty && !window\.confirm\(/, file);
    assert.match(source, /onDirty\?\.\(/, file);
  }
});

test("edits send the version captured when editing started; conflicts keep the edits", () => {
  const card = read("./components/profile/ProfileSectionCard.jsx");
  const start = card.slice(card.indexOf("const startEditing"), card.indexOf("const startEditing") + 400);
  assert.match(start, /setBaseVersion\(profile\?\.version \?\? 0\)/);
  assert.match(card, /await onSave\(.*, baseVersion\);/);
  assert.match(card, /setConflict\(isProfileConflict\(error\)\)/);
  // One shared notice with an explicit keep / discard choice.
  assert.match(read("./components/profile/ConflictNotice.jsx"), /Keep my edits and review/);
  assert.match(read("./components/profile/ConflictNotice.jsx"), /Discard my edits and load the latest/);
  assert.match(card, /<ConflictNotice onReload=\{reloadLatest\} onKeep=\{keepEdits\} \/>/);
  // A conflict never shows a second, red error for the same failure.
  assert.match(card, /saveError && !conflict/);

  for (const file of ["SkillsSection", "RecordsSection", "SummarySection"]) {
    const source = read(`./components/profile/${file}.jsx`);
    assert.match(source, /setBaseVersion\(profile\?\.version \?\? 0\)/, file);
    assert.match(source, /onSave\([^\n]*\bbaseVersion\b/, file);
    assert.match(source, /isProfileConflict\(error\)/, file);
    assert.match(source, /<ConflictNotice[\s\S]*?onKeep=\{keepEdits\}/, file);
    assert.match(source, /status\.error && !status\.conflict/, file);
    assert.match(source, /setBaseVersion\(latest\.version \?\? 0\)/, file);
  }

  assert.match(page, /withVersion\(`\/profile\/sections\/\$\{name\}`, version\)/);
  assert.match(page, /withVersion\(`\/profile\/resume-import\/\$\{state\.review\.import_id\}\/apply`, version\)/);
  assert.match(read("./components/profile/ResumeReviewPanel.jsx"), /onApply\(chosen, baseVersion\)/);
  assert.match(read("./components/profile/ResumeSection.jsx"), /withVersion\("\/profile\/resume\/remove", version\)\}&confirm=true/);
});

test("removing records or the resume asks first", () => {
  assert.match(read("./components/profile/RecordsSection.jsx"), /<ConfirmDialog[\s\S]*tone="danger"/);
  assert.match(read("./components/profile/ResumeSection.jsx"), /<ConfirmDialog[\s\S]*tone="danger"/);
  assert.match(read("./components/profile/ResumeReviewPanel.jsx"), /<ConfirmDialog/);
});

test("a pending resume review is not reported as unsaved changes", () => {
  assert.match(page, /marks\.resume = \{ tone: "info", label: "Review" \}/);
  assert.match(read("./components/preparation/PreparationNav.jsx"), /tone === "warning"/);
});

test("the Profile page is loaded on demand, like the Interviews pages", () => {
  const app = read("./App.jsx");
  assert.match(app, /const ProfilePage = lazy\(\(\) => import\("\.\/pages\/ProfilePage"\)\)/);
  assert.doesNotMatch(app, /^import ProfilePage/m);
});

test("conflict notice: one message, both choices, custom wording when nothing is kept", async () => {
  const Notice = await compileComponent(here("./components/profile/ConflictNotice.jsx"));
  const html = renderToHtml(Notice, { onReload: () => {}, onKeep: () => {} });
  assert.equal((html.match(/role="alert"/g) || []).length, 1);
  assert.ok(html.includes("Keep my edits and review") && html.includes("Discard my edits and load the latest"));
  const plain = renderToHtml(Notice, { onReload: () => {}, message: "This change was not saved.", reloadLabel: "Load the latest version" });
  assert.ok(plain.includes("This change was not saved.") && plain.includes("Load the latest version") && !plain.includes("Keep my edits"));
});

test("resume messages are cleared when a new resume action starts", () => {
  const section = read("./components/profile/ResumeSection.jsx");
  assert.match(section, /const startAction = \(\) => \{\s*setMessage\(""\);\s*setError\(""\);\s*onActivity\?\.\(\);/);
  assert.match(section, /const choose = \(picked\) => \{\s*startAction\(\);/);
  assert.match(section, /if \(!result\.review_required\)/);
  assert.match(page, /onActivity=\{\(\) => \{\s*setMessage\(""\);\s*setReviewError\(""\);/);
  // The review result is shown with the resume, not above every section.
  assert.ok(page.indexOf("{message && (") > page.indexOf('panel(\n            "resume"') || page.indexOf("{message && (") > page.indexOf('"resume",'));
});

test("unapplied import choices and practice text are protected", () => {
  assert.match(read("./components/profile/ResumeReviewPanel.jsx"), /registerUnsaved\(`resume-review-\$\{review\.import_id\}`/);
  const prep = read("./pages/InterviewPrepPage.jsx");
  assert.match(prep, /if \(practice && practiceText && !window\.confirm\(/);
  assert.match(prep, /notesChanged\(round, notesFormValue\) && !window\.confirm\("Discard your unsaved notes for this round\?"\)/);
});

test("large skill categories start collapsed, with their count", () => {
  const skills = Array.from({ length: 40 }, (_, index) => `Skill ${index}`);
  const html = renderToHtml(SkillsSection, { profile: { ...PROFILE, skills, skill_categories: skills.map((name) => ({ name, category: "other" })) }, onSave: noop });
  assert.match(html, /<details class="profile-skill-group profile-skill-details"><summary class="profile-skill-group-title">Other <span class="profile-muted">\(40\)<\/span>/);
  assert.ok(html.includes('id="profile-skill-filter"'), "search appears for long lists");
});

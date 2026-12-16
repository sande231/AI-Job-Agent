// Renders the real profile components (compiled with Rolldown) and
// checks what the user sees, plus source checks for the safety rules.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { fileURLToPath } from "node:url";

import { compileComponent, renderToHtml } from "./testing/compileComponent.js";

const here = (path) => fileURLToPath(new URL(path, import.meta.url));

const SectionCard = await compileComponent(here("./components/profile/ProfileSectionCard.jsx"));
const SkillsCard = await compileComponent(here("./components/profile/SkillsCard.jsx"));
const ReviewPanel = await compileComponent(here("./components/profile/ResumeReviewPanel.jsx"));
const ProfilePage = await compileComponent(here("./pages/ProfilePage.jsx"));

const PROFILE = {
  name: "Jane Doe",
  email: "jane@example.org",
  phone: null,
  location: "Baltimore, MD",
  linkedin_url: "javascript:alert(1)",
  github_url: "https://github.com/jane",
  portfolio_url: null,
  sources: { name: "resume", email: "resume", phone: "manual", location: "manual", github_url: "resume" },
  skill_details: [
    { name: "Python", source: "resume", in_resume: true },
    { name: "Docker", source: "manual", in_resume: true },
    { name: "Haskell", source: "manual", in_resume: false },
  ],
};

const noop = async () => ({});
const count = (html, text) => html.split(text).length - 1;

test("a section shows values with where they came from", () => {
  const html = renderToHtml(SectionCard, { section: "personal", profile: PROFILE, onSave: noop });

  assert.ok(html.includes("Personal Information"));
  assert.ok(html.includes(">Edit</button>"));
  assert.equal(count(html, ">From resume<"), 4); // name, email, linkedin, github
  assert.ok(html.includes(">Entered by you<")); // location
  assert.ok(html.includes(">Cleared by you<")); // phone
  assert.ok(html.includes(">Missing<")); // portfolio
  assert.ok(html.includes('href="https://github.com/jane"'));
  assert.ok(!html.includes('href="javascript:')); // unsafe link is plain text
  assert.ok(!html.includes("<input")); // view mode: no inputs until Edit
});

test("an empty profile shows every field as missing", () => {
  const html = renderToHtml(SectionCard, { section: "preferences", profile: null, onSave: noop });

  assert.equal(count(html, ">Missing<"), 5);
  assert.equal(count(html, "Not provided"), 5);
});

test("skills show who confirmed them", () => {
  const html = renderToHtml(SkillsCard, { profile: PROFILE, onSave: noop });

  assert.ok(html.includes("Technical Skills"));
  assert.ok(html.includes("Only list skills you really have"));
  assert.ok(html.includes("Python<span class=\"profile-skill-source\">From resume</span>"));
  assert.ok(html.includes("Docker<span class=\"profile-skill-source\">Added by you</span>"));
  assert.ok(html.includes("Haskell<span class=\"profile-skill-source\">Added by you - not in resume</span>"));
});

test("re-upload review: manual values are not ticked and are explained", () => {
  const review = {
    import_id: 3,
    filename: "new.pdf",
    fields: [
      { field: "email", label: "Email", current: "mine@example.org", proposed: "new@example.org", current_source: "manual", recommended: false },
      { field: "phone", label: "Phone", current: null, proposed: "410 555 0100", current_source: "manual", recommended: false },
      { field: "name", label: "Full name", current: "Jane Doe", proposed: "Jane Q Doe", current_source: "resume", recommended: true },
    ],
    skills: [
      { skill: "Docker", action: "add", recommended: true, reason: "Found in the new resume." },
      { skill: "React", action: "add", recommended: false, reason: "You removed this skill earlier." },
    ],
  };

  const html = renderToHtml(ReviewPanel, { review, onApply: noop, onDiscard: noop });

  assert.ok(html.includes("Nothing has changed yet"));
  assert.ok(html.includes("new.pdf"));
  assert.match(html, /id="review-field-email"[^>]*\/>/);
  assert.doesNotMatch(html, /id="review-field-email" checked/);
  assert.match(html, /checked="" id="review-field-name"|id="review-field-name" checked=""/);
  assert.ok(html.includes("You entered the current value yourself."));
  assert.ok(html.includes("You cleared this field on purpose."));
  assert.ok(html.includes("You removed this skill earlier."));
  assert.ok(html.includes("Use new resume + 2 selected changes"));
  assert.ok(html.includes("Discard new resume"));
});

test("the page renders all sections and the privacy note before loading", () => {
  const html = renderToHtml(ProfilePage, {});

  for (const heading of ["Personal Information", "Professional Information", "Technical Skills", "Job Preferences", "Profile completeness", "Resume"]) {
    assert.ok(html.includes(heading), heading);
  }
  assert.ok(html.includes("never stored in your profile"));
  assert.ok(html.includes('aria-valuenow="0"'));
  assert.ok(html.includes("Loading your profile..."));
  assert.doesNotMatch(html, /visa|sponsor|citizen|gender|veteran/i.test(html) ? /<input[^>]*(visa|sponsor|citizen|gender|veteran)/i : /$^/);
});

// ---------------------------------------------------------
// Source checks
// ---------------------------------------------------------

const read = (path) => readFileSync(here(path), "utf8");
const page = read("./pages/ProfilePage.jsx");
const app = read("./App.jsx");
const profileFiles = [page, read("./components/profile/ProfileSectionCard.jsx"), read("./components/profile/SkillsCard.jsx"), read("./components/profile/ResumeReviewPanel.jsx"), read("./profile.js")].join("\n");

test("loading the page only reads (no AI, no writes)", () => {
  const load = page.slice(page.indexOf("const loadProfile"), page.indexOf("useEffect("));
  assert.doesNotMatch(load, /method:/);
  assert.doesNotMatch(profileFiles, /reanalyze|\/form-assistance|generate-materials|interview-prep|ai-match|live-discover|discover-and-save/);
});

test("navigation and the header's Refresh ask before discarding unsaved edits", () => {
  assert.ok(app.includes("onNavigate={navigate}"));
  assert.ok(app.includes("onRefresh={refresh}"));
  const navigate = app.slice(app.indexOf("const navigate"), app.indexOf("const refresh"));
  assert.ok(navigate.includes("confirmLeave()"));
  const refresh = app.slice(app.indexOf("const refresh"), app.indexOf("useEffect("));
  assert.ok(refresh.includes("confirmLeave()"));
});

test("cancel and section edits ask before discarding", () => {
  assert.match(read("./components/profile/ProfileSectionCard.jsx"), /dirty && !window\.confirm\(/);
  assert.match(read("./components/profile/SkillsCard.jsx"), /dirty && !window\.confirm\(/);
  assert.match(read("./components/profile/ProfileSectionCard.jsx"), /registerUnsaved\(/);
  assert.match(read("./components/profile/SkillsCard.jsx"), /registerUnsaved\(/);
});

test("edits send the version captured when editing started", () => {
  for (const file of ["./components/profile/ProfileSectionCard.jsx", "./components/profile/SkillsCard.jsx"]) {
    const source = read(file);
    const start = source.slice(source.indexOf("const startEditing"), source.indexOf("const startEditing") + 400);
    assert.match(start, /setBaseVersion\(profile\?\.version \?\? 0\)/, file);
    assert.match(source, /await onSave\(.*, baseVersion\);/, file);
    assert.match(source, /setConflict\(isProfileConflict\(error\)\)/, file);
  }

  assert.match(page, /withVersion\(`\/profile\/sections\/\$\{section\}`, version\)/);
  assert.match(page, /withVersion\(`\/profile\/resume-import\/\$\{review\.import_id\}\/apply`, version\)/);
  assert.match(read("./components/profile/ResumeReviewPanel.jsx"), /onApply\(chosen, baseVersion\)/);
});

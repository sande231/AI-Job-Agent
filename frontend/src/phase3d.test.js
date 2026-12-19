// Phase 3D: the "Resume understanding" profile section. The input is the
// backend's real response for a synthetic resume
// (testing/fixtures/evidence_3d.json, checked against the backend by
// backend/test_candidate_evidence.py). No backend calls.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

import {
  EVIDENCE_TABS,
  addState,
  evidenceStatusMessage,
  filterEvidenceSkills,
  filterProjects,
  filterTimeline,
  overlapText,
  overviewItems,
  repeatedText,
  reviewBody,
  rowKindText,
  sanitizeSkillFilter,
  skillFilterCounts,
  skillSummaryText,
  teamText,
  timelineFilterCounts,
  totalRows,
} from "./evidence.js";
import { PROFILE_SECTIONS, itemDetailText } from "./profileWorkspace.js";
import { compileComponent, renderToHtml } from "./testing/compileComponent.js";

const here = (path) => fileURLToPath(new URL(path, import.meta.url));
const read = (path) => readFileSync(here(path), "utf8");
const fixture = JSON.parse(read("./testing/fixtures/evidence_3d.json"));
const RICH = fixture.rich;
const Section = await compileComponent(here("./components/profile/EvidenceSection.jsx"));
const ReviewPanel = await compileComponent(here("./components/profile/ResumeReviewPanel.jsx"));
const noApi = async () => {
  throw new Error("no request expected");
};

function render(evidence, tab = "skills") {
  return renderToHtml(Section, { profile: { version: 3 }, active: true, api: noApi, initialEvidence: evidence, initialTab: tab, onOpen: () => {} });
}

const text = (html) => html.replace(/<[^>]+>/g, " ").replace(/&quot;/g, '"').replace(/&#x27;/g, "'").replace(/&amp;/g, "&").replace(/\s+/g, " ");

// ---------------------------------------------------------------- data

test("3D: overview counts come from the backend, in a fixed order", () => {
  const items = overviewItems(RICH);
  assert.deepEqual(items.map((item) => item.key), [
    "skills_recognized", "supported_by_work", "supported_by_projects", "listed_only", "work_records", "projects", "education", "certifications", "needs_review",
  ]);
  assert.equal(items[0].value, RICH.overview.skills_recognized);
  assert.equal(overviewItems(null).every((item) => item.value === 0), true);
});

test("3D: skill filters group by kind of support and never invent one", () => {
  const counts = skillFilterCounts(RICH.skills);
  assert.equal(counts.all, RICH.skills.length);
  assert.equal(counts.demonstrated + counts.studied + counts.listed_only + counts.keyword_only + counts.none, counts.all);
  assert.deepEqual(filterEvidenceSkills(RICH.skills, "listed_only").map((s) => s.name), ["JavaScript", "Kubernetes", "Tableau"]);
  assert.deepEqual(filterEvidenceSkills(RICH.skills, "none").map((s) => s.name), ["Rust", "Terraform"]);
  assert.deepEqual(filterEvidenceSkills(RICH.skills, "all", "post").map((s) => s.name), ["PostgreSQL"]);
  assert.equal(sanitizeSkillFilter("<script>"), "all");
  assert.equal(repeatedText({ repeated: 20 }), "Appears 20 times in the resume; counted once.");
  assert.equal(repeatedText({ repeated: null }), "");
  // The badge is not repeated beside itself.
  const kubernetes = RICH.skills.find((skill) => skill.name === "Kubernetes");
  assert.equal(skillSummaryText(kubernetes), "");
  const java = RICH.skills.find((skill) => skill.name === "Java");
  assert.equal(skillSummaryText(java), "Used in teaching (1 role) · Listed in your resume");
});

test("3D: timeline kinds, part-time as written, overlaps and filters", () => {
  const counts = timelineFilterCounts(RICH.timeline);
  assert.deepEqual(counts, { all: 5, employment: 2, internship: 1, research: 2, other: 0 });
  assert.deepEqual(filterTimeline(RICH.timeline, "internship").map((r) => r.title), ["Data Engineering Intern"]);
  const barista = RICH.timeline.find((row) => row.title === "Barista");
  assert.equal(rowKindText(barista), "Job, part-time (as written)");
  assert.match(overlapText(barista), /^Overlaps with Software Engineer, Example Logistics; /);
  assert.equal(overlapText({ overlaps_with: [] }), "");
});

test("3D: combined time explains uncertain records and overlapping months", () => {
  const rows = Object.fromEntries(totalRows(RICH.totals).map((row) => [row.key, row]));
  assert.equal(rows.professional.text, "4 years 4 months");
  assert.equal(rows.professional.note, "overlapping months counted once (54 months if added up role by role)");
  assert.equal(rows.internship.text, "None with exact dates");
  assert.equal(rows.internship.note, "1 record with unclear or approximate dates not added");
  assert.match(RICH.totals.explanation, /counted once/);
});

test("3D: add button wording - new record, fill in a saved line, or already there", () => {
  assert.deepEqual(addState({ can_add: true, in_profile: null }), { canAdd: true, label: "Add to profile" });
  assert.deepEqual(addState({ can_add: true, in_profile: "exact" }), { canAdd: true, label: "Fill in details in profile" });
  assert.deepEqual(addState({ can_add: false, in_profile: "exact" }), { canAdd: false, label: "In your profile" });
  assert.deepEqual(addState({ can_add: false, in_profile: null }), { canAdd: false, label: "" });
  // Only earned certifications can be added.
  for (const item of RICH.certifications) {
    if (item.status !== "earned") assert.equal(item.can_add, false, item.name);
  }
});

test("3D: review choices are limited to confirm, ignore and undo", () => {
  assert.deepEqual(reviewBody("skill:sql", "ignored"), { item: "skill:sql", decision: "ignored" });
  assert.throws(() => reviewBody("skill:sql", "delete"));
});

test("3D: projects and team wording", () => {
  assert.deepEqual(filterProjects(RICH.projects, "academic").map((p) => p.title), ["Course Scheduler"]);
  assert.deepEqual(filterProjects(RICH.projects, "personal").map((p) => p.title), ["Study Planner"]);
  assert.equal(teamText("team"), "Team project");
  assert.equal(teamText("unknown"), "Team size not stated");
});

test("3D: little text and no resume explain what to do", () => {
  assert.match(evidenceStatusMessage(fixture.little_text), /^Only 4 words could be read/);
  assert.match(evidenceStatusMessage(fixture.little_text), /no text recognition is used/);
  assert.match(evidenceStatusMessage(fixture.no_resume), /Upload a PDF resume/);
  assert.equal(evidenceStatusMessage(RICH), "");
});

// ---------------------------------------------------------------- views

test("3D view: skill evidence shows exact quotes and what was not counted", () => {
  const html = render(RICH, "skills");
  const words = text(html);
  assert.match(words, /Resume understanding/);
  assert.match(words, /Months are counted up to Dec 2026/);
  assert.match(words, /Led weekly Java lab sessions for 30 students/);
  assert.match(words, /Used by a team or colleagues; your own use is not stated/);
  assert.match(words, /This is how long those roles lasted, not proof of continuous use/);
  assert.match(html, /aria-expanded="false"/);
  // Phase 3G.1: "Customer service" became a catalogue skill; the fixture now lists "Origami folding".
  assert.match(words, /Listed but not in the skill list this app knows: Origami folding/);
  for (const tab of EVIDENCE_TABS) assert.match(html, new RegExp(`id="evidence-tab-${tab.id}"`));
});

test("3D view: every tab renders with neutral wording - no scores, percentages or levels", () => {
  for (const tab of EVIDENCE_TABS) {
    const words = text(render(RICH, tab.id));
    assert.doesNotMatch(words, /\d\s*%/, tab.id);
    assert.doesNotMatch(words, /\b(score|rating|expert|advanced|senior|proficien\w*|beginner|dishonest|fake|lied)\b/i, tab.id);
    assert.doesNotMatch(words, /\bconfidence\b/i, tab.id);
  }
});

test("3D view: the timeline shows dates as written, durations, overlaps and the combined time", () => {
  const words = text(render(RICH, "experience"));
  assert.match(words, /Data Engineering Intern, Example Health Internship/);
  assert.match(words, /Dates as written Summer 2023/);
  assert.match(words, /Between 1 month and 4 months/);
  assert.match(words, /Overlaps with Teaching Assistant, Example State University/);
  assert.match(words, /Combined time/);
  assert.match(words, /Volunteer work, projects and training are not included/);
  assert.match(words, /Fill in details in profile/);
});

test("3D view: projects, education and certifications", () => {
  const projects = text(render(RICH, "projects"));
  assert.match(projects, /Your part/);
  assert.match(projects, /I wrote the conflict checker with JUnit tests/);
  assert.match(projects, /Projects are not counted as work time/);
  const education = text(render(RICH, "education"));
  assert.match(education, /M\.S\. Data Science/);
  assert.match(education, /In progress/);
  assert.match(education, /Expected May 2027/);
  assert.match(education, /Nothing about your citizenship or work authorization is inferred/);
  const certifications = text(render(RICH, "certifications"));
  assert.match(certifications, /Preparing for the Kubernetes CKAD exam/);
  assert.match(certifications, /Kubernetes CKAD Preparing for the exam/);
  // The earned certification was saved by the first upload; the others are never offered.
  assert.equal((render(RICH, "certifications").match(/Add to profile/g) || []).length, 0);
  assert.match(certifications, /AWS Certified Cloud Practitioner Earned 2024 In your profile/);
});

test("3D view: needs a look, with ignored items kept apart and undoable", () => {
  const words = text(render(RICH, "review"));
  assert.match(words, /Looks right/);
  assert.match(words, /Dates are only approximate: Summer 2023/);
  assert.match(words, /Ignored \(1\)/);
  assert.match(words, /Origami folding/); // Phase 3G.1: was "Customer service" (now a catalogue skill)
  assert.match(words, /Undo/);
});

test("3D view: empty, little text and loading states", () => {
  assert.match(text(render(fixture.no_resume)), /No resume to read yet/);
  const little = text(render(fixture.little_text));
  assert.match(little, /Enter experience/);
  assert.match(little, /Enter education/);
  const loading = renderToHtml(Section, { profile: { version: 1 }, active: false, api: noApi });
  assert.match(text(loading), /Reading your saved resume/);
  // No profile at all: explained without any request.
  const none = renderToHtml(Section, { profile: null, active: true, api: noApi, onOpen: () => {} });
  assert.match(text(none), /No resume to read yet/);
  assert.match(text(none), /Go to Resume/);
});

// ---------------------------------------------------------------- source rules

test("3D: a profile sub-section, lazy-loaded, reading only /profile/evidence - no AI, no new main navigation item", () => {
  assert.equal(PROFILE_SECTIONS.find((item) => item.id === "evidence").label, "Resume understanding");
  const page = read("./pages/ProfilePage.jsx");
  assert.match(page, /lazy\(\(\) => import\("\.\.\/components\/profile\/EvidenceSection"\)\)/);
  const component = read("./components/profile/EvidenceSection.jsx");
  const paths = [...component.matchAll(/"(\/[a-z/-]+)"/g)].map((match) => match[1]);
  // Phase 3E adds one local endpoint: leave a skill out of matching (no AI).
  assert.deepEqual([...new Set(paths)].sort(), ["/profile/evidence", "/profile/evidence/add", "/profile/evidence/review", "/profile/matching/exclusions"]);
  assert.doesNotMatch(component, /\/ai\/|suggest|openai/i);
  // The helpers load with the section only (not with the Profile page).
  assert.doesNotMatch(page, /from "\.\.\/evidence"/);
  assert.doesNotMatch(read("./components/profile/ResumeReviewPanel.jsx"), /evidence/);
  const app = read("./App.jsx");
  assert.doesNotMatch(app, /evidence/i);
});

// ---------------------------------------------------------------- import review

test("3D import review: certifications are offered and each record shows what was read", () => {
  assert.equal(
    itemDetailText({ kind_label: "Internship", part_time: false, dates_text: "Summer 2023", duration_text: "Between 1 month and 4 months" }),
    "Internship · Summer 2023 · Between 1 month and 4 months",
  );
  assert.equal(itemDetailText({ kind_label: "Job", part_time: true, dates_text: "2019 - 2022" }), "Job · part-time · 2019 - 2022");
  assert.equal(itemDetailText(null), "");
  const review = {
    import_id: 9, filename: "new.pdf", kept: [], fields: [], skills: [], unchanged: [],
    items: {
      experience: [{ key: "experience-0", text: "Data Engineering Intern, Example Health, Summer 2023", match: null, recommended: true,
        details: { kind_label: "Internship", part_time: false, dates_text: "Summer 2023", duration_text: "Between 1 month and 4 months" } }],
      certifications: [{ key: "certifications-0", text: "AWS Certified Cloud Practitioner", match: null, recommended: true, details: { status_label: "Earned" } }],
    },
  };
  const words = text(renderToHtml(ReviewPanel, { review, onApply: () => {}, onDiscard: () => {} }));
  assert.match(words, /New certifications found/);
  assert.match(words, /Internship · Summer 2023 · Between 1 month and 4 months/);
  assert.match(words, /AWS Certified Cloud Practitioner Earned/);
});

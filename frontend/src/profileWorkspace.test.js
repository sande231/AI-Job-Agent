import assert from "node:assert/strict";
import test from "node:test";

import { SECTIONS, validateSection } from "./profile.js";
import {
  PREFERENCE_USE,
  PRIVACY_FACTS,
  PROFILE_SECTIONS,
  blankEntry,
  changedLabels,
  checkResumeFile,
  currentRole,
  defaultImportChoices,
  duplicateEntry,
  entryChanged,
  entryToForm,
  filterSkills,
  formToEntry,
  formatBytes,
  groupSkills,
  importDecisionBody,
  importSummary,
  initials,
  monthLabel,
  moveItem,
  nextSteps,
  parseSkillInput,
  periodLabel,
  recordsBody,
  sanitizeProfileSection,
  skillsetBody,
  splitTags,
  summaryCounts,
  validateEntry,
  wouldClear,
} from "./profileWorkspace.js";

const TODAY = new Date(2026, 11, 16);

test("the profile has the requested sections in order (Phase 3D adds Resume understanding after Resume)", () => {
  assert.deepEqual(PROFILE_SECTIONS.map((section) => section.id), [
    "overview", "personal", "summary", "education", "experience", "projects", "skills", "certifications", "preferences", "resume", "evidence", "privacy",
  ]);
  assert.equal(sanitizeProfileSection("projects"), "projects");
  assert.equal(sanitizeProfileSection("<script>"), "overview");
});

test("months and periods read naturally", () => {
  assert.equal(monthLabel("2027-05"), "May 2027");
  assert.equal(monthLabel("bad"), "");
  assert.equal(periodLabel("2025-01", null, { current: true }), "Jan 2025 – Present");
  assert.equal(periodLabel("2025-01", "2025-06"), "Jan 2025 – Jun 2025");
  assert.equal(periodLabel(null, "2025-06"), "Jun 2025");
  assert.equal(periodLabel("2024-03", "2024-03"), "Mar 2024");
});

test("education: an unfinished degree cannot be marked completed", () => {
  const form = entryToForm("education", { ...blankEntry("education"), school: "Example U", status: "completed", end: "2027-05" });
  assert.match(validateEntry("education", form, TODAY).status, /cannot end in the future/);
  assert.deepEqual(validateEntry("education", { ...form, status: "in_progress" }, TODAY), {});
  assert.deepEqual(validateEntry("education", { ...form, end: "2024-05" }, TODAY), {});
  assert.match(validateEntry("education", { ...form, status: "in_progress", start: "2028-01" }, TODAY).end, /before the start/);
  assert.match(validateEntry("education", entryToForm("education", blankEntry("education")), TODAY)._entry, /school or the qualification/);
});

test("international grades are free text", () => {
  const form = entryToForm("education", { ...blankEntry("education"), school: "Example U", grade: "First Class Honours", grade_scale: "UK classification" });
  assert.deepEqual(validateEntry("education", form, TODAY), {});
});

test("experience: current roles have no end; past roles cannot end in the future", () => {
  const base = entryToForm("experience", { ...blankEntry("experience"), title: "TA", organization: "Example U", start: "2025-01" });
  assert.deepEqual(validateEntry("experience", { ...base, current: true, end: "2026-01" }, TODAY), {}); // end is ignored
  assert.equal(formToEntry("experience", { ...base, current: true, end: "2026-01" }).end, null);
  assert.match(validateEntry("experience", { ...base, end: "2027-01" }, TODAY).end, /in the future/);
  assert.match(validateEntry("experience", { ...base, end: "2024-01" }, TODAY).end, /before the start/);
  assert.match(validateEntry("experience", { ...base, end: "2026-13" }, TODAY).end, /month like/);
});

test("projects and certifications need a name; links must be web links", () => {
  const project = entryToForm("projects", blankEntry("projects"));
  assert.match(validateEntry("projects", project, TODAY).name, /required/);
  assert.match(validateEntry("projects", { ...project, name: "X", repo_url: "javascript:alert(1)" }, TODAY).repo_url, /web link/);
  const cert = entryToForm("certifications", { ...blankEntry("certifications"), name: "AWS", issued: "2025-06", expires: "2024-01" });
  assert.match(validateEntry("certifications", cert, TODAY).expires, /before the issue date/);
});

test("forms round-trip entries, keeping text saved by older versions", () => {
  const entry = { ...blankEntry("projects"), id: "prj-1", name: "Planner", technologies: ["FastAPI", "React"], achievements: ["Used by my class"], legacy_text: "Old line" };
  const form = entryToForm("projects", entry);
  assert.equal(form.technologies, "FastAPI, React");
  assert.equal(form.achievements, "Used by my class");
  assert.deepEqual(formToEntry("projects", form), entry);
  assert.equal(entryChanged("projects", entry, form), false);
  assert.equal(entryChanged("projects", entry, { ...form, name: "Planner 2" }), true);
});

test("records are sent without unknown keys; placeholder ids become new ones", () => {
  const body = recordsBody("experience", [{ ...blankEntry("experience"), id: "legacy-exp-0", legacy_text: "Intern", extra: "x" }]);
  assert.deepEqual(Object.keys(body), ["experience_entries"]);
  assert.equal(body.experience_entries[0].id, null);
  assert.equal(body.experience_entries[0].legacy_text, "Intern");
  assert.ok(!("extra" in body.experience_entries[0]));
});

test("reorder and duplicate", () => {
  assert.deepEqual(moveItem(["a", "b", "c"], 0, 1), ["b", "a", "c"]);
  assert.deepEqual(moveItem(["a", "b"], 0, -1), ["a", "b"]);
  const copy = duplicateEntry({ id: "prj-1", name: "Planner", featured: true });
  assert.deepEqual(copy, { id: null, name: "Planner (copy)", featured: false });
});

test("skills: several at once, duplicates found regardless of case", () => {
  assert.deepEqual(splitTags("Python, SQL; docker\npython"), ["Python", "SQL", "docker"]);
  const result = parseSkillInput("python, Docker, Kubernetes", ["Python", "docker"]);
  assert.deepEqual(result.added, ["Kubernetes"]);
  assert.deepEqual(result.duplicates, ["python", "Docker"]);
});

test("skills are grouped, filtered and saved with chosen categories and notes", () => {
  const items = [
    { name: "Python", category: "programming_languages", note: "", chosen: false },
    { name: "Public speaking", category: "soft_skills", note: "Club talks", chosen: true },
    { name: "Elm", category: "other", note: "", chosen: false },
  ];
  assert.deepEqual(groupSkills(items).map((group) => group.value), ["programming_languages", "soft_skills", "other"]);
  assert.deepEqual(filterSkills(items, "club").map((item) => item.name), ["Public speaking"]);
  const body = skillsetBody(items, [{ name: "Hindi", note: "Conversational" }, { name: "English", note: "" }]);
  assert.deepEqual(body.skills, ["Python", "Public speaking", "Elm"]);
  assert.deepEqual(body.skill_details, { "Public speaking": { category: "soft_skills", note: "Club talks" } });
  assert.deepEqual(body.languages, ["Hindi", "English"]);
  assert.deepEqual(body.language_details, { Hindi: { note: "Conversational" } });
});

test("job preferences say honestly what each one does", () => {
  for (const field of SECTIONS.job_preferences.fields) {
    assert.ok(PREFERENCE_USE[field.key], field.key);
  }
  // Phase 3E: every preference is used by local matching (until 3E four were saved only).
  for (const field of SECTIONS.job_preferences.fields) {
    assert.equal(PREFERENCE_USE[field.key].tone, "used", field.key);
  }
  const keys = SECTIONS.job_preferences.fields.map((field) => field.key).join(" ");
  assert.doesNotMatch(keys, /visa|salary|relocat|gender|race|disab|veteran|travel/);
});

test("the identity section validates like the server", () => {
  const form = { name: "Jane Doe", preferred_name: "jane@example.org", headline: "", email: "nope", phone: "+44 20 7946 0958", city: "Pune", region: "", country: "India;", linkedin_url: "linkedin.com/in/x", github_url: "gitlab.com/x", portfolio_url: "", website_url: "javascript:x" };
  const errors = validateSection("identity", form);
  assert.deepEqual(Object.keys(errors).sort(), ["country", "email", "github_url", "preferred_name", "website_url"]);
  assert.ok(!errors.phone); // international numbers are fine
});

test("resume files: PDF only, at most 5 MB", () => {
  assert.match(checkResumeFile({ name: "cv.docx", type: "application/msword", size: 10 }), /Only PDF/);
  assert.match(checkResumeFile({ name: "cv.pdf", type: "application/pdf", size: 6 * 1024 * 1024 }), /6\.0 MB/);
  assert.match(checkResumeFile({ name: "cv.pdf", type: "application/pdf", size: 0 }), /empty/);
  assert.equal(checkResumeFile({ name: "CV.PDF", type: "", size: 1000 }), null);
  assert.equal(formatBytes(48213), "47 KB");
  assert.equal(formatBytes(null), "");
});

test("import review: defaults, keep/use/edit and an accurate summary", () => {
  const review = {
    fields: [
      { field: "email", current: "a@x.example", proposed: "b@x.example", recommended: false },
      { field: "name", current: "Jane", proposed: "Jane Q", recommended: true },
      { field: "projects", current: ["A"], proposed: [], recommended: false },
    ],
    skills: [{ skill: "Docker", action: "add", recommended: true }],
    items: { projects: [{ key: "projects-0", text: "New", recommended: true }, { key: "projects-1", text: "Dup", recommended: false }] },
  };
  review.fields.push({ field: "experience", current: ["A"], proposed: ["B"], recommended: true });
  review.items.experience = [];
  const choices = defaultImportChoices(review);
  // Record lists are never replaced as a whole from the review.
  assert.deepEqual(choices.fields, { email: "keep", name: "use", projects: "keep", experience: "keep" });

  choices.fields.email = "edit";
  choices.edits.email = "  mine@x.example ";
  choices.fields.projects = "use"; // record list: not offered, ignored
  const body = importDecisionBody(review, choices);
  assert.deepEqual(body, {
    accept_fields: ["name"],
    edited_fields: [{ field: "email", value: "mine@x.example" }],
    accept_skills: [{ skill: "Docker", action: "add" }],
    accept_items: [{ field: "projects", key: "projects-0" }],
  });
  assert.deepEqual(importSummary(body), ["1 field from the new resume", "1 edited by you", "1 new record", "1 skill change"]);
  assert.equal(wouldClear(review.fields[2]), true);
  assert.equal(wouldClear(review.fields[0]), false);
});

test("overview helpers", () => {
  assert.equal(initials("Jane Q Doe"), "JD");
  assert.equal(initials(""), "?");
  const steps = nextSteps({ items: [{ key: "a", label: "Phone", section: "personal", done: false }, { key: "b", label: "Name", section: "personal", done: true }] });
  assert.deepEqual(steps.map((step) => step.key), ["a"]);
  assert.equal(currentRole({ education_entries: [{ status: "in_progress", degree: "BSc", field_of_study: "CS", school: "Example U" }] }), "BSc in CS · Example U");
  assert.equal(currentRole({ education_entries: [{ status: "in_progress", degree: "BSc", school: "Example U", end: "2027-05" }] }), "BSc · Example U · expected May 2027");
  assert.equal(currentRole({ education_entries: [], experience_entries: [{ current: true, title: "TA", organization: "Lab" }] }), "TA · Lab");
  assert.deepEqual(changedLabels(["phone", "email"], { phone: "1", email: "a" }, { phone: "2", email: "a" }, { phone: "Phone" }), ["Phone"]);
  assert.deepEqual(summaryCounts("  two words "), { characters: 12, words: 2 });
});

test("the privacy facts name every contact detail as never sent", () => {
  const never = PRIVACY_FACTS.never.join(" ");
  for (const word of ["email", "phone", "LinkedIn", "GitHub", "website", "credential IDs", "Job preferences", "salary", "visa"]) {
    assert.ok(never.toLowerCase().includes(word.toLowerCase()), word);
  }
});

test("records already in the profile are never sent for adding", async () => {
  const { importDecisionBody, defaultImportChoices } = await import("./profileWorkspace.js");
  const review = { fields: [], skills: [], items: { projects: [
    { key: "p0", text: "New", match: null, recommended: true },
    { key: "p1", text: "Maybe", match: "possible", recommended: false },
    { key: "p2", text: "Same", match: "exact", recommended: false },
  ] } };
  const choices = defaultImportChoices(review);
  assert.deepEqual(importDecisionBody(review, choices).accept_items, [{ field: "projects", key: "p0" }]);
  const all = { ...choices, items: { "projects:p0": true, "projects:p1": true, "projects:p2": true } };
  assert.deepEqual(importDecisionBody(review, all).accept_items.map((item) => item.key), ["p0", "p1"]);
});

test("preference notes say what Discover really does with each field", async () => {
  const { PREFERENCE_USE } = await import("./profileWorkspace.js");
  assert.match(PREFERENCE_USE.employment_types.text, /Internship only adds "intern"/);
  assert.match(PREFERENCE_USE.employment_types.text, /Full-time only asks for full-time jobs and leaves internships out/);
  assert.match(PREFERENCE_USE.employment_types.text, /both or neither: no filter/);
  // Requirement preferences (by default flexible) mark a conflict, rank the job lower and never
  // hide it; the others only change the order. Phase 3G: "Preference conflict" stopped being a
  // label in Phase 3F, so the notes now say "marked as a conflict and ranked lower".
  for (const key of ["work_arrangements", "preferred_locations", "employment_types", "experience_level"]) {
    assert.match(PREFERENCE_USE[key].text, /marked as a conflict and ranked lower in Best match order - still shown/, key);
    assert.doesNotMatch(PREFERENCE_USE[key].text, /Preference conflict|Filtered out/, key);
  }
  for (const key of ["preferred_technologies", "preferred_industries"]) {
    assert.match(PREFERENCE_USE[key].text, /only changes the order/, key);
  }
  assert.match(PREFERENCE_USE.excluded_keywords.text, /never deleted/);
  assert.doesNotMatch(Object.values(PREFERENCE_USE).map((use) => use.text).join(" "), /skipped before|not used/i);
});

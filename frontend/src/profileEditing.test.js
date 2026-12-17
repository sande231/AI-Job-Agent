import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

import {
  SECTIONS,
  addSkill,
  canonicalSkill,
  checkUrl,
  completenessTone,
  decisionBody,
  defaultDecisions,
  displayValue,
  filterSuggestions,
  isDirty,
  isProfileConflict,
  removeSkill,
  serverFieldErrors,
  skillBadge,
  sourceBadge,
  toForm,
  toRequestBody,
  validateSection,
  withVersion,
} from "./profile.js";
import {
  LEAVE_MESSAGE,
  confirmLeave,
  hasUnsavedChanges,
  installBeforeUnload,
  registerUnsaved,
} from "./unsavedChanges.js";

const CATALOG = [
  { name: "Docker", aliases: [] },
  { name: "PostgreSQL", aliases: ["Postgres"] },
  { name: "Python", aliases: [] },
  { name: "PyTorch", aliases: [] },
  { name: "Kubernetes", aliases: ["K8s"] },
];

const PROFILE = {
  name: "Jane Doe",
  email: "jane@example.org",
  phone: null,
  location: "",
  linkedin_url: "https://linkedin.com/in/jane",
  github_url: null,
  portfolio_url: null,
  headline: null,
  career_goal: "Backend internship",
  education: "BS CS",
  expected_graduation: "2027-05",
  experience: ["Intern at Example"],
  projects: [],
  certifications: [],
  languages: ["English"],
  preferred_job_titles: ["Backend Intern"],
  employment_types: ["Internship"],
  preferred_locations: [],
  work_arrangements: ["Remote", "Hybrid"],
  preferred_industries: [],
};

const backendModels = readFileSync(new URL("../../backend/models/profile_edit.py", import.meta.url), "utf8");
const backendProfile = readFileSync(new URL("../../backend/services/candidate_profile.py", import.meta.url), "utf8");

function backendFields(className) {
  const start = backendModels.indexOf(`class ${className}(`);
  const end = backendModels.indexOf("@field_validator", start);
  return [...backendModels.slice(start, end).matchAll(/^ {4}(\w+): /gm)].map((m) => m[1]);
}

test("section fields match the backend models", () => {
  assert.deepEqual(SECTIONS.personal.fields.map((f) => f.key), backendFields("PersonalSection"));
  assert.deepEqual(SECTIONS.professional.fields.map((f) => f.key), backendFields("ProfessionalSection"));
  assert.deepEqual(SECTIONS.preferences.fields.map((f) => f.key), backendFields("PreferencesSection"));
  assert.ok(backendProfile.includes('"skills": ("skills",)'));
});

test("the requested fields are all editable", () => {
  const labels = Object.values(SECTIONS).flatMap((s) => s.fields.map((f) => f.label));
  for (const label of [
    "Full name", "Email", "Phone number", "Location", "LinkedIn URL", "GitHub URL", "Portfolio URL",
    "Professional headline", "Career objective", "Education", "Expected graduation",
    "Work experience", "Projects", "Certifications", "Languages (spoken)",
    "Preferred job titles", "Internship or full-time", "Preferred locations",
    "Remote, hybrid or onsite", "Preferred industries",
  ]) {
    assert.ok(labels.includes(label), label);
  }
});

test("no section has a sensitive field", () => {
  const keys = Object.values(SECTIONS).flatMap((s) => s.fields.map((f) => f.key)).join(" ");
  assert.doesNotMatch(keys, /visa|sponsor|authori|citizen|gender|race|ethnic|disab|veteran|salary|attest|criminal/);
});

test("form values round-trip into a complete request body", () => {
  const form = toForm("professional", PROFILE);
  assert.equal(form.experience, "Intern at Example");
  assert.equal(form.headline, "");

  form.projects = "  First project \n\n Second project ";
  form.headline = "   ";
  const body = toRequestBody("professional", form);

  assert.deepEqual(Object.keys(body), SECTIONS.professional.fields.map((f) => f.key));
  assert.deepEqual(body.projects, ["First project", "Second project"]);
  assert.equal(body.headline, null); // empty = clear
  assert.equal(body.expected_graduation, "2027-05");
});

test("choices keep the option order and drop unknown values", () => {
  const form = toForm("preferences", PROFILE);
  form.work_arrangements = ["Onsite", "Remote", "Moon"];
  assert.deepEqual(toRequestBody("preferences", form).work_arrangements, ["Remote", "Onsite"]);
});

test("isDirty only after a real change", () => {
  const form = toForm("personal", PROFILE);
  assert.equal(isDirty("personal", PROFILE, form), false);
  assert.equal(isDirty("personal", PROFILE, { ...form, name: " Jane Doe " }), false);
  assert.equal(isDirty("personal", PROFILE, { ...form, phone: "410 555 0100" }), true);
});

const VALID_PERSONAL = { ...toForm("personal", PROFILE) };

for (const [field, value, message] of [
  ["name", "", "Full name is required."],
  ["name", "jane@example.org", "Full name should be your name only, not contact details."],
  ["email", "", "Email is required."],
  ["email", "nope", "Email is not a valid email address."],
  ["phone", "123", "Phone number is not a valid phone number."],
  ["phone", "call me", "Phone number is not a valid phone number."],
  ["location", "a\nb", "Location must be a single line."],
  ["location", "x".repeat(101), "Location must be at most 100 characters."],
  ["linkedin_url", "javascript:alert(1)", "LinkedIn URL must be a web link (https://...)."],
  ["linkedin_url", "example.org/in/jane", "LinkedIn URL must be a linkedin.com link."],
  ["github_url", "gitlab.com/jane", "GitHub URL must be a github.com link."],
  ["portfolio_url", "not a link", "Portfolio URL must be a web link (https://...)."],
]) {
  test(`validation: ${field} = ${JSON.stringify(value).slice(0, 30)}`, () => {
    const errors = validateSection("personal", { ...VALID_PERSONAL, [field]: value });
    assert.deepEqual(errors, { [field]: message });
  });
}

test("valid personal values pass, optional fields may be empty", () => {
  assert.deepEqual(validateSection("personal", VALID_PERSONAL), {});
  assert.deepEqual(
    validateSection("personal", { ...VALID_PERSONAL, phone: "", location: "", linkedin_url: "", github_url: "github.com/jane", portfolio_url: "jane.dev" }),
    {},
  );
});

test("professional and preference validation", () => {
  const form = toForm("professional", PROFILE);
  const today = new Date(2026, 11, 15);
  assert.deepEqual(validateSection("professional", { ...form, expected_graduation: "May 2027" }, today), {
    expected_graduation: "Expected graduation must be a month like 2027-05.",
  });
  assert.ok(validateSection("professional", { ...form, expected_graduation: "2040-01" }, today).expected_graduation);
  assert.ok(validateSection("professional", { ...form, projects: "p".repeat(1001) }).projects);
  assert.ok(validateSection("professional", { ...form, languages: Array.from({ length: 21 }, (_, i) => `L${i}`).join("\n") }).languages);
  assert.deepEqual(validateSection("professional", { ...form, career_goal: "Line 1\nLine 2" }), {});
});

test("checkUrl adds https and checks hosts", () => {
  assert.equal(checkUrl("linkedin.com/in/jane", "linkedin"), null);
  assert.equal(checkUrl("https://www.linkedin.com/in/jane", "linkedin"), null);
  assert.equal(checkUrl("https://github.com/jane", "github"), null);
  assert.ok(checkUrl("data:text/html,hi"));
  assert.ok(checkUrl("https://linkedin.com.evil.example/x", "linkedin"));
});

test("server 422 details become inline messages", () => {
  const error = { details: [
    { field: "email", message: "is not a valid email address" },
    { field: "work_authorization", message: "Extra inputs are not permitted" },
  ] };
  assert.deepEqual(serverFieldErrors(error, "personal"), { email: "Email is not a valid email address." });
  assert.deepEqual(serverFieldErrors({ details: [{ field: "skills.3", message: "too long" }] }, "skills"), { skills: "Skills too long." });
  assert.deepEqual(serverFieldErrors(null, "personal"), {});
});

test("source badges distinguish resume, manual, cleared and missing", () => {
  assert.deepEqual(sourceBadge("resume", "x"), { label: "From resume", tone: "resume" });
  assert.deepEqual(sourceBadge("manual", "x"), { label: "Entered by you", tone: "manual" });
  assert.deepEqual(sourceBadge("manual", null), { label: "Cleared by you", tone: "cleared" });
  assert.deepEqual(sourceBadge("manual", []), { label: "Cleared by you", tone: "cleared" });
  assert.deepEqual(sourceBadge(null, null), { label: "Missing", tone: "missing" });
});

test("skills: canonical names, no duplicates, clear errors", () => {
  assert.equal(canonicalSkill(" postgres ", CATALOG), "PostgreSQL");
  assert.equal(canonicalSkill("k8s", CATALOG), "Kubernetes");
  assert.equal(canonicalSkill("My  Engine", CATALOG), "My Engine");

  let result = addSkill(["Python"], "postgres", CATALOG);
  assert.deepEqual(result, { skills: ["Python", "PostgreSQL"], error: null });
  result = addSkill(result.skills, "PostgreSQL", CATALOG);
  assert.equal(result.error, "PostgreSQL is already in your skills.");
  assert.equal(addSkill(["Python"], "python", CATALOG).error, "Python is already in your skills.");
  assert.equal(addSkill([], "   ", CATALOG).error, "Type a skill first.");
  assert.match(addSkill([], "x".repeat(51), CATALOG).error, /at most 50/);
  assert.match(addSkill(Array.from({ length: 100 }, (_, i) => `S${i}`), "New", CATALOG).error, /at most 100/);
  assert.deepEqual(removeSkill(["Python", "Docker"], "docker"), ["Python"]);
});

test("skill suggestions search names and aliases", () => {
  assert.deepEqual(filterSuggestions(CATALOG, "py", []), ["Python", "PyTorch"]);
  assert.deepEqual(filterSuggestions(CATALOG, "py", ["Python"]), ["PyTorch"]);
  assert.deepEqual(filterSuggestions(CATALOG, "postg", []), ["PostgreSQL"]);
  assert.deepEqual(filterSuggestions(CATALOG, "k8", []), ["Kubernetes"]);
  assert.deepEqual(filterSuggestions(CATALOG, "", []), []);
  assert.deepEqual(filterSuggestions(CATALOG, "er", [], 1).length, 1);
});

test("skill badges show who confirmed the skill", () => {
  assert.equal(skillBadge({ source: "resume", in_resume: true }).label, "From resume");
  assert.equal(skillBadge({ source: "manual", in_resume: true }).label, "Added by you");
  assert.equal(skillBadge({ source: "manual", in_resume: false }).label, "Added by you - not in resume");
  // A skill an older version detected by mistake is flagged, not hidden.
  assert.deepEqual(skillBadge({ source: "resume", in_resume: false }), { label: "Not found in resume - please check", short: "Check", tone: "check" });
  assert.equal(skillBadge({ source: "manual", in_resume: false }).short, "You · not in resume");
});

test("re-upload review: only recommended changes start ticked", () => {
  const changes = {
    fields: [
      { field: "email", recommended: false },
      { field: "name", recommended: true },
    ],
    skills: [
      { skill: "Docker", action: "add", recommended: true },
      { skill: "React", action: "add", recommended: false },
      { skill: "SQL", action: "remove", recommended: true },
    ],
  };
  const decisions = defaultDecisions(changes);

  assert.deepEqual(decisionBody(changes, decisions), {
    accept_fields: ["name"],
    accept_skills: [{ skill: "Docker", action: "add" }, { skill: "SQL", action: "remove" }],
  });

  decisions.fields.email = true;
  decisions.skills["remove:SQL"] = false;
  assert.deepEqual(decisionBody(changes, decisions).accept_fields, ["email", "name"]);
  assert.deepEqual(decisionBody(changes, decisions).accept_skills, [{ skill: "Docker", action: "add" }]);
  assert.deepEqual(decisionBody(null, { fields: {}, skills: {} }), { accept_fields: [], accept_skills: [] });
});

test("display helpers", () => {
  assert.equal(displayValue(null), "(empty)");
  assert.equal(displayValue(["a", "b"]), "a; b");
  assert.equal(completenessTone(90), "good");
  assert.equal(completenessTone(60), "fair");
  assert.equal(completenessTone(10), "low");
});

test("unsaved changes: leaving asks only when needed", () => {
  const asked = [];
  const confirm = (message) => { asked.push(message); return false; };

  assert.equal(confirmLeave(confirm), true);
  assert.deepEqual(asked, []);

  let dirty = true;
  const unregister = registerUnsaved("test-section", () => dirty);
  assert.equal(hasUnsavedChanges(), true);
  assert.equal(confirmLeave(confirm), false);
  assert.deepEqual(asked, [LEAVE_MESSAGE]);
  assert.equal(confirmLeave(() => true), true);

  dirty = false;
  assert.equal(confirmLeave(confirm), true);
  dirty = true;
  unregister();
  assert.equal(hasUnsavedChanges(), false);

  registerUnsaved("broken", () => { throw new Error("x"); });
  assert.equal(hasUnsavedChanges(), false);
});

test("reload warning is installed once and follows the registry", () => {
  const listeners = [];
  const target = { addEventListener: (name, fn) => listeners.push({ name, fn }) };

  assert.equal(installBeforeUnload(target), true);
  assert.equal(installBeforeUnload(target), false);
  assert.equal(listeners[0].name, "beforeunload");

  const fire = () => {
    const event = { prevented: false, preventDefault() { this.prevented = true; } };
    listeners[0].fn(event);
    return event.prevented;
  };

  assert.equal(fire(), false);
  const unregister = registerUnsaved("reload-test", () => true);
  assert.equal(fire(), true);
  unregister();
});


// ---------------------------------------------------------
// Edits name the version they started from (two tabs)
// ---------------------------------------------------------

test("edits carry the version they started from", () => {
  assert.equal(withVersion("/profile/sections/personal", 7), "/profile/sections/personal?expected_version=7");
  assert.equal(withVersion("/x", 0), "/x?expected_version=0");
  // Anything odd becomes 0: the server then refuses unless the profile is new.
  for (const bad of [undefined, null, -1, 1.5, "3"]) {
    assert.equal(withVersion("/x", bad), "/x?expected_version=0");
  }
});

test("a conflict is recognized by its error code only", () => {
  assert.equal(isProfileConflict({ code: "profile_changed_elsewhere", status: 409 }), true);
  assert.equal(isProfileConflict({ code: "resume_import_not_pending", status: 409 }), false);
  assert.equal(isProfileConflict(null), false);
});

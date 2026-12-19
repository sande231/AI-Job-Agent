// The redesigned Profile & Resume workspace (Phase 2F): sections,
// structured records, skills by category, the resume import review and
// what the privacy section says. Pure helpers - no browser storage.
//
// Validation mirrors backend/models/profile_records.py; the server always
// checks again and its messages are shown too.

import { MONTH_RE, monthLabel } from "./months.js";
import { checkUrl, skillKey } from "./profile.js";

export const PROFILE_SECTIONS = [
  { id: "overview", label: "Overview" },
  { id: "personal", label: "Personal information" },
  { id: "summary", label: "Professional summary" },
  { id: "education", label: "Education" },
  { id: "experience", label: "Experience" },
  { id: "projects", label: "Projects" },
  { id: "skills", label: "Skills" },
  { id: "certifications", label: "Certifications & achievements" },
  { id: "preferences", label: "Job preferences" },
  { id: "resume", label: "Resume" },
  { id: "evidence", label: "Resume understanding" },
  { id: "privacy", label: "Privacy & data use" },
];

const SECTION_IDS = new Set(PROFILE_SECTIONS.map((section) => section.id));

export function sanitizeProfileSection(id) {
  return SECTION_IDS.has(id) ? id : "overview";
}

// Completeness items name the section that fixes them.
export function sectionLabel(id) {
  return PROFILE_SECTIONS.find((section) => section.id === id)?.label || "Overview";
}

// ---------------------------------------------------------------- months

export { monthLabel };

export function currentMonth(today = new Date()) {
  return `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, "0")}`;
}

export function periodLabel(start, end, { current = false, openWord = "Present" } = {}) {
  const first = monthLabel(start);
  const last = current ? openWord : monthLabel(end);
  if (first && last && first === last) return first;
  if (first && last) return `${first} – ${last}`;
  return first ? `From ${first}` : last;
}

function checkMonth(value, today) {
  if (!value) return null;
  const match = MONTH_RE.exec(value);
  if (!match) return "must be a month like 2027-05";
  const year = Number(match[1]);
  if (year < 1950 || year > today.getFullYear() + 10) return "is not a realistic year";
  return null;
}

// ---------------------------------------------------------------- records

export const EDUCATION_STATUSES = [
  { value: "in_progress", label: "In progress" },
  { value: "completed", label: "Completed" },
  { value: "not_completed", label: "Not completed" },
];

export const EXPERIENCE_TYPES = [
  { value: "full_time", label: "Full-time" },
  { value: "part_time", label: "Part-time" },
  { value: "internship", label: "Internship" },
  { value: "research", label: "Research" },
  { value: "teaching_assistant", label: "Teaching assistant" },
  { value: "volunteer", label: "Volunteer" },
  { value: "freelance", label: "Freelance" },
  { value: "other", label: "Other" },
];

export const WORK_SETTINGS = [
  { value: "onsite", label: "On-site" },
  { value: "remote", label: "Remote" },
  { value: "hybrid", label: "Hybrid" },
];

export const PROJECT_CATEGORIES = [
  { value: "academic", label: "Academic" },
  { value: "personal", label: "Personal" },
  { value: "hackathon", label: "Hackathon" },
  { value: "research", label: "Research" },
  { value: "open_source", label: "Open source" },
  { value: "work", label: "Work" },
  { value: "volunteer", label: "Volunteer" },
  { value: "other", label: "Other" },
];

export const TEAM_SIZES = [
  { value: "individual", label: "Individual" },
  { value: "team", label: "Team" },
];

export const CERTIFICATION_KINDS = [
  { value: "certification", label: "Certification" },
  { value: "award", label: "Award or honor" },
];

const optionLabel = (options, value) => options.find((option) => option.value === value)?.label || "";

// kind: text | textarea | month | select | lines | tags | url | checkbox
export const RECORD_KINDS = {
  education: {
    section: "education",
    column: "education_entries",
    noun: "education entry",
    addLabel: "Add education",
    limit: 20,
    description: "Schools and qualifications, finished or in progress. An unfinished degree is never shown as completed.",
    fields: [
      { key: "school", label: "School or institution", kind: "text", max: 150 },
      { key: "degree", label: "Degree or qualification", kind: "text", max: 120, placeholder: "e.g. Bachelor of Science" },
      { key: "field_of_study", label: "Major or field of study", kind: "text", max: 120 },
      { key: "minor", label: "Minor", kind: "text", max: 120, optional: true },
      { key: "location", label: "Location", kind: "text", max: 100, optional: true },
      { key: "status", label: "Status", kind: "select", options: EDUCATION_STATUSES },
      { key: "start", label: "Start", kind: "month", optional: true },
      { key: "end", label: "Graduation (expected or actual)", kind: "month", optional: true },
      { key: "grade", label: "GPA or grade", kind: "text", max: 40, optional: true, placeholder: "e.g. 3.6, 85%, First Class" },
      { key: "grade_scale", label: "Grade scale", kind: "text", max: 40, optional: true, placeholder: "e.g. 4.0, 100, UK classification" },
      { key: "coursework", label: "Relevant coursework", kind: "lines", maxItems: 40, maxItem: 100, optional: true, help: "One course per line." },
      { key: "honors", label: "Honors", kind: "lines", maxItems: 20, maxItem: 200, optional: true, help: "One per line, e.g. Dean's List." },
      { key: "description", label: "Notes", kind: "textarea", max: 2000, optional: true },
    ],
    title: (entry) => entry.school || entry.degree || entry.field_of_study || entry.legacy_text || "Education",
    subtitle: (entry) => [entry.degree, entry.field_of_study && `in ${entry.field_of_study}`].filter(Boolean).join(" "),
    meta: (entry) => {
      const status = entry.status === "in_progress" && entry.end
        ? `Expected ${monthLabel(entry.end)}`
        : entry.status === "completed"
          ? entry.end ? `Completed ${monthLabel(entry.end)}` : "Completed"
          : optionLabel(EDUCATION_STATUSES, entry.status);
      return [status, entry.grade && `GPA/grade ${entry.grade}${entry.grade_scale ? ` / ${entry.grade_scale}` : ""}`].filter(Boolean);
    },
  },
  experience: {
    section: "experience",
    column: "experience_entries",
    noun: "experience entry",
    addLabel: "Add experience",
    limit: 30,
    description: "Jobs, internships, research, teaching, volunteering or freelance work. Optional - projects count just as much for completeness.",
    fields: [
      { key: "title", label: "Position", kind: "text", max: 120 },
      { key: "organization", label: "Organization", kind: "text", max: 150 },
      { key: "employment_type", label: "Type", kind: "select", options: EXPERIENCE_TYPES },
      { key: "location", label: "Location", kind: "text", max: 100, optional: true },
      { key: "work_setting", label: "On-site, remote or hybrid", kind: "select", options: WORK_SETTINGS, optional: true },
      { key: "start", label: "Start", kind: "month", optional: true },
      { key: "current", label: "I currently work here", kind: "checkbox" },
      { key: "end", label: "End", kind: "month", optional: true, hiddenWhen: (form) => form.current },
      { key: "summary", label: "Responsibilities", kind: "textarea", max: 3000, optional: true },
      { key: "achievements", label: "Achievements", kind: "lines", maxItems: 20, maxItem: 300, optional: true, help: "One per line. Only real results - numbers only if you can back them up." },
      { key: "skills", label: "Skills used", kind: "tags", maxItems: 30, maxItem: 50, optional: true, help: "Separate with commas." },
    ],
    title: (entry) => entry.title || entry.organization || entry.legacy_text || "Experience",
    subtitle: (entry) => (entry.title ? entry.organization : ""),
    meta: (entry) => [optionLabel(EXPERIENCE_TYPES, entry.employment_type), periodLabel(entry.start, entry.end, { current: entry.current }), optionLabel(WORK_SETTINGS, entry.work_setting)].filter(Boolean),
  },
  projects: {
    section: "projects",
    column: "project_entries",
    noun: "project",
    addLabel: "Add project",
    limit: 30,
    description: "Class, personal, hackathon, research or open-source projects. Used for matching, application answers and interview practice.",
    fields: [
      { key: "name", label: "Project name", kind: "text", max: 150 },
      { key: "category", label: "Category", kind: "select", options: PROJECT_CATEGORIES, optional: true },
      { key: "team", label: "Individual or team", kind: "select", options: TEAM_SIZES, optional: true },
      { key: "description", label: "What it is", kind: "textarea", max: 2000, optional: true },
      { key: "role", label: "Your part", kind: "textarea", max: 1000, optional: true, help: "What you personally did - especially in a team project." },
      { key: "technologies", label: "Technologies", kind: "tags", maxItems: 30, maxItem: 50, optional: true, help: "Separate with commas." },
      { key: "start", label: "Start", kind: "month", optional: true },
      { key: "end", label: "End", kind: "month", optional: true },
      { key: "repo_url", label: "Repository link", kind: "url", optional: true, placeholder: "github.com/you/project" },
      { key: "demo_url", label: "Demo link", kind: "url", optional: true },
      { key: "achievements", label: "Results", kind: "lines", maxItems: 20, maxItem: 300, optional: true, help: "One per line. Add numbers only if you measured them." },
      { key: "featured", label: "Feature this project", kind: "checkbox" },
    ],
    title: (entry) => entry.name || entry.legacy_text || "Project",
    subtitle: (entry) => optionLabel(PROJECT_CATEGORIES, entry.category),
    meta: (entry) => [optionLabel(TEAM_SIZES, entry.team), periodLabel(entry.start, entry.end)].filter(Boolean),
  },
  certifications: {
    section: "certifications",
    column: "certification_entries",
    noun: "certification or award",
    addLabel: "Add certification or award",
    limit: 50,
    description: "Certifications, awards and honors. Shown as you entered them - nothing is checked with the issuer.",
    fields: [
      { key: "kind", label: "Type", kind: "select", options: CERTIFICATION_KINDS, required: true },
      { key: "name", label: "Name", kind: "text", max: 200 },
      { key: "issuer", label: "Issuer", kind: "text", max: 150, optional: true },
      { key: "issued", label: "Issued", kind: "month", optional: true },
      { key: "expires", label: "Expires", kind: "month", optional: true },
      { key: "credential_url", label: "Credential link", kind: "url", optional: true },
      { key: "credential_id", label: "Credential ID", kind: "text", max: 100, optional: true, help: "Optional. Never sent to the AI." },
    ],
    title: (entry) => entry.name || entry.legacy_text || "Certification",
    subtitle: (entry) => entry.issuer || "",
    meta: (entry) => [optionLabel(CERTIFICATION_KINDS, entry.kind), entry.issued && `Issued ${monthLabel(entry.issued)}`, entry.expires && `Expires ${monthLabel(entry.expires)}`].filter(Boolean),
  },
};

const LIST_KINDS = new Set(["lines", "tags"]);

export function blankEntry(kind) {
  const entry = { id: null, legacy_text: null };
  for (const field of RECORD_KINDS[kind].fields) {
    entry[field.key] = LIST_KINDS.has(field.kind) ? [] : field.kind === "checkbox" ? false : null;
  }
  if (kind === "certifications") entry.kind = "certification";
  return entry;
}

// Form values: lists as one item per line (tags: comma separated).
// An entry saved by an older version only has its original line; that
// line goes into the description box so nothing is lost when editing.
export function entryToForm(kind, entry) {
  const form = { id: entry?.id || null };
  const config = RECORD_KINDS[kind];
  const source = { ...blankEntry(kind), ...(entry || {}) };

  for (const field of config.fields) {
    const value = source[field.key];
    if (field.kind === "lines") form[field.key] = (value || []).join("\n");
    else if (field.kind === "tags") form[field.key] = (value || []).join(", ");
    else if (field.kind === "checkbox") form[field.key] = Boolean(value);
    else form[field.key] = value ?? "";
  }

  form.legacy_text = source.legacy_text || "";
  return form;
}

export function splitTags(text) {
  const seen = new Set();
  const result = [];
  for (const part of String(text ?? "").split(/[,;\n]/)) {
    const item = part.trim().replace(/\s+/g, " ");
    if (item && !seen.has(skillKey(item))) {
      seen.add(skillKey(item));
      result.push(item);
    }
  }
  return result;
}

const splitLines = (text) => String(text ?? "").split("\n").map((line) => line.trim()).filter(Boolean);

export function formToEntry(kind, form) {
  const entry = { id: form.id || null, legacy_text: form.legacy_text?.trim() || null };
  for (const field of RECORD_KINDS[kind].fields) {
    const value = form[field.key];
    if (field.kind === "lines") entry[field.key] = splitLines(value);
    else if (field.kind === "tags") entry[field.key] = splitTags(value);
    else if (field.kind === "checkbox") entry[field.key] = Boolean(value);
    else entry[field.key] = String(value ?? "").trim() || null;
  }
  if (kind === "experience" && entry.current) entry.end = null;
  if (kind === "certifications" && !entry.kind) entry.kind = "certification";
  return entry;
}

// {field: message}; "_entry" for problems with the whole entry.
export function validateEntry(kind, form, today = new Date()) {
  const config = RECORD_KINDS[kind];
  const errors = {};
  const entry = formToEntry(kind, form);

  for (const field of config.fields) {
    if (field.hiddenWhen?.(form)) continue;
    const value = form[field.key];
    let message = null;

    if (LIST_KINDS.has(field.kind)) {
      const items = field.kind === "tags" ? splitTags(value) : splitLines(value);
      if (items.length > field.maxItems) message = `can have at most ${field.maxItems} items`;
      else if (items.some((item) => item.length > field.maxItem)) message = `items must be at most ${field.maxItem} characters`;
    } else if (field.kind === "month") {
      message = checkMonth(String(value ?? "").trim(), today);
    } else if (field.kind === "url") {
      const text = String(value ?? "").trim();
      message = text ? checkUrl(text) : null;
    } else if (field.kind === "text" || field.kind === "textarea") {
      const text = String(value ?? "").trim();
      if (field.max && text.length > field.max) message = `must be at most ${field.max} characters`;
      else if (field.kind === "text" && /[\r\n]/.test(text)) message = "must be a single line";
    }

    if (message) errors[field.key] = `${field.label} ${message}.`;
  }

  const now = currentMonth(today);
  const has = (key) => Boolean(entry[key]);

  if (kind === "education") {
    if (!has("school") && !has("degree") && !has("field_of_study") && !has("legacy_text") && !has("description")) errors._entry = "Add at least the school or the qualification.";
    if (entry.start && entry.end && entry.end < entry.start && !errors.end) errors.end = "The graduation date is before the start date.";
    if (entry.status === "completed" && entry.end && entry.end > now && !errors.status) errors.status = "A completed qualification cannot end in the future - choose In progress instead.";
  }

  if (kind === "experience") {
    if (!has("title") && !has("organization") && !has("legacy_text")) errors._entry = "Add at least the position or the organization.";
    if (!entry.current && entry.start && entry.end && entry.end < entry.start && !errors.end) errors.end = "The end date is before the start date.";
    if (!entry.current && entry.end && entry.end > now && !errors.end) errors.end = "The end date is in the future - tick I currently work here instead.";
  }

  if (kind === "projects") {
    if (!has("name") && !has("legacy_text") && !has("description")) errors.name = "Project name is required.";
    if (entry.start && entry.end && entry.end < entry.start && !errors.end) errors.end = "The end date is before the start date.";
  }

  if (kind === "certifications") {
    if (!has("name") && !has("legacy_text")) errors.name = "Name is required.";
    if (entry.issued && entry.expires && entry.expires < entry.issued && !errors.expires) errors.expires = "The expiry date is before the issue date.";
  }

  return errors;
}

export function entryChanged(kind, entry, form) {
  return JSON.stringify(formToEntry(kind, form)) !== JSON.stringify(formToEntry(kind, entryToForm(kind, entry)));
}

// Entries in the shape the server expects (no unknown keys).
export function recordsBody(kind, entries) {
  const keys = ["id", "legacy_text", ...RECORD_KINDS[kind].fields.map((field) => field.key)];
  return {
    [RECORD_KINDS[kind].column]: entries.map((entry) => {
      const clean = {};
      for (const key of keys) clean[key] = entry[key] ?? (LIST_KINDS.has(RECORD_KINDS[kind].fields.find((f) => f.key === key)?.kind) ? [] : null);
      if (typeof clean.id === "string" && clean.id.startsWith("legacy-")) clean.id = null;
      return clean;
    }),
  };
}

export function moveItem(list, index, offset) {
  const target = index + offset;
  if (target < 0 || target >= list.length) return list;
  const next = [...list];
  [next[index], next[target]] = [next[target], next[index]];
  return next;
}

export function duplicateEntry(entry) {
  const copy = { ...entry, id: null };
  if ("name" in copy && copy.name) copy.name = `${copy.name} (copy)`.slice(0, 150);
  if ("featured" in copy) copy.featured = false;
  return copy;
}

// ---------------------------------------------------------------- skills

export const SKILL_CATEGORIES = [
  { value: "programming_languages", label: "Programming languages" },
  { value: "frameworks", label: "Frameworks & libraries" },
  { value: "databases", label: "Databases" },
  { value: "cloud_devops", label: "Cloud & DevOps" },
  { value: "data_ml", label: "Data & machine learning" },
  { value: "tools", label: "Tools" },
  { value: "soft_skills", label: "Soft skills" },
  { value: "other", label: "Other" },
];

export function groupSkills(items) {
  return SKILL_CATEGORIES.map((category) => ({
    ...category,
    skills: items.filter((item) => (item.category || "other") === category.value),
  })).filter((group) => group.skills.length > 0);
}

export function filterSkills(items, query) {
  const q = skillKey(query);
  return q ? items.filter((item) => skillKey(item.name).includes(q) || skillKey(item.note || "").includes(q)) : items;
}

// "Python, SQL; Docker" -> names to add, plus the ones already listed.
export function parseSkillInput(text, existing, canonical = (name) => name) {
  const have = new Set(existing.map(skillKey));
  const added = [];
  const duplicates = [];
  const tooLong = [];

  for (const raw of splitTags(text)) {
    const name = canonical(raw);
    if (name.length > 50) tooLong.push(name);
    else if (have.has(skillKey(name))) duplicates.push(name);
    else {
      have.add(skillKey(name));
      added.push(name);
    }
  }

  return { added, duplicates, tooLong };
}

export function skillsetBody(items, languages) {
  return {
    skills: items.map((item) => item.name),
    skill_details: Object.fromEntries(
      items.filter((item) => item.chosen || item.note).map((item) => [item.name, { category: item.category || "other", note: item.note?.trim() || null }])
    ),
    languages: languages.map((item) => item.name),
    language_details: Object.fromEntries(languages.filter((item) => item.note?.trim()).map((item) => [item.name, { note: item.note.trim() }])),
  };
}

// ---------------------------------------------------------------- preferences

export const EXPERIENCE_LEVELS = [
  { value: "student", label: "Student" },
  { value: "entry", label: "Entry level" },
  { value: "early_career", label: "Early career (1-3 years)" },
  { value: "mid", label: "Mid level" },
  { value: "senior", label: "Senior" },
];

// What each preference really does today (search: services/job_preferences.py;
// matching: services/job_matching.py, Phase 3E). Matching runs on this
// server without AI; preferences are never sent to the AI. "Requirement"
// preferences give a job the label "Preference conflict" when the
// posting clearly conflicts; the others only change the order. No job
// is ever hidden or deleted because of a preference.
// What matching does with each preference. Phase 3G: the four fields
// with a choice (flexible or strict, exclude or warn) describe the choice
// currently selected, so the note changes as soon as the choice does.
// "Preference conflict" is no longer a label (Phase 3F): a flexible
// conflict is marked and ranked lower, a strict one is filtered out.
const FLEXIBLE_NOTE =
  "is marked as a conflict and ranked lower in Best match order - still shown. One step lower per conflict; its exact place depends on your other jobs.";
const STRICT_NOTE =
  "moves to Other saved > Filtered out - kept, never deleted. A posting that does not say stays in your results, shown as unknown.";

const SEARCH_USE = {
  employment_types:
    "Searched by Discover: Internship only adds \"intern\" to each searched title; Full-time only asks for full-time jobs and leaves internships out; both or neither: no filter.",
  preferred_locations: "Searched by Discover.",
  work_arrangements: "Remote adds a remote search.",
};
const MATCH_SUBJECT = {
  employment_types: "a posting that clearly says another type",
  preferred_locations: "a job clearly elsewhere (remote jobs limited to a place are checked against it)",
  work_arrangements: "a posting that names only an arrangement you did not choose",
};

export function preferenceUse(key, modes = {}) {
  if (MATCH_SUBJECT[key]) {
    const strict = modes[key] === "only";
    return {
      tone: "used",
      text: `${SEARCH_USE[key]} In matching (${strict ? "strict" : "flexible"}): ${MATCH_SUBJECT[key]} ${strict ? STRICT_NOTE : FLEXIBLE_NOTE}`,
    };
  }
  if (key === "excluded_keywords") {
    return modes[key] === "warn"
      ? { tone: "used", text: "In matching (warn): a job whose title or description contains one of these stays in your results, marked with a warning and ranked lower - never deleted." }
      : { tone: "used", text: "In matching (exclude): a job whose title or description contains one of these moves to Other saved > Filtered out and is marked - never deleted, and you can still open it." };
  }
  return PREFERENCE_USE[key];
}

export const PREFERENCE_USE = {
  preferred_job_titles: { tone: "used", text: "Searched by Discover (up to the search limit; with none, default internship searches). In matching, a job whose title is one of these comes earlier in the list." },
  employment_types: null,
  preferred_locations: null,
  work_arrangements: null,
  preferred_industries: { tone: "used", text: "In matching, only changes the order: a job in one of these industries comes earlier. Does not change the search." },
  experience_level: { tone: "used", text: `In matching (always flexible): a job clearly above, or well below, the level you choose ${FLEXIBLE_NOTE} With no level chosen, internships stay open to experienced people.` },
  preferred_technologies: { tone: "used", text: "In matching, only changes the order: a job that asks for one of these comes earlier." },
  excluded_keywords: null,
  career_areas: { tone: "used", text: "In matching, the career areas you are aiming for. They take priority over the areas your resume suggests, so a career change is respected." },
};
// The notes for the default choices (flexible; exclude keywords).
for (const key of Object.keys(PREFERENCE_USE)) {
  if (PREFERENCE_USE[key] === null) PREFERENCE_USE[key] = preferenceUse(key, {});
}

// ---------------------------------------------------------------- resume

export const MAX_RESUME_BYTES = 5 * 1024 * 1024;

export function formatBytes(size) {
  if (!Number.isFinite(size) || size < 0) return "";
  if (size < 1024) return `${size} bytes`;
  if (size < 1024 * 1024) return `${Math.round(size / 1024)} KB`;
  return `${(size / (1024 * 1024)).toFixed(1)} MB`;
}

// Checked again on the server (type, real contents and size).
export function checkResumeFile(file) {
  if (!file) return "Choose a PDF file first.";
  const name = String(file.name || "").toLowerCase();
  if (file.type !== "application/pdf" && !name.endsWith(".pdf")) return "Only PDF files can be read. Export your resume as a PDF and try again.";
  if (file.size > MAX_RESUME_BYTES) return `This file is ${formatBytes(file.size)}. The limit is 5 MB - export a smaller PDF.`;
  if (file.size === 0) return "This file is empty.";
  return null;
}

export function resumeStatus(resume) {
  if (!resume?.has_text) return { tone: "missing", label: "No resume text" };
  if ((resume.words || 0) < 50) return { tone: "warning", label: "Very little text found" };
  return { tone: "ok", label: "Text extracted" };
}

// ---------------------------------------------------------------- import review

// Per field: "keep" | "use" | "edit" (edit only for contact fields).
export const EDITABLE_IMPORT_FIELDS = new Set(["name", "email", "phone", "linkedin_url", "github_url", "portfolio_url"]);

// Records (education, experience, projects) are offered one by one as new
// entries, never as a replacement of the whole list.
export function reviewFields(review) {
  const items = review?.items || {};
  return (review?.fields || []).filter((change) => !(change.field in items));
}

export const IMPORT_FIELD_LABELS = {
  name: "Full name",
  email: "Email",
  phone: "Phone",
  location: "Location",
  linkedin_url: "LinkedIn",
  github_url: "GitHub",
  portfolio_url: "Portfolio",
  education: "Education",
  experience: "Experience",
  projects: "Projects",
  skills: "Skills",
};

export function defaultImportChoices(review) {
  const shown = new Set(reviewFields(review).map((change) => change.field));
  return {
    fields: Object.fromEntries((review?.fields || []).map((change) => [change.field, shown.has(change.field) && change.recommended ? "use" : "keep"])),
    edits: {},
    skills: Object.fromEntries((review?.skills || []).map((change) => [`${change.action}:${change.skill}`, Boolean(change.recommended)])),
    items: Object.fromEntries(
      Object.entries(review?.items || {}).flatMap(([kind, items]) => items.map((item) => [`${kind}:${item.key}`, Boolean(item.recommended)]))
    ),
  };
}

export function importDecisionBody(review, choices) {
  const fields = reviewFields(review);
  return {
    accept_fields: fields.filter((change) => choices.fields[change.field] === "use").map((change) => change.field),
    edited_fields: fields
      .filter((change) => choices.fields[change.field] === "edit" && EDITABLE_IMPORT_FIELDS.has(change.field))
      .map((change) => ({ field: change.field, value: String(choices.edits[change.field] ?? "").trim() || null })),
    accept_skills: (review?.skills || [])
      .filter((change) => choices.skills[`${change.action}:${change.skill}`])
      .map((change) => ({ skill: change.skill, action: change.action })),
    // Records already in the profile ("exact") are never sent.
    accept_items: Object.entries(review?.items || {}).flatMap(([kind, items]) =>
      items.filter((item) => item.match !== "exact" && choices.items[`${kind}:${item.key}`]).map((item) => ({ field: kind, key: item.key }))
    ),
  };
}

export function importSummary(body) {
  const parts = [];
  if (body.accept_fields.length) parts.push(`${body.accept_fields.length} field${body.accept_fields.length === 1 ? "" : "s"} from the new resume`);
  if (body.edited_fields.length) parts.push(`${body.edited_fields.length} edited by you`);
  if (body.accept_items.length) parts.push(`${body.accept_items.length} new record${body.accept_items.length === 1 ? "" : "s"}`);
  if (body.accept_skills.length) parts.push(`${body.accept_skills.length} skill change${body.accept_skills.length === 1 ? "" : "s"}`);
  return parts;
}

// A change that would empty a saved value is never pre-selected (the
// server does not propose it either); shown for clarity.
export function wouldClear(change) {
  const empty = (value) => value == null || value === "" || (Array.isArray(value) && value.length === 0);
  return !empty(change.current) && empty(change.proposed);
}

// ---------------------------------------------------------------- overview

// Next steps from the completeness items (missing first, then optional).
export function nextSteps(completeness, limit = 4) {
  const missing = (completeness?.items || []).filter((item) => !item.done);
  return missing.slice(0, limit).map((item) => ({ key: item.key, label: item.label, section: item.section, why: item.why }));
}

export function initials(name) {
  const parts = String(name || "").trim().split(/\s+/).filter(Boolean);
  if (!parts.length) return "?";
  return (parts[0][0] + (parts.length > 1 ? parts[parts.length - 1][0] : "")).toUpperCase();
}

export function currentRole(profile) {
  const education = (profile?.education_entries || []).find((entry) => entry.status === "in_progress");
  if (education) {
    const what = [education.degree, education.field_of_study && `in ${education.field_of_study}`].filter(Boolean).join(" ");
    const expected = monthLabel(education.end);
    return [what || "Student", education.school, expected && `expected ${expected}`].filter(Boolean).join(" · ");
  }
  const job = (profile?.experience_entries || []).find((entry) => entry.current);
  if (job) return [job.title, job.organization].filter(Boolean).join(" · ");
  return "";
}

export function formatUpdated(value, now = new Date()) {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  const days = Math.floor((now - date) / 86400000);
  if (days <= 0) return "today";
  if (days === 1) return "yesterday";
  if (days < 30) return `${days} days ago`;
  return date.toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" });
}

// Labels of fields that differ between two versions (after a conflict).
export function changedLabels(keys, before, after, labels = {}) {
  return keys.filter((key) => JSON.stringify(before?.[key] ?? null) !== JSON.stringify(after?.[key] ?? null)).map((key) => labels[key] || key);
}

// ---------------------------------------------------------------- summary

export const SUMMARY_MAX = 2000;

export function summaryCounts(text) {
  const value = String(text ?? "");
  return { characters: value.length, words: value.trim() ? value.trim().split(/\s+/).length : 0 };
}

// ---------------------------------------------------------------- privacy

// What the app stores and sends. Every line here matches the code:
// backend/services/ai_candidate.py (what the AI gets), services/privacy.py
// (redaction), models/profile_edit.py + profile_records.py (what can be
// stored), localPrefs.js (the only browser storage).
export const PRIVACY_FACTS = {
  stored: [
    "Your profile: personal information, summary, education, experience, projects, skills, certifications and job preferences.",
    "The text extracted from your latest resume. The PDF file itself is never stored.",
    "A new upload waiting for your review keeps its text until you apply or discard it.",
    "For previous uploads only the file name, size, date and your decision. Their text is deleted once you decide. Uploads decided before this was introduced may still hold their text until you remove your resume, which deletes it.",
    "Applications, documents, answers and interview preparation you save on other pages.",
  ],
  browser: [
    "Only display choices such as list or calendar view and collapsed panels.",
    "Unsaved profile edits stay in this page's memory only - never in browser storage, caches or the address bar. Leaving or reloading with unsaved edits asks first.",
  ],
  sent: [
    "Your resume text, with your name, email, phone, location and links removed.",
    "Headline, summary, education, skills, experience, projects, certifications and spoken languages.",
    "Skills you leave out of matching and evidence you mark Ignore (Resume understanding) are taken out first - for every AI action, not only matching. The AI is not told what was taken out. A job posting is sent as written, so it may still name such a skill.",
  ],
  aiActions: [
    "AI career insights in a job's details on Discover - only when you press it and confirm (job matching itself never uses AI)",
    "Application materials, cover letters and answer suggestions",
    "Interview questions with suggested answers",
    "Professional summary suggestion on this page",
    "Thank-you note draft (sends no profile details at all)",
  ],
  never: [
    "Name, preferred name, email, phone, address, city, region, country, LinkedIn, GitHub, portfolio or website links, and credential IDs.",
    "Job preferences.",
    "Work authorization, visa sponsorship, salary, relocation, demographic or disability answers, and legal declarations - these are never stored in the profile; you answer them per application.",
  ],
};

// Phase 3D import review: // What the resume reading found about one record (Phase 3D): type,
// dates as written and duration - never a level or a score.
export function itemDetailText(details) {
  if (!details) return "";
  const parts = [details.kind_label, details.part_time ? "part-time" : "", details.dates_text, details.duration_text,
    details.level_label, details.status_label, details.category_label];
  if (details.technologies?.length) parts.push(details.technologies.join(", "));
  return parts.filter(Boolean).join(" · ");
}

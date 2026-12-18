// Helpers for showing the candidate profile.

export const CONTACT_FIELDS = [
  { key: "email", label: "Email" },
  { key: "phone", label: "Phone" },
  { key: "linkedin_url", label: "LinkedIn" },
  { key: "github_url", label: "GitHub" },
  { key: "portfolio_url", label: "Portfolio" },
];

const FIELD_LABELS = {
  name: "name",
  education: "education",
  career_goal: "career goal",
  skills: "skills",
  experience: "experience",
  projects: "projects",
  email: "email",
  phone: "phone",
  linkedin_url: "LinkedIn",
  github_url: "GitHub",
  portfolio_url: "portfolio",
};

// Only real web links become clickable (never "javascript:" etc.).
export function safeLink(value) {
  if (typeof value !== "string") {
    return null;
  }

  try {
    const url = new URL(value);

    return url.protocol === "https:" || url.protocol === "http:"
      ? url.href
      : null;
  } catch {
    return null;
  }
}

// Message after a re-upload that kept some saved details.
export function keptFieldsMessage(keptFields) {
  if (!Array.isArray(keptFields) || keptFields.length === 0) {
    return "";
  }

  const names = keptFields.map((field) => FIELD_LABELS[field] || field);

  return (
    "Your new resume did not include: " +
    names.join(", ") +
    ". Your previously saved values were kept."
  );
}

// ---------------------------------------------------------
// Editable profile (Phase 1, step 7)
// Validation mirrors backend/models/profile_edit.py; the server
// always checks again and its messages are shown inline too.
// ---------------------------------------------------------

export const EMPLOYMENT_TYPES = ["Internship", "Full-time"];
export const WORK_ARRANGEMENTS = ["Remote", "Hybrid", "Onsite"];

// kind: text | email | tel | url | textarea | month | list | choices
export const SECTIONS = {
  personal: {
    title: "Personal Information",
    description: "Used to fill in application forms. Never sent to the AI.",
    fields: [
      { key: "name", label: "Full name", kind: "text", required: true, max: 100 },
      { key: "email", label: "Email", kind: "email", required: true, max: 254 },
      { key: "phone", label: "Phone number", kind: "tel", max: 40 },
      { key: "location", label: "Location", kind: "text", max: 100, placeholder: "City, State" },
      { key: "linkedin_url", label: "LinkedIn URL", kind: "url", host: "linkedin", placeholder: "linkedin.com/in/your-name" },
      { key: "github_url", label: "GitHub URL", kind: "url", host: "github", placeholder: "github.com/your-name" },
      { key: "portfolio_url", label: "Portfolio URL", kind: "url", placeholder: "your-site.dev" },
    ],
  },
  professional: {
    title: "Professional Information",
    description: "What the AI uses (without your contact details) to match jobs and draft answers.",
    fields: [
      { key: "headline", label: "Professional headline", kind: "text", max: 120, placeholder: "e.g. CS student building backend and AI tools" },
      { key: "career_goal", label: "Career objective", kind: "textarea", max: 1000 },
      { key: "education", label: "Education", kind: "text", max: 300 },
      { key: "expected_graduation", label: "Expected graduation", kind: "month" },
      { key: "experience", label: "Work experience", kind: "list", maxItems: 30, maxItem: 1000, help: "One role per line." },
      { key: "projects", label: "Projects", kind: "list", maxItems: 30, maxItem: 1000, help: "One project per line." },
      { key: "certifications", label: "Certifications", kind: "list", maxItems: 30, maxItem: 200, help: "One per line." },
      { key: "languages", label: "Languages (spoken)", kind: "list", maxItems: 20, maxItem: 60, help: "One per line, e.g. English." },
    ],
  },
  preferences: {
    title: "Job Preferences",
    description: "Used to search for jobs. Not sent to the AI.",
    fields: [
      { key: "preferred_job_titles", label: "Preferred job titles", kind: "list", maxItems: 20, maxItem: 100, help: "One per line." },
      { key: "employment_types", label: "Internship or full-time", kind: "choices", options: EMPLOYMENT_TYPES },
      { key: "preferred_locations", label: "Preferred locations", kind: "list", maxItems: 20, maxItem: 100, help: "One per line." },
      { key: "work_arrangements", label: "Remote, hybrid or onsite", kind: "choices", options: WORK_ARRANGEMENTS },
      { key: "preferred_industries", label: "Preferred industries", kind: "list", maxItems: 20, maxItem: 100, help: "One per line." },
    ],
  },
};

// Phase 2F sections (PUT /profile/sections/identity and /job_preferences).
const PLACE_FIELD = { kind: "text", max: 80, from: "location_parts" };

SECTIONS.identity = {
  title: "Personal information",
  description: "Used to fill in application forms. Contact details, links and location are never sent to the AI.",
  fields: [
    { key: "name", label: "Full name", kind: "text", required: true, max: 100, copy: true },
    { key: "preferred_name", label: "Preferred name", kind: "text", max: 60, help: "Optional - the name you like to be called." },
    { key: "headline", label: "Professional headline", kind: "text", max: 120, placeholder: "e.g. CS student building backend and AI tools", wide: true },
    { key: "email", label: "Email", kind: "email", required: true, max: 254, copy: true },
    { key: "phone", label: "Phone number", kind: "tel", max: 40, copy: true, help: "Any country format, e.g. +44 20 7946 0958." },
    { key: "city", label: "City", ...PLACE_FIELD },
    { key: "region", label: "State or region", ...PLACE_FIELD },
    { key: "country", label: "Country", ...PLACE_FIELD },
    { key: "linkedin_url", label: "LinkedIn", kind: "url", host: "linkedin", placeholder: "linkedin.com/in/your-name", copy: true },
    { key: "github_url", label: "GitHub", kind: "url", host: "github", placeholder: "github.com/your-name", copy: true },
    { key: "portfolio_url", label: "Portfolio", kind: "url", placeholder: "your-portfolio.dev", copy: true },
    { key: "website_url", label: "Personal website", kind: "url", placeholder: "your-site.dev", copy: true },
  ],
};

SECTIONS.job_preferences = {
  title: "Job preferences",
  description: "What you are looking for. Each preference says whether job search uses it. Never sent to the AI.",
  fields: [
    { key: "preferred_job_titles", label: "Preferred job titles", kind: "list", maxItems: 20, maxItem: 100, help: "One per line." },
    { key: "employment_types", label: "Internship or full-time", kind: "choices", options: EMPLOYMENT_TYPES },
    { key: "experience_level", label: "Experience level", kind: "select", options: [
      { value: "student", label: "Student" },
      { value: "entry", label: "Entry level" },
      { value: "early_career", label: "Early career (1-3 years)" },
      { value: "mid", label: "Mid level" },
      { value: "senior", label: "Senior" },
    ] },
    { key: "preferred_locations", label: "Preferred locations", kind: "list", maxItems: 20, maxItem: 100, help: "One per line." },
    { key: "work_arrangements", label: "Remote, hybrid or onsite", kind: "choices", options: WORK_ARRANGEMENTS },
    { key: "preferred_industries", label: "Preferred industries", kind: "list", maxItems: 20, maxItem: 100, help: "One per line." },
    { key: "preferred_technologies", label: "Preferred technologies", kind: "list", maxItems: 30, maxItem: 50, help: "One per line." },
    { key: "excluded_keywords", label: "Keywords to avoid", kind: "list", maxItems: 30, maxItem: 60, help: "One per line, e.g. senior." },
    { key: "career_areas", label: "Career areas", kind: "list", maxItems: 20, maxItem: 100, help: "One per line, e.g. Backend, Data." },
  ],
};

// Phase 3F (Decision 2): how a preference is used. Flexible is the
// default and is never changed to strict without the user choosing it
// here. Strict ("only") moves a conflicting job to "Filtered out" - kept,
// never deleted. A posting that does not say is never filtered out.
export const PREFERENCE_MODES = {
  work_arrangements: {
    fallback: "prefer",
    options: [
      { value: "prefer", label: "Prefer these - rank other jobs lower" },
      { value: "only", label: "Only show these - filter other jobs out" },
    ],
  },
  employment_types: {
    fallback: "prefer",
    options: [
      { value: "prefer", label: "Prefer these - rank other jobs lower" },
      { value: "only", label: "Only show these - filter other jobs out" },
    ],
  },
  preferred_locations: {
    fallback: "prefer",
    options: [
      { value: "prefer", label: "Prefer these - rank other jobs lower" },
      { value: "only", label: "Only show these - filter other jobs out" },
    ],
  },
  excluded_keywords: {
    fallback: "exclude",
    options: [
      { value: "exclude", label: "Leave matching jobs out of the main results" },
      { value: "warn", label: "Warn me - keep them in the results, ranked lower" },
    ],
  },
};

export const STRICT_MODE_NOTE =
  "Filtered jobs stay saved under Discover Jobs > Other saved > Filtered out. A posting that does not say (for example no arrangement given) is never filtered out - that detail is shown as unknown.";

// The saved modes, with the default for anything missing or unexpected.
export function preferenceModesOf(profile) {
  const saved = profile?.preference_modes && typeof profile.preference_modes === "object" ? profile.preference_modes : {};
  return Object.fromEntries(
    Object.entries(PREFERENCE_MODES).map(([key, config]) => [
      key,
      config.options.some((option) => option.value === saved[key]) ? saved[key] : config.fallback,
    ]),
  );
}

export function modeLabel(key, value) {
  const config = PREFERENCE_MODES[key];
  return config?.options.find((option) => option.value === value)?.label || "";
}

export function fieldsOf(section) {
  return SECTIONS[section]?.fields || [];
}

// The value a field shows: city, region and country come from the saved
// parts or, for an older single location line, from that line split up.
export function fieldValue(profile, field) {
  if (field.from) {
    return profile?.[field.from]?.[field.key] ?? null;
  }
  return profile?.[field.key];
}

// Form values for editing (lists shown one item per line).
export function toForm(section, profile) {
  const form = {};

  for (const field of fieldsOf(section)) {
    const value = fieldValue(profile, field);

    if (field.kind === "list") {
      form[field.key] = Array.isArray(value) ? value.join("\n") : "";
    } else if (field.kind === "choices") {
      form[field.key] = Array.isArray(value) ? [...value] : [];
    } else {
      form[field.key] = typeof value === "string" ? value : "";
    }
  }

  if (section === "job_preferences") {
    form.preference_modes = preferenceModesOf(profile);
  }

  return form;
}

function splitLines(text) {
  return String(text ?? "")
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean);
}

// The request body: every field of the section (empty = clear it).
export function toRequestBody(section, form) {
  const body = {};

  for (const field of fieldsOf(section)) {
    const value = form[field.key];

    if (field.kind === "list") {
      body[field.key] = splitLines(value);
    } else if (field.kind === "choices") {
      body[field.key] = field.options.filter((option) => (value || []).includes(option));
    } else {
      const text = String(value ?? "").trim();
      body[field.key] = text || null;
    }
  }

  // Sent only by this section, and only as the user left it (the server
  // keeps the saved modes when it is left out).
  if (section === "job_preferences" && form.preference_modes) {
    body.preference_modes = preferenceModesOf({ preference_modes: form.preference_modes });
  }

  return body;
}

export function isDirty(section, profile, form) {
  return (
    JSON.stringify(toRequestBody(section, form)) !==
    JSON.stringify(toRequestBody(section, toForm(section, profile)))
  );
}

const EMAIL_RE = /^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$/;
const PHONE_RE = /^[0-9+()\-.\s/xext]+$/i;
const MONTH_RE = /^(\d{4})-(0[1-9]|1[0-2])$/;

export function checkUrl(value, host) {
  let text = value.trim();

  if (!/^[a-z][a-z0-9+.-]*:\/\//i.test(text)) {
    if (/^[a-z][a-z0-9+.-]*:/i.test(text)) {
      return "must be a web link (https://...)";
    }
    text = "https://" + text;
  }

  let url;

  try {
    url = new URL(text);
  } catch {
    return "must be a web link (https://...)";
  }

  const hostname = url.hostname.toLowerCase();

  if (!["http:", "https:"].includes(url.protocol) || !hostname.includes(".") || /\s/.test(value.trim())) {
    return "must be a web link (https://...)";
  }

  if (host === "linkedin" && !(hostname === "linkedin.com" || hostname.endsWith(".linkedin.com"))) {
    return "must be a linkedin.com link";
  }

  if (host === "github" && !["github.com", "www.github.com"].includes(hostname)) {
    return "must be a github.com link";
  }

  return null;
}

function checkField(field, value, today = new Date()) {
  if (field.kind === "list") {
    const items = splitLines(value);
    if (field.maxItems && new Set(items.map((i) => i.toLowerCase())).size > field.maxItems) {
      return `must have at most ${field.maxItems} items`;
    }
    if (field.maxItem && items.some((item) => item.length > field.maxItem)) {
      return `each line must be at most ${field.maxItem} characters`;
    }
    return null;
  }

  if (field.kind === "choices") {
    return (value || []).every((v) => field.options.includes(v)) ? null : "has an unknown choice";
  }

  if (field.kind === "select") {
    return !value || field.options.some((option) => option.value === value) ? null : "has an unknown choice";
  }

  const text = String(value ?? "").trim();

  if (!text) {
    return field.required ? "is required" : null;
  }

  if (field.kind !== "textarea" && /[\r\n]/.test(text)) {
    return "must be a single line";
  }

  if (field.max && text.length > field.max) {
    return `must be at most ${field.max} characters`;
  }

  if (field.key === "name" && (/@|:\/\//.test(text) || /\d{3}/.test(text))) {
    return "should be your name only, not contact details";
  }

  if (field.key === "preferred_name" && (/@|:\/\//.test(text) || /\d{3}/.test(text))) {
    return "should be a name only";
  }

  if (field.from === "location_parts" && /[;|<>{}]/.test(text)) {
    return "contains characters that are not allowed";
  }

  if (field.kind === "email" && !EMAIL_RE.test(text)) {
    return "is not a valid email address";
  }

  if (field.kind === "tel") {
    const digits = text.replace(/\D/g, "");
    if (!PHONE_RE.test(text) || digits.length < 7 || digits.length > 15) {
      return "is not a valid phone number";
    }
  }

  if (field.kind === "url") {
    return checkUrl(text, field.host);
  }

  if (field.kind === "month") {
    const match = MONTH_RE.exec(text);
    if (!match) {
      return "must be a month like 2027-05";
    }
    const year = Number(match[1]);
    if (year < 1950 || year > today.getFullYear() + 10) {
      return "is not a realistic year";
    }
  }

  return null;
}

// {field: message} - empty when the section is valid.
export function validateSection(section, form, today) {
  const errors = {};

  for (const field of fieldsOf(section)) {
    const message = checkField(field, form[field.key], today);
    if (message) {
      errors[field.key] = `${field.label} ${message}.`;
    }
  }

  return errors;
}

// Inline messages from a 422 response ({details: [{field, message}]}).
export function serverFieldErrors(error, section) {
  const errors = {};
  const labels = Object.fromEntries(fieldsOf(section).map((f) => [f.key, f.label]));
  labels.skills = "Skills";

  for (const detail of error?.details || []) {
    const key = String(detail.field || "").split(".")[0];
    if (key in labels && !errors[key]) {
      errors[key] = `${labels[key]} ${detail.message}.`;
    }
  }

  return errors;
}

export function sourceBadge(source, value) {
  const empty = value == null || value === "" || (Array.isArray(value) && value.length === 0);

  if (source === "manual") {
    return empty
      ? { label: "Cleared by you", tone: "cleared" }
      : { label: "Entered by you", tone: "manual" };
  }

  if (empty) {
    return { label: "Missing", tone: "missing" };
  }

  return { label: "From resume", tone: "resume" };
}

// ---------------------------------------------------------
// Skills
// ---------------------------------------------------------

export function skillKey(name) {
  return String(name ?? "").trim().toLowerCase().replace(/[\s.]+/g, " ");
}

// Catalog spelling for a typed name ("postgres" -> "PostgreSQL").
export function canonicalSkill(name, catalog = []) {
  const text = String(name ?? "").trim().replace(/\s+/g, " ");
  const key = skillKey(text);

  for (const item of catalog) {
    if ([item.name, ...(item.aliases || [])].some((s) => skillKey(s) === key)) {
      return item.name;
    }
  }

  return text;
}

export function addSkill(skills, name, catalog = []) {
  const canonical = canonicalSkill(name, catalog);

  if (!canonical) {
    return { skills, error: "Type a skill first." };
  }

  if (canonical.length > 50) {
    return { skills, error: "A skill name must be at most 50 characters." };
  }

  if (skills.some((s) => skillKey(s) === skillKey(canonical))) {
    return { skills, error: `${canonical} is already in your skills.` };
  }

  if (skills.length >= 100) {
    return { skills, error: "You can list at most 100 skills." };
  }

  return { skills: [...skills, canonical], error: null };
}

export function removeSkill(skills, name) {
  return skills.filter((s) => skillKey(s) !== skillKey(name));
}

// Search names and aliases; skills already listed are left out.
export function filterSuggestions(catalog, query, skills, limit = 8) {
  const q = skillKey(query);

  if (!q) {
    return [];
  }

  const have = new Set(skills.map(skillKey));

  const scored = [];

  for (const item of catalog) {
    if (have.has(skillKey(item.name))) {
      continue;
    }

    const spellings = [item.name, ...(item.aliases || [])].map(skillKey);
    const rank = spellings.some((s) => s.startsWith(q)) ? 0 : spellings.some((s) => s.includes(q)) ? 1 : -1;

    if (rank >= 0) {
      scored.push({ rank, name: item.name });
    }
  }

  return scored
    .sort((a, b) => a.rank - b.rank || a.name.localeCompare(b.name))
    .slice(0, limit)
    .map((item) => item.name);
}

// label: the full wording (screen readers, hover); short: what the chip
// shows, so long lists do not repeat a sentence on every skill.
export function skillBadge(detail) {
  if (detail.source === "manual") {
    return detail.in_resume
      ? { label: "Added by you", short: "You", tone: "manual" }
      : { label: "Added by you - not in resume", short: "You · not in resume", tone: "manual-only" };
  }

  // Older versions matched skills inside other words ("rag" in
  // "storage"); such a skill is kept but flagged for the user to check.
  if (detail.in_resume === false) {
    return { label: "Not found in resume - please check", short: "Check", tone: "check" };
  }

  return { label: "From resume", short: "Resume", tone: "resume" };
}

// ---------------------------------------------------------
// Edits name the profile version they started from
// ---------------------------------------------------------

// The server refuses (409) an edit based on an older version, so two
// tabs can never silently overwrite each other.
export const PROFILE_CONFLICT = "profile_changed_elsewhere";

export function isProfileConflict(error) {
  return error?.code === PROFILE_CONFLICT;
}

export function withVersion(path, version) {
  const safe = Number.isInteger(version) && version >= 0 ? version : 0;
  return `${path}?expected_version=${safe}`;
}

// ---------------------------------------------------------
// Resume re-upload review
// ---------------------------------------------------------

export function defaultDecisions(changes) {
  return {
    fields: Object.fromEntries((changes?.fields || []).map((c) => [c.field, Boolean(c.recommended)])),
    skills: Object.fromEntries((changes?.skills || []).map((c) => [`${c.action}:${c.skill}`, Boolean(c.recommended)])),
  };
}

export function decisionBody(changes, decisions) {
  return {
    accept_fields: (changes?.fields || [])
      .filter((c) => decisions.fields[c.field])
      .map((c) => c.field),
    accept_skills: (changes?.skills || [])
      .filter((c) => decisions.skills[`${c.action}:${c.skill}`])
      .map((c) => ({ skill: c.skill, action: c.action })),
  };
}

export function displayValue(value) {
  if (Array.isArray(value)) {
    return value.length ? value.join("; ") : "(empty)";
  }
  return value ? String(value) : "(empty)";
}

export function completenessTone(percent) {
  if (percent >= 85) return "good";
  if (percent >= 50) return "fair";
  return "low";
}

// Which state a profile is in, so no view ever shows a success message
// for an empty profile: loading, unavailable (could not be read), empty
// (none saved yet), partial or complete. `completeness` is GET /profile's,
// or GET /profile/completeness's when there is no profile - the same
// criteria either way.
export function profileStage({ loading = false, error = "", profile = null, completeness = null } = {}) {
  if (loading) return "loading";
  if (error) return "unavailable";
  if (!profile) return "empty";
  const total = completeness?.total || 0;
  return total > 0 && completeness.completed >= total ? "complete" : "partial";
}

// The criteria for a profile that does not exist yet (0 of 11), or null
// if they could not be read. Reads only.
export async function fetchEmptyCompleteness(api) {
  try {
    const result = await api("/profile/completeness");
    return result?.completeness || null;
  } catch {
    return null;
  }
}

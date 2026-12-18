// Phase 3E: the local match (backend services/job_matching.py, rules
// 3e.1) - how a saved job compares with the profile, worked out on the
// server by fixed rules, without the AI. Display helpers only: nothing
// here calls the backend, and nothing is recalculated or guessed. A
// label is not a probability of an interview or an offer.

// Label definitions: docs/PHASE3E_RANKING_POLICY.md.
export const MATCH_LABELS = {
  strong: {
    text: "Strong alignment",
    tone: "success",
    help: "Every required skill the posting names is matched, at least half of them shown in your work, projects or studies, in one of your career areas, with no gap found.",
  },
  good: {
    text: "Good alignment",
    tone: "info",
    help: "Most of what the posting asks for is matched, in one of your career areas or a related one, with no gap found.",
  },
  review: {
    text: "Worth reviewing",
    tone: "neutral",
    help: "Some of what the posting asks for is matched. Worth a look - read the details before deciding.",
  },
  preference_conflict: {
    text: "Preference conflict",
    tone: "warning",
    help: "Your skills align, but the job conflicts with a preference you set (work arrangement, location, employment type or level). Shown, never hidden.",
  },
  limited: {
    text: "Limited alignment",
    tone: "muted",
    help: "Little of what the posting asks for is matched, it is in a different career area, or the posting asks for more than your profile shows.",
  },
  insufficient: {
    text: "Not enough information",
    tone: "muted",
    help: "The posting, or your profile, says too little to compare.",
  },
};

export const LABEL_ORDER = ["strong", "good", "review", "preference_conflict", "limited", "insufficient"];

// Recommended (Discover's first tab, Dashboard's top jobs): these
// labels, not excluded by a keyword. Everything else stays in "Other
// saved" - nothing is removed.
export const RECOMMENDED_LABELS = ["strong", "good", "review"];

// Requirement outcomes (backend OUTCOME_LABELS).
export const OUTCOMES = {
  supported: { text: "Verified match", tone: "success" },
  self_reported: { text: "Listed skill", tone: "info" },
  related: { text: "Related skill", tone: "neutral" },
  partially: { text: "Partly supported", tone: "neutral" },
  unknown: { text: "Needs review", tone: "warning" },
  none: { text: "No evidence found", tone: "muted" },
  excluded: { text: "Excluded from matching", tone: "muted" },
};

export const OUTCOME_HELP = {
  supported: "Shown in your work, projects, studies or certifications.",
  self_reported: "Listed in your skills or profile, without a project or role that shows it.",
  related: "You have a related skill - not the same one.",
  partially: "Some of this requirement is matched.",
  unknown: "Only in a keyword list in your resume. Confirm it in Resume understanding to count it.",
  none: "Your resume and profile do not mention it. That does not mean you lack it - add it to your profile if you have it.",
  excluded: "You left this skill out of matching. You can bring it back in Resume understanding.",
};

// The nine saved preferences, in the Profile's order.
export const PREFERENCE_FIELDS = [
  ["preferred_job_titles", "Job titles"],
  ["career_areas", "Career areas"],
  ["experience_level", "Experience level"],
  ["preferred_technologies", "Technologies"],
  ["employment_types", "Employment type"],
  ["preferred_locations", "Locations"],
  ["work_arrangements", "Work arrangement"],
  ["preferred_industries", "Industries"],
  ["excluded_keywords", "Excluded keywords"],
];
const PREFERENCE_NAME = Object.fromEntries(PREFERENCE_FIELDS);

export const PREFERENCE_STATUS = {
  aligned: { text: "Aligned", tone: "success" },
  partial: { text: "Partially aligned", tone: "info" },
  conflict: { text: "Conflict", tone: "warning" },
  unknown: { text: "Unknown", tone: "neutral" },
  not_set: { text: "Not configured", tone: "muted" },
};

const CAREER_TEXT = {
  aligned: "Matches your career areas",
  related: "Related to your career areas",
  background: "Related to your background",
  different: "A different career area",
  unknown: "Career area not clear",
};

function text(value) {
  return typeof value === "string" ? value.trim() : "";
}

function list(value) {
  return Array.isArray(value) ? value : [];
}

function count(value) {
  return typeof value === "number" && Number.isFinite(value) ? value : 0;
}

// The local match of a backend job (list or details response), or null
// when the response has none (an older backend, live preview errors).
export function localMatchOf(raw) {
  const match = raw?.local_match;

  if (!match || typeof match !== "object" || !MATCH_LABELS[match.label]) {
    return null;
  }

  const coverage = match.coverage || {};
  const required = coverage.required || {};
  const career = match.career || {};

  return {
    label: match.label,
    labelText: MATCH_LABELS[match.label].text,
    tone: MATCH_LABELS[match.label].tone,
    technicalLabel: MATCH_LABELS[match.technical_label] ? match.technical_label : match.label,
    excluded: match.excluded === true,
    excludedBy: list(match.excluded_by).map((item) => text(item?.word)).filter(Boolean),
    basis: coverage.basis || "none",
    coverageText: text(coverage.text),
    preferredText: text(coverage.preferred_text),
    reviewText: text(coverage.review_text),
    required: {
      total: count(required.total),
      covered: count(required.covered),
      verified: count(required.verified),
      review: count(required.review),
    },
    career: {
      status: career.status || "unknown",
      text: text(career.label) || CAREER_TEXT[career.status] || CAREER_TEXT.unknown,
      areas: list(career.job_areas).map(text).filter(Boolean),
    },
    level: { status: match.level?.status || "unknown", job: text(match.level?.job) },
    conflicts: list(match.preference_conflicts).map((key) => PREFERENCE_NAME[key] || key),
    conflictKeys: list(match.preference_conflicts),
    softMismatches: list(match.soft_preference_mismatches).map((key) => PREFERENCE_NAME[key] || key),
    needsReview: count(match.review) > 0,
    reasons: list(match.reasons).map(text).filter(Boolean),
    locationNote: text(match.location_note),
    eligibilityTopics: list(match.eligibility_topics),
    skills: list(match.job_skills).map(text).filter(Boolean),
    rank: typeof match.rank === "number" ? match.rank : null,
    tied: match.tied_with_next === true,
    insufficient: match.insufficient === true,
    rulesVersion: text(match.rules_version),
    raw: match,
  };
}

export function isRecommended(match) {
  return Boolean(match) && !match.excluded && RECOMMENDED_LABELS.includes(match.label);
}

// The saved-jobs tab of a job with a local match.
export function localTabFor(raw) {
  const match = localMatchOf(raw);
  return match ? (isRecommended(match) ? "recommended" : "other") : null;
}

// One line for a card or a screen reader: the label, then the facts.
export function matchSummaryText(match) {
  if (!match) return "";
  const parts = [match.labelText, match.coverageText];
  if (match.excluded) parts.push(excludedText(match));
  else if (match.conflicts.length) parts.push(`Conflicts with: ${match.conflicts.join(", ")}`);
  return parts.filter(Boolean).join(". ");
}

export function excludedText(match) {
  if (!match?.excluded) return "";
  const words = match.excludedBy.map((word) => `“${word}”`).join(", ");
  return words ? `Contains a keyword you excluded: ${words}` : "Contains a keyword you excluded";
}

// The nine preference rows of a details response (status, label, text).
export function preferenceRows(raw) {
  const detail = raw?.preference_detail || {};
  const compact = raw?.preferences || {};

  return PREFERENCE_FIELDS.map(([key, name]) => {
    const value = detail[key] || compact[key] || {};
    const status = PREFERENCE_STATUS[value.status] ? value.status : "not_set";
    return {
      key,
      name,
      status,
      statusText: PREFERENCE_STATUS[status].text,
      tone: PREFERENCE_STATUS[status].tone,
      text: text(value.text),
    };
  });
}

function requirementItem(unit, index) {
  const outcome = OUTCOMES[unit?.outcome] ? unit.outcome : "none";

  return {
    key: `${index}-${text(unit?.text)}`,
    text: text(unit?.text),
    type: unit?.type || "skill",
    outcome,
    label: OUTCOMES[outcome].text,
    tone: OUTCOMES[outcome].tone,
    help: OUTCOME_HELP[outcome],
    quote: text(unit?.job_quote),
    note: text(unit?.note),
    via: text(unit?.via),
    satisfiedBy: list(unit?.satisfied_by).map(text).filter(Boolean),
    options: list(unit?.options).map((option) => ({
      skill: text(option?.skill),
      outcome: OUTCOMES[option?.outcome] ? option.outcome : "none",
      label: (OUTCOMES[option?.outcome] || OUTCOMES.none).text,
      via: text(option?.via),
    })),
    evidence: list(unit?.your_evidence).map((item) => ({
      id: text(item?.id),
      skill: text(item?.skill),
      kind: text(item?.kind),
      record: text(item?.record),
      quote: text(item?.quote),
    })),
  };
}

// Required / preferred / other named skills of a details response.
export function requirementGroups(raw) {
  return [
    { key: "required", title: "Required", items: list(raw?.requirements).map(requirementItem) },
    { key: "preferred", title: "Preferred", items: list(raw?.preferred_requirements).map(requirementItem) },
    { key: "named", title: "Also named in the posting", items: list(raw?.other_mentions).map(requirementItem) },
  ].filter((group) => group.items.length > 0);
}

const EDUCATION_TOPICS = { degree: "Degree", field: "Field of study", graduation: "Graduation", gpa: "GPA", returning: "Returning to school" };

// The other checks of a details response, as plain rows.
export function checkRows(raw) {
  const rows = [];
  const experience = raw?.experience;
  const level = raw?.level_detail;
  const career = raw?.career_detail;

  if (career) rows.push({ key: "career", name: "Career area", status: career.status, text: text(career.text) || CAREER_TEXT[career.status] || "" });
  if (level) rows.push({ key: "level", name: "Job level", status: level.status, text: text(level.text) });
  if (experience) rows.push({ key: "experience", name: "Experience", status: experience.status, text: text(experience.text) });
  for (const [index, item] of list(raw?.education).entries()) {
    rows.push({ key: `education-${index}`, name: EDUCATION_TOPICS[item?.topic] || "Education", status: item?.status, text: text(item?.text) });
  }

  return rows.filter((row) => row.text);
}

export function labelCounts(jobs) {
  const counts = Object.fromEntries(LABEL_ORDER.map((label) => [label, 0]));
  for (const job of Array.isArray(jobs) ? jobs : []) {
    if (job?.match) counts[job.match.label] += 1;
  }
  return counts;
}

// Asked before every AI analysis of a job (details panel): what is sent
// and what is not. Matching never needs it.
export const AI_ANALYSIS_SENT = [
  "The job's title, company and description",
  "Your resume text and profile facts, with your name, email, phone, address and links removed",
  "Your profile's skill list - including skills you left out of matching (that choice applies to matching only)",
];
export const AI_ANALYSIS_NOT_SENT = ["Your job preferences", "Your contact details and links", "The local match and your evidence review choices"];

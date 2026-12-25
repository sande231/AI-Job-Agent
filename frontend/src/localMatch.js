// Phase 3E/3F: the local match (backend services/job_matching.py, rules
// 3f.1) - how a saved job compares with the profile, worked out on the
// server by fixed rules, without the AI. Display helpers only: nothing
// here calls the backend, and nothing is recalculated or guessed. A
// label is not a probability of an interview or an offer.
//
// Phase 3F: the label describes skills and experience only. Preferences
// are a separate dimension: a flexible conflict ranks the job lower and
// is named; a strict one ("Only show") filters it out of the main list
// (kept, never deleted).

// Label definitions: docs/PHASE3E_RANKING_POLICY.md. The help text is a
// definition, never a claim about one job: the job's own summary comes
// from its structured results (local_match.explanation).
export const MATCH_LABELS = {
  strong: {
    text: "Strong alignment",
    tone: "success",
    help: "On skills and experience: every required skill the posting names is matched, at least half of them shown in your work, projects or studies, in one of your career areas.",
  },
  good: {
    text: "Good alignment",
    tone: "info",
    help: "On skills and experience: most of what the posting asks for is matched, in one of your career areas or a related one.",
  },
  review: {
    text: "Worth reviewing",
    tone: "neutral",
    help: "Some of what the posting asks for is matched. Read the details before deciding.",
  },
  // Rules 3e.1 only (an older backend); Phase 3F keeps the skills label
  // and names the conflict separately.
  preference_conflict: {
    text: "Preference conflict",
    tone: "warning",
    help: "Your skills align, but the job conflicts with a preference you set. Shown, never hidden.",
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
// labels, not excluded by a keyword and not filtered out by a strict
// preference. Everything else stays in "Other saved" - nothing is removed.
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

// Phase 4D.2.2: the one row for a degree-or-experience requirement.
export const QUALIFICATION_ROW = "Education or experience";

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
    // Phase 3F: strict filters (out of the main list) and flexible conflicts (ranked lower).
    filtered: match.filtered === true,
    filteredBy: list(match.filtered_by).map((key) => PREFERENCE_NAME[key] || key),
    flexibleConflicts: list(match.flexible_conflicts).map((key) => PREFERENCE_NAME[key] || key),
    warnedBy: list(match.warned_by).map((item) => text(item?.word)).filter(Boolean),
    explanation: match.explanation && typeof match.explanation === "object" ? match.explanation : null,
    guidance: match.guidance && typeof match.guidance === "object" ? match.guidance : null,
    softMismatches: list(match.soft_preference_mismatches).map((key) => PREFERENCE_NAME[key] || key),
    needsReview: count(match.review) > 0,
    // Phase 3G.1: the years are met only with related work or roles whose kind or dates are unclear.
    experienceNeedsConfirmation: match.experience_needs_confirmation === true,
    reasons: list(match.reasons).map(text).filter(Boolean),
    locationNote: text(match.location_note),
    eligibilityTopics: list(match.eligibility_topics),
    skills: list(match.job_skills).map(text).filter(Boolean),
    // Phase 3G: your skills that meet a requirement (never a posting option you do not have).
    matchedSkills: list(match.matched_skills).map(text).filter(Boolean),
    rank: typeof match.rank === "number" ? match.rank : null,
    tied: match.tied_with_next === true,
    insufficient: match.insufficient === true,
    rulesVersion: text(match.rules_version),
    raw: match,
  };
}

export function isRecommended(match) {
  return Boolean(match) && !match.excluded && !match.filtered && RECOMMENDED_LABELS.includes(match.label);
}

// Out of the main list: an excluded keyword or a strict preference.
export function isFilteredOut(match) {
  return Boolean(match) && (match.excluded || match.filtered);
}

// "Strict: Work arrangement" / "Contains “commission only”" - why a job is filtered out.
export function filteredText(match) {
  if (!match) return "";
  if (match.filtered) return `Filtered out by your strict ${match.filteredBy.join(", ").toLowerCase()} preference`;
  return match.excluded ? excludedText(match) : "";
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
  if (match.excluded || match.filtered) parts.push(filteredText(match));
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

function monthsText(months) {
  const years = Math.floor(months / 12);
  const rest = months % 12;
  const parts = [];
  if (years) parts.push(`${years} year${years === 1 ? "" : "s"}`);
  if (rest) parts.push(`${rest} month${rest === 1 ? "" : "s"}`);
  return parts.join(" ") || "none";
}

// Phase 3G.1: verified, related and unclear durations, kept apart.
export function experienceDurations(durations) {
  if (!durations || typeof durations !== "object") return [];
  const lines = [];
  if (count(durations.verified_months)) lines.push(`Verified in this kind of work: ${monthsText(count(durations.verified_months))}`);
  if (count(durations.transferable_months)) lines.push(`Related work (the employer decides if it counts): ${monthsText(count(durations.transferable_months))}`);
  if (count(durations.unclear_area_months)) lines.push(`Roles whose kind of work is unclear: ${monthsText(count(durations.unclear_area_months))}`);
  if (count(durations.unclear_records)) lines.push(`${count(durations.unclear_records)} role${count(durations.unclear_records) === 1 ? " has" : "s have"} unclear dates`);
  return lines;
}

export const EXPERIENCE_CONFIRM_TEXT = "Experience needs confirmation";
// Phase 4D FINAL: related experience (M7) starts its sentence with this; the tag then says it, once.
export const RELATED_EXPERIENCE_TEXT = "Related experience — needs confirmation.";

// Phase 3G.1: two lines that state the same "N of M required" count (the
// phone overview showed it twice).
const COUNT = /(\d+) of (\d+) required/i;

export function sameCount(line, other) {
  const a = COUNT.exec(String(line || ""));
  const b = COUNT.exec(String(other || ""));
  return Boolean(a && b && a[1] === b[1] && a[2] === b[2]);
}

// The other checks of a details response, as plain rows.
export function checkRows(raw) {
  const rows = [];
  const experience = raw?.experience;
  const level = raw?.level_detail;
  const career = raw?.career_detail;

  if (career) rows.push({ key: "career", name: "Career area", status: career.status, text: text(career.text) || CAREER_TEXT[career.status] || "" });
  if (level) rows.push({ key: "level", name: "Job level", status: level.status, text: text(level.text) });
  // Phase 4D.2.2: years that are part of a degree-or-experience requirement are said once, on the
  // "Education or experience" row; no separate Experience row contradicts it.
  if (experience && experience.covered_by_alternative !== true) {
    const sentence = text(experience.text);
    // Phase 3G.2: also stated years that could not be compared at all.
    const needsConfirmation = experience.needs_confirmation === true || (experience.status === "unknown" && experience.min_years != null);
    // Phase 4D FINAL: "needs confirmation" is said once - by the tag, which then reads "Related experience — needs
    // confirmation"; the sentence goes on without repeating it.
    const related = needsConfirmation && sentence.startsWith(RELATED_EXPERIENCE_TEXT);
    rows.push({
      key: "experience",
      name: "Experience",
      status: experience.status,
      text: related ? sentence.slice(RELATED_EXPERIENCE_TEXT.length).trim() || sentence : sentence,
      needsConfirmation,
      confirmText: related ? RELATED_EXPERIENCE_TEXT.replace(/\.$/, "") : EXPERIENCE_CONFIRM_TEXT,
      durations: experienceDurations(experience.durations),
    });
  }
  for (const [index, item] of list(raw?.education).entries()) {
    // Phase 4D.2.1: a degree-or-experience requirement is one row, named for both paths.
    // Phase 4D.2.2: named "Education or experience" (was "Degree or experience").
    const name = item?.kind === "alternative" || item?.kind === "unclear" ? QUALIFICATION_ROW : EDUCATION_TOPICS[item?.topic] || "Education";
    rows.push({ key: `education-${index}`, name, status: item?.status, text: text(item?.text) });
  }

  return rows.filter((row) => row.text);
}

// Phase 3G.2: what is unknown, in kinds kept apart - "Not stated in the
// posting", "Unable to verify" and "Experience needs confirmation". The
// experience kind is shown once: on the Experience row when there is one
// (with its "Experience needs confirmation" tag), never repeated below it
// and never as something the posting did not state.
export function unknownGroups(raw, { experienceShown = false, hide = [] } = {}) {
  const skip = new Set(list(hide).filter(Boolean));
  const groups = Array.isArray(raw?.unknown_groups)
    ? raw.unknown_groups
        .filter((group) => group && typeof group === "object")
        .map((group) => ({ key: text(group.key), title: text(group.title), shownWith: text(group.shown_with), items: list(group.items).map(text).filter((line) => line && !skip.has(line)) }))
    : // An older backend: one list, none of it "not stated in the posting".
      [{ key: "unable_to_verify", title: "Unable to verify", shownWith: "", items: list(raw?.unknowns).map(text).filter((line) => line && !skip.has(line) && line !== "Experience could not be compared exactly") }];
  return groups.filter((group) => group.items.length && group.title && !(experienceShown && group.shownWith === "experience"));
}

// Phase 3G.2: what would make the comparison more reliable (a thin profile,
// or years asked for with no work history saved). Never a statement that
// the person lacks something.
export function profileHints(raw) {
  return list(raw?.profile_hints).map(text).filter(Boolean);
}

export function labelCounts(jobs) {
  const counts = Object.fromEntries(LABEL_ORDER.map((label) => [label, 0]));
  for (const job of Array.isArray(jobs) ? jobs : []) {
    if (job?.match) counts[job.match.label] += 1;
  }
  return counts;
}

// Compact preferences (visual review item 6): "6 aligned, 2 conflicts,
// 1 unknown", conflicts and important unknowns first; the full table only
// on request. From the server's explanation when present.
export function preferenceSummary(raw) {
  const fromServer = raw?.explanation?.preferences;
  if (fromServer && typeof fromServer === "object") {
    return {
      text: text(fromServer.text) || "No preferences set",
      configured: count(fromServer.configured),
      conflicts: list(fromServer.conflicts).map((item) => ({
        key: text(item?.field),
        name: text(item?.name),
        text: text(item?.text),
        strict: item?.strict === true,
      })),
      unknowns: list(fromServer.important_unknowns).map((item) => ({ key: text(item?.field), name: text(item?.name), text: text(item?.text) })),
    };
  }
  const rows = preferenceRows(raw);
  const by = (status) => rows.filter((row) => row.status === status);
  const parts = [];
  if (by("aligned").length) parts.push(`${by("aligned").length} aligned`);
  if (by("partial").length) parts.push(`${by("partial").length} partly aligned`);
  if (by("conflict").length) parts.push(`${by("conflict").length} ${by("conflict").length === 1 ? "conflict" : "conflicts"}`);
  if (by("unknown").length) parts.push(`${by("unknown").length} unknown`);
  return {
    text: parts.join(", ") || "No preferences set",
    configured: rows.filter((row) => row.status !== "not_set").length,
    conflicts: by("conflict").map((row) => ({ key: row.key, name: row.name.toLowerCase(), text: row.text, strict: false })),
    unknowns: [],
  };
}

// "3 required qualification groups · 4 individual technologies mentioned"
// (visual review item 3): an "or" group counts once.
export function requirementCountText(raw) {
  const counts = raw?.explanation?.counts;
  if (!counts) return "";
  const groups = count(counts.required_groups);
  const techs = count(counts.required_technologies);
  if (!groups) return "";
  const groupText = `${groups} required ${groups === 1 ? "qualification" : "qualifications"}${counts.basis === "required" ? "" : " named"}`;
  if (techs <= groups) return groupText;
  return `${groupText} · ${techs} individual technologies mentioned (one of several options counts once)`;
}

// Asked before every AI analysis of a job (details panel): what is sent
// and what is not. Matching never needs it. Phase 3F: the one-step AI
// analysis is retired from the normal workflow (Decision 3); these lists
// describe what earlier analyses were sent.
export const AI_ANALYSIS_SENT = [
  "The job's title, company and description",
  "Your resume text and profile facts, with your name, email, phone, address and links removed",
  "Your profile's skill list - including skills you left out of matching (that choice applies to matching only)",
];
export const AI_ANALYSIS_NOT_SENT = ["Your job preferences", "Your contact details and links", "The local match and your evidence review choices"];

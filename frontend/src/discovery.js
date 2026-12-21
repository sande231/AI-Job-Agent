// Discover Jobs: list items, local filters, sorting and display helpers.
//
// Everything here works on data already in the browser. Nothing in this
// file calls the backend, and nothing guesses: a fact the posting does
// not state stays null and is shown as unknown.

import { AVAILABILITY_FILTERS, POSTING_DATE_FILTERS, freshnessOf, opportunityFreshnessOf, postingDateOf } from "./freshness.js";
import { duplicateInfo, runSummaryText } from "./duplicates.js";
import { LABEL_ORDER, MATCH_LABELS, localMatchOf, localTabFor } from "./localMatch.js";
import { fitItems } from "./preferences.js";
import { countLabel } from "./text.js";

export const TABS = [
  { id: "recommended", label: "Recommended" },
  { id: "other", label: "Other saved" },
  { id: "live", label: "Live Results" },
  { id: "skipped", label: "Skipped" },
];

// Saved jobs by their system status (backend services/match_policy.py).
// Recommended: strong (Discovered) and moderate (Review) matches.
// Other saved: kept for a look but not recommended - not enough
// information, claims that could not be verified (Needs review), or a
// low score after a reanalysis (Low match).
export const RECOMMENDED_STATUSES = ["Discovered", "Review"];
export const OTHER_SAVED_STATUSES = ["Needs review", "Low match"];
export const SAVED_TABS = ["recommended", "other"];

export function isSavedTab(tab) {
  return SAVED_TABS.includes(tab);
}

// The saved-jobs tab a status belongs in (null: moved to Applications).
export function savedTabFor(status) {
  if (RECOMMENDED_STATUSES.includes(status)) return "recommended";
  if (OTHER_SAVED_STATUSES.includes(status)) return "other";
  return null;
}

// Phase 3E: a saved job's tab follows its local match (Strong, Good or
// Worth reviewing, not excluded: Recommended; anything else: Other
// saved), never the AI score. Without a local match (an older backend):
// its status, as before. null: moved to Applications.
export function savedTabForJob(raw) {
  if (savedTabFor(raw?.status) === null) return null;
  return localTabFor(raw) || savedTabFor(raw?.status);
}

// The AI score breakdown (backend services/ai_service.py, SCORE_LIMITS).
export const SCORE_PARTS = [
  { key: "technical_skills", label: "Technical Skills", max: 40 },
  { key: "experience_projects", label: "Experience & Projects", max: 25 },
  { key: "education", label: "Education", max: 15 },
  { key: "role_relevance", label: "Role Relevance", max: 10 },
  { key: "preferred_qualifications", label: "Preferred Qualifications", max: 10 },
];

export const ARRANGEMENTS = ["Remote", "Hybrid", "Onsite"];
export const EMPLOYMENT_TYPES = ["Internship", "Full-time", "Part-time"];
export const MIN_MATCH_OPTIONS = [0, 55, 70, 80, 90];

export const DEFAULT_FILTERS = Object.freeze({
  query: "",
  location: "",
  arrangements: [],
  employment: [],
  minMatch: 0,
  statuses: [],
  preference: "any", // any | no-conflicts | conflicts | all-match
  skills: [],
  // Phase 3E (local match)
  labels: [],
  careerAreas: [],
  levels: [],
  needsReview: false,
  excluded: "any", // any | hide | only
  // Phase 4C: none chosen = every job (old, undated and possibly closed ones included).
  postingDates: [], // recent | older | unknown
  availability: [], // recently_observed | possibly_closed | closed | unknown
});

const SORTS = {
  best: "Best match",
  required: "Most required skills matched",
  "match-desc": "Highest AI score",
  "match-asc": "Lowest AI score",
  newest: "Newest posted",
  recent: "Recently found",
  company: "Company (A–Z)",
  source: "Search order",
};

// Plain names for the preference fields (the profile form's labels are
// written as questions, e.g. "Remote / hybrid / onsite").
export const PREFERENCE_NAMES = {
  job_title: "Job title",
  location: "Location",
  work_arrangement: "Work arrangement",
  employment_type: "Employment type",
  industry: "Industry",
};

// ---------------------------------------------------------------- items

function text(value) {
  return typeof value === "string" ? value.trim() : "";
}

function scoreOf(raw) {
  const value = raw?.match_score;
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

function validDate(value) {
  if (typeof value !== "string" || !value) {
    return null;
  }

  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? null : date;
}

function uniqueSkills(list) {
  const seen = new Set();
  const result = [];

  for (const skill of Array.isArray(list) ? list : []) {
    const name = text(skill);
    const key = name.toLowerCase();

    if (name && !seen.has(key)) {
      seen.add(key);
      result.push(name);
    }
  }

  return result;
}

// "complete" | "score-only" | "none" (same rule as the backend).
export function analysisKind(raw) {
  if (raw?.analysis_status === "score_only") return "score-only";
  if (raw?.analysis_status === "none") return "none";
  if (raw?.analysis_status === "complete") return "complete";

  const breakdown = raw?.score_breakdown;
  if (breakdown && typeof breakdown === "object" && Object.keys(breakdown).length > 0) {
    return "complete";
  }

  return scoreOf(raw) === null ? "none" : "score-only";
}

export function skipReasonKind(reason) {
  const value = text(reason).toLowerCase();

  if (value.startsWith("job already discovered")) return "duplicate";
  if (value.startsWith("does not fit your preferences")) return "preferences";
  if (value.startsWith("the posting has no description")) return "no-description";
  if (value.startsWith("ai analysis failed")) return "ai-failed";
  if (value.startsWith("match score below")) return "low-score";
  return "other";
}

function keyFor(raw, tab, index) {
  if (isSavedTab(tab) && raw?.id !== undefined && raw?.id !== null) {
    return `job-${raw.id}`;
  }

  const url = text(raw?.job_url).split("?")[0].toLowerCase();
  return `${tab}-${url || "item"}-${index}`;
}

const ANALYSIS_STATES = ["not_analyzed", "valid", "insufficient_information", "outdated", "unverified"];

// The backend's analysis_state (services/job_analysis.py), or one worked
// out from older responses that do not have it.
export function analysisState(raw) {
  if (ANALYSIS_STATES.includes(raw?.analysis_state)) return raw.analysis_state;

  const kind = analysisKind(raw);
  if (kind === "none") return "not_analyzed";
  if (kind === "score-only" || raw?.analysis_outdated === true) return "outdated";
  return "valid";
}

// A score that may be shown and ranked: not for an analysis whose claims
// could not be verified, nor for a posting without enough information.
function trustedScore(raw, state) {
  return state === "unverified" || state === "insufficient_information" ? null : scoreOf(raw);
}

function claimsOf(raw, status) {
  const claims = Array.isArray(raw?.analysis_checks?.claims) ? raw.analysis_checks.claims : [];
  return claims.filter((claim) => claim && claim.status === status && text(claim.skill));
}

// One entry of the job list, built from a backend job of any tab.
export function toListJob(raw, tab, index = 0) {
  const facts = raw?.posting_facts || {};
  const fit = fitItems(raw?.preference_fit).map((item) => ({ ...item, label: PREFERENCE_NAMES[item.key] || item.label }));
  const matching = uniqueSkills(raw?.matching_skills);
  const missing = uniqueSkills(raw?.missing_skills);
  const match = tab === "skipped" ? null : localMatchOf(raw);
  const saved = isSavedTab(tab);
  const state = saved ? analysisState(raw) : null;
  const checks = raw?.analysis_checks && typeof raw.analysis_checks === "object" ? raw.analysis_checks : null;
  const posting = postingOf(raw, facts);

  return {
    key: keyFor(raw, tab, index),
    tab,
    index,
    raw,
    id: raw?.id ?? null,
    title: text(raw?.title),
    company: text(raw?.company),
    location: text(raw?.location),
    score: saved ? trustedScore(raw, state) : scoreOf(raw),
    // The saved score even when it is not trusted (details only).
    savedScore: scoreOf(raw),
    status: text(raw?.status),
    analysis: tab === "live" ? "none" : analysisKind(raw),
    state,
    outdated: state === "outdated",
    injectionSuspected: checks?.injection_suspected === true,
    // AI claims that were not counted as matches (see analysis_checks).
    relatedClaims: claimsOf(raw, "related").map((claim) => ({
      skill: text(claim.skill),
      relatedTo: uniqueSkills(claim.related_to),
    })),
    unverifiedClaims: claimsOf(raw, "unverified").map((claim) => text(claim.skill)),
    removedAssumptions: Array.isArray(checks?.removed_sentences) ? checks.removed_sentences.length : 0,
    eligibility: (Array.isArray(raw?.eligibility_statements) ? raw.eligibility_statements : [])
      .filter((item) => item && text(item.quote))
      .map((item) => ({ topic: text(item.topic), quote: text(item.quote) })),
    arrangements: Array.isArray(facts.work_arrangements)
      ? facts.work_arrangements.filter((value) => ARRANGEMENTS.includes(value))
      : [],
    // For display: arrangements the location does not already say.
    extraArrangements: (Array.isArray(facts.work_arrangements) ? facts.work_arrangements : []).filter(
      (value) => ARRANGEMENTS.includes(value) && !text(raw?.location).toLowerCase().includes(value.toLowerCase())
    ),
    employment: EMPLOYMENT_TYPES.includes(facts.employment_type) ? facts.employment_type : null,
    // Phase 4C.1: the posting date a card shows (for several sources, the
    // earliest any source states - what its chip and filters use), with
    // postedAt (sorting) on the same date.
    posting,
    postedAt: posting ? posting.value.moment || posting.value.date : null,
    freshness: freshnessOf(raw),
    opportunityFreshness: opportunityFreshnessOf(raw),
    salary: facts.salary && typeof facts.salary === "object" ? facts.salary : null,
    partialDescription: facts.description_is_partial === true,
    matchingSkills: matching,
    missingSkills: missing,
    // The skills the posting names (local reading); without a local
    // match, the AI-identified ones (matching first). Empty = unknown.
    skills: match
      ? uniqueSkills(match.skills)
      : [...matching, ...missing.filter((skill) => !matching.some((m) => m.toLowerCase() === skill.toLowerCase()))],
    fit,
    // Preferences the job conflicts with: the local match's (all nine
    // preferences) when there is one.
    conflicts: match ? match.conflicts : fit.filter((item) => item.status === "conflict").map((item) => item.label),
    match,
    reason: text(raw?.reason),
    reasonKind: tab === "skipped" ? skipReasonKind(raw?.reason) : null,
    // Phase 4A: sample data, never a live posting.
    sample: isSampleJob(raw),
    // Phase 4B: one card per opportunity; how many sources it has and
    // how many other saved postings may be the same job.
    sources: tab === "live" || tab === "skipped" ? 1 : duplicateInfo(raw).sources,
    possibleDuplicates: tab === "live" || tab === "skipped" ? 0 : duplicateInfo(raw).possible,
  };
}

function postingOf(raw, facts) {
  return postingDateOf({ id: raw?.id ?? null, freshness: freshnessOf(raw), opportunity: opportunityFreshnessOf(raw), legacy: validDate(facts.posted_at) });
}

// Phase 4C: a card stands for its opportunity, so its freshness is the
// opportunity's (from every source); a posting alone is its own.
export function cardFreshness(job) {
  return job?.opportunityFreshness || job?.freshness || null;
}

export function toListJobs(rawJobs, tab) {
  return (Array.isArray(rawJobs) ? rawJobs : []).map((raw, index) => toListJob(raw, tab, index));
}

// ---------------------------------------------------------------- filters

function byFrequency(values) {
  const counts = new Map();

  for (const value of values) {
    const key = value.toLowerCase();
    const entry = counts.get(key) || { name: value, count: 0 };
    entry.count += 1;
    counts.set(key, entry);
  }

  return [...counts.values()].sort((a, b) => b.count - a.count || a.name.localeCompare(b.name));
}

// Only the choices the current jobs actually have.
export function filterOptions(jobs) {
  const list = Array.isArray(jobs) ? jobs : [];
  const matched = list.filter((job) => job.match);
  const labelCounts = Object.fromEntries(LABEL_ORDER.map((label) => [label, matched.filter((job) => job.match.label === label).length]));

  return {
    labels: LABEL_ORDER.filter((label) => labelCounts[label] > 0).map((label) => ({ value: label, label: MATCH_LABELS[label].text, count: labelCounts[label] })),
    careerAreas: byFrequency(matched.flatMap((job) => job.match.career.areas)).map((entry) => ({ value: entry.name, label: entry.name, count: entry.count })),
    levels: byFrequency(matched.map((job) => job.match.level.job).filter(Boolean)).map((entry) => ({ value: entry.name, label: entry.name, count: entry.count })),
    reviewCount: matched.filter((job) => job.match.needsReview).length,
    conflictCount: list.filter((job) => job.conflicts.length > 0).length,
    // Phase 3F: out of the main list - an excluded keyword or a strict preference.
    excludedCount: matched.filter((job) => job.match.excluded || job.match.filtered).length,
    locations: byFrequency(list.map((job) => job.location).filter(Boolean)).map((entry) => entry.name).sort((a, b) => a.localeCompare(b)),
    arrangements: ARRANGEMENTS.filter((value) => list.some((job) => job.arrangements.includes(value))),
    employment: EMPLOYMENT_TYPES.filter((value) => list.some((job) => job.employment === value)),
    statuses: [...new Set(list.map((job) => job.status).filter(Boolean))],
    hasScores: list.some((job) => job.score !== null),
    hasFit: list.some((job) => job.fit.length > 0),
    skills: byFrequency(list.flatMap((job) => job.skills)).slice(0, 30).map((entry) => entry.name),
    // Phase 4C: only saved jobs have freshness; choices with no job are left out.
    postingDates: POSTING_DATE_FILTERS.map(([value, label]) => ({
      value, label, count: list.filter((job) => cardFreshness(job)?.age === value).length,
    })).filter((option) => option.count > 0),
    availability: AVAILABILITY_FILTERS.map(([value, label]) => ({
      value, label, count: list.filter((job) => cardFreshness(job)?.availability === value).length,
    })).filter((option) => option.count > 0),
  };
}

function includesText(job, token) {
  return [job.title, job.company, job.location].some((value) => value.toLowerCase().includes(token));
}

function sameText(a, b) {
  return a.toLowerCase() === b.toLowerCase();
}

export function filterJobs(jobs, filters = DEFAULT_FILTERS) {
  const f = { ...DEFAULT_FILTERS, ...filters };
  const tokens = f.query.toLowerCase().split(/\s+/).filter(Boolean);

  return (Array.isArray(jobs) ? jobs : []).filter((job) => {
    if (tokens.length && !tokens.every((token) => includesText(job, token))) return false;
    if (f.location && !sameText(job.location, f.location)) return false;
    if (f.arrangements.length && !job.arrangements.some((value) => f.arrangements.includes(value))) return false;
    if (f.employment.length && !f.employment.includes(job.employment)) return false;
    if (f.minMatch > 0 && (job.score === null || job.score < f.minMatch)) return false;
    if (f.statuses.length && !f.statuses.includes(job.status)) return false;
    if (f.preference === "no-conflicts" && job.conflicts.length > 0) return false;
    if (f.preference === "conflicts" && job.conflicts.length === 0) return false;
    if (f.labels.length && !(job.match && f.labels.includes(job.match.label))) return false;
    if (f.careerAreas.length && !(job.match && job.match.career.areas.some((area) => f.careerAreas.includes(area)))) return false;
    if (f.levels.length && !(job.match && f.levels.includes(job.match.level.job))) return false;
    if (f.needsReview && !job.match?.needsReview) return false;
    if (f.excluded === "hide" && (job.match?.excluded || job.match?.filtered)) return false;
    if (f.excluded === "only" && !(job.match?.excluded || job.match?.filtered)) return false;
    if (f.preference === "all-match" && (job.fit.length === 0 || job.fit.some((item) => item.status !== "match"))) return false;
    if (f.skills.length && !f.skills.every((skill) => job.skills.some((name) => sameText(name, skill)))) return false;
    if (f.postingDates.length && !f.postingDates.includes(cardFreshness(job)?.age)) return false;
    if (f.availability.length && !f.availability.includes(cardFreshness(job)?.availability)) return false;
    return true;
  });
}

// Removable chips for the filters in use.
export function activeFilterChips(filters = DEFAULT_FILTERS) {
  const f = { ...DEFAULT_FILTERS, ...filters };
  const chips = [];
  const without = (key, value) => (current) => ({
    ...current,
    [key]: current[key].filter((item) => item !== value),
  });

  if (f.query.trim()) chips.push({ key: "query", label: `“${f.query.trim()}”`, clear: (c) => ({ ...c, query: "" }) });
  if (f.location) chips.push({ key: "location", label: f.location, clear: (c) => ({ ...c, location: "" }) });
  for (const value of f.arrangements) chips.push({ key: `arr-${value}`, label: value, clear: without("arrangements", value) });
  for (const value of f.employment) chips.push({ key: `emp-${value}`, label: value, clear: without("employment", value) });
  for (const value of f.labels) chips.push({ key: `label-${value}`, label: MATCH_LABELS[value]?.text || value, clear: without("labels", value) });
  for (const value of f.careerAreas) chips.push({ key: `area-${value}`, label: value, clear: without("careerAreas", value) });
  for (const value of f.levels) chips.push({ key: `level-${value}`, label: value, clear: without("levels", value) });
  if (f.needsReview) chips.push({ key: "review", label: "Needs review", clear: (c) => ({ ...c, needsReview: false }) });
  if (f.excluded === "hide") chips.push({ key: "excluded", label: "Hide filtered out", clear: (c) => ({ ...c, excluded: "any" }) });
  if (f.excluded === "only") chips.push({ key: "excluded", label: "Filtered out", clear: (c) => ({ ...c, excluded: "any" }) });
  if (f.minMatch > 0) chips.push({ key: "minMatch", label: `AI score ${f.minMatch}+`, clear: (c) => ({ ...c, minMatch: 0 }) });
  for (const value of f.statuses) chips.push({ key: `status-${value}`, label: `Status: ${value}`, clear: without("statuses", value) });
  if (f.preference === "no-conflicts") chips.push({ key: "pref", label: "No preference conflicts", clear: (c) => ({ ...c, preference: "any" }) });
  if (f.preference === "conflicts") chips.push({ key: "pref", label: "Preference conflicts", clear: (c) => ({ ...c, preference: "any" }) });
  if (f.preference === "all-match") chips.push({ key: "pref", label: "Matches all preferences", clear: (c) => ({ ...c, preference: "any" }) });
  for (const value of f.skills) chips.push({ key: `skill-${value}`, label: `Skill: ${value}`, clear: without("skills", value) });
  for (const [value, label] of POSTING_DATE_FILTERS) {
    if (f.postingDates.includes(value)) chips.push({ key: `posted-${value}`, label, clear: without("postingDates", value) });
  }
  for (const [value, label] of AVAILABILITY_FILTERS) {
    if (f.availability.includes(value)) chips.push({ key: `avail-${value}`, label, clear: without("availability", value) });
  }

  return chips;
}

export function toggleValue(list, value) {
  return list.includes(value) ? list.filter((item) => item !== value) : [...list, value];
}

// ---------------------------------------------------------------- sorting

// The sorts the data supports, for one tab.
export function sortOptions(jobs, tab) {
  const list = Array.isArray(jobs) ? jobs : [];
  const ids = [];

  if (list.some((job) => job.match && job.match.rank !== null)) ids.push("best");
  if (list.some((job) => job.match)) ids.push("required");
  if (list.some((job) => job.score !== null)) ids.push("match-desc", "match-asc");
  if (list.some((job) => job.postedAt)) ids.push("newest");
  if (isSavedTab(tab)) ids.push("recent");
  ids.push("company");
  if (!isSavedTab(tab)) ids.push("source");

  return ids.map((id) => ({ id, label: SORTS[id] }));
}

export function defaultSort(tab, jobs) {
  const options = sortOptions(jobs, tab).map((option) => option.id);

  if (tab !== "live" && options.includes("best")) return "best";
  if (tab !== "live" && options.includes("match-desc")) return "match-desc";
  return isSavedTab(tab) ? "recent" : "source";
}

// A sort that is still valid for these jobs (falls back to the default).
export function effectiveSort(sort, tab, jobs) {
  return sortOptions(jobs, tab).some((option) => option.id === sort) ? sort : defaultSort(tab, jobs);
}

function nullsLast(a, b, compare) {
  if (a === null && b === null) return 0;
  if (a === null) return 1;
  if (b === null) return -1;
  return compare(a, b);
}

// Score sorts rank current analyses first, then outdated ones (kept for
// reference, never shown as fresh), then jobs without a score - the same
// order as the Dashboard's top jobs.
const scoreRank = (job) => (job.score === null ? 2 : job.outdated ? 1 : 0);

export function sortJobs(jobs, sort) {
  const list = [...(Array.isArray(jobs) ? jobs : [])];
  const byTitle = (a, b) => a.title.localeCompare(b.title) || a.index - b.index;
  const rank = (job) => (job.match && job.match.rank !== null ? job.match.rank : null);
  const compare = {
    // The server's order (docs/PHASE3E_RANKING_POLICY.md): the same on
    // every page.
    best: (a, b) => nullsLast(rank(a), rank(b), (x, y) => x - y) || a.index - b.index,
    required: (a, b) =>
      nullsLast(a.match?.required.covered ?? null, b.match?.required.covered ?? null, (x, y) => y - x) ||
      nullsLast(a.match?.required.verified ?? null, b.match?.required.verified ?? null, (x, y) => y - x) ||
      nullsLast(rank(a), rank(b), (x, y) => x - y) ||
      a.index - b.index,
    "match-desc": (a, b) => scoreRank(a) - scoreRank(b) || nullsLast(a.score, b.score, (x, y) => y - x) || byTitle(a, b),
    "match-asc": (a, b) => scoreRank(a) - scoreRank(b) || nullsLast(a.score, b.score, (x, y) => x - y) || byTitle(a, b),
    newest: (a, b) => nullsLast(a.postedAt, b.postedAt, (x, y) => y - x) || byTitle(a, b),
    recent: (a, b) => nullsLast(a.id, b.id, (x, y) => y - x) || a.index - b.index,
    company: (a, b) => (a.company || "￿").localeCompare(b.company || "￿") || byTitle(a, b),
    source: (a, b) => a.index - b.index,
  }[sort];

  return compare ? list.sort(compare) : list;
}

// ---------------------------------------------------------------- display

// The app's one score policy (backend services/match_policy.py): 70-100
// Strong, 55-69 Moderate, 0-54 Low match. Provisional product
// thresholds, not probabilities. Visual label only - the score itself is
// never changed.
export const STRONG_MIN = 70;
export const MODERATE_MIN = 55;

export function matchCategory(score) {
  if (typeof score !== "number" || !Number.isFinite(score)) return { label: "Not analyzed", tone: "neutral" };
  if (score >= STRONG_MIN) return { label: "Strong match", tone: "success" };
  if (score >= MODERATE_MIN) return { label: "Moderate match", tone: "warning" };
  return { label: "Low match", tone: "error" };
}

// The label for a saved job's analysis state. No match label at all when
// the analysis cannot be trusted or there was not enough to analyze.
export function stateCategory(state, score) {
  if (state === "insufficient_information") return { label: "Not enough information", tone: "neutral" };
  // Not "Needs review": that is already the job's status badge.
  if (state === "unverified") return { label: "Unverified claims", tone: "warning" };
  if (state === "failed") return { label: "Analysis failed", tone: "error" };
  return matchCategory(score);
}

// Rows for the score bars. value is null when the part was not saved.
export function breakdownRows(breakdown) {
  const source = breakdown && typeof breakdown === "object" ? breakdown : {};

  return SCORE_PARTS.map(({ key, label, max }) => {
    const raw = source[key];
    const value = typeof raw === "number" && Number.isFinite(raw) ? Math.min(Math.max(raw, 0), max) : null;

    return { key, label, max, value, percent: value === null ? 0 : Math.round((value / max) * 100) };
  });
}

const DAY = 24 * 60 * 60 * 1000;

export function postingAge(postedAt, now = new Date()) {
  if (!(postedAt instanceof Date) || Number.isNaN(postedAt.getTime())) return "";

  const days = Math.floor((now.getTime() - postedAt.getTime()) / DAY);

  if (days < 0) return "";
  if (days === 0) return "Today";
  if (days === 1) return "1 day ago";
  if (days <= 30) return `${days} days ago`;
  return "Over a month ago";
}

export function formatDate(date, locale) {
  return date instanceof Date && !Number.isNaN(date.getTime())
    ? date.toLocaleDateString(locale, { year: "numeric", month: "short", day: "numeric" })
    : "";
}

const SALARY_PERIODS = { hour: " per hour", day: " per day", week: " per week", month: " per month", year: " per year" };

// Phase 4B: only what the source stated - no currency or period is
// assumed (a job board's amounts often state neither).
export function formatSalary(salary, locale = "en-US") {
  const parts = salaryParts(salary, locale);
  return parts ? parts.amount + (parts.missing ? ` (${parts.missing} not stated)` : "") : "";
}

// { amount: "52,000 – 61,000 per year", missing: "currency" | "currency and period" | "" }
export function salaryParts(salary, locale = "en-US") {
  if (!salary) return null;

  const currency = typeof salary.currency === "string" && /^[A-Z]{3}$/.test(salary.currency) ? salary.currency : null;
  const money = (value) => {
    if (currency) {
      try {
        return new Intl.NumberFormat(locale, { style: "currency", currency, maximumFractionDigits: 0 }).format(value);
      } catch {
        return `${new Intl.NumberFormat(locale, { maximumFractionDigits: 0 }).format(value)} ${currency}`;
      }
    }
    return new Intl.NumberFormat(locale, { maximumFractionDigits: 0 }).format(value);
  };
  const low = typeof salary.min === "number" ? salary.min : null;
  const high = typeof salary.max === "number" ? salary.max : null;
  let amount = "";
  if (low !== null && high !== null && low !== high) amount = `${money(low)} – ${money(high)}`;
  else if (low !== null || high !== null) amount = money(low ?? high);
  if (!amount) return null;
  const period = SALARY_PERIODS[salary.period] || "";
  const missing = [!currency && "currency", !period && "period"].filter(Boolean);
  return { amount: amount + period, missing: missing.join(" and ") };
}

// Paragraphs and bullet lists from plain posting text.
export function descriptionBlocks(value) {
  const blocks = [];
  const lines = (typeof value === "string" ? value : "").replace(/\r\n?/g, "\n").split("\n");
  let paragraph = [];
  let list = null;

  const flushParagraph = () => {
    if (paragraph.length) {
      blocks.push({ type: "p", text: paragraph.join(" ") });
      paragraph = [];
    }
  };
  const flushList = () => {
    if (list) {
      blocks.push({ type: "ul", items: list });
      list = null;
    }
  };

  for (const rawLine of lines) {
    const line = rawLine.trim();
    const bullet = line.match(/^(?:[•●▪◦*-]|\d+[.)])\s+(.*)$/);

    if (!line) {
      flushParagraph();
      flushList();
    } else if (bullet) {
      flushParagraph();
      list = list || [];
      list.push(bullet[1]);
    } else {
      flushList();
      paragraph.push(line);
    }
  }

  flushParagraph();
  flushList();
  return blocks;
}

export const LONG_DESCRIPTION = 1200;

// What the last "Find & Save Jobs" run did, from its real response.
// ------------------------------------------------- sources (Phase 4A)

// The built-in demonstration jobs. Never live postings, never shown in
// place of a live search that failed.
export const SAMPLE_SOURCE = "Sample Jobs";

export function isSampleJob(raw) {
  return text(raw?.source) === SAMPLE_SOURCE;
}

// "Source: ..." in the job details: where the posting came from, and
// whether it is a live result not saved yet or sample data.
export function sourceText(raw, tab) {
  const source = text(raw?.source);
  if (!source) return "";
  if (isSampleJob(raw)) return `${source} - sample data for trying the app, not a live posting`;
  if (tab === "live") return `${source} - live result, not saved`;
  return source;
}

// What the person should know about the last search besides its jobs: a
// job board that stopped early (the jobs it returned are kept), one that
// could not be searched while another could, and results that could not
// be used. Empty when the search was complete.
export function providerNotes(result) {
  const providers = Array.isArray(result?.providers) ? result.providers : [];
  const notes = [];
  for (const provider of providers) {
    if (!provider || typeof provider !== "object") continue;
    const name = text(provider.name) || "The job board";
    const message = text(provider.message);
    if (provider.status === "partial") {
      const searches =
        typeof provider.searches_run === "number" && typeof provider.searches_planned === "number" && provider.searches_planned > 0
          ? ` ${provider.searches_run} of ${countLabel(provider.searches_planned, "search", "searches")} finished.`
          : "";
      notes.push(`Incomplete results from ${name}: ${message || "it stopped early."}${searches} The jobs it returned were kept.`);
    } else if (provider.failure) {
      notes.push(`${name} could not be searched: ${message || "it returned an error."}`);
    }
  }
  const unusable = typeof result?.unusable_postings === "number" ? result.unusable_postings : 0;
  if (unusable > 0) {
    notes.push(
      `${countLabel(unusable, "result")} from the job board could not be used (no title, or no safe link) and ${unusable === 1 ? "was" : "were"} left out.`
    );
  }
  return notes;
}

export function discoverySummary(result) {
  const skipped = Array.isArray(result?.skipped_jobs) ? result.skipped_jobs : [];
  const count = (kind) => skipped.filter((job) => skipReasonKind(job.reason) === kind).length;

  return {
    // Phase 4B: the run's counts (searches, postings, sources).
    run: runSummaryText(result?.run_summary),
    // Phase 4A: the search stopped early or left results out.
    incomplete: result?.partial === true,
    providerNotes: providerNotes(result),
    checked: typeof result?.jobs_checked === "number" ? result.jobs_checked : null,
    saved: typeof result?.saved_count === "number" ? result.saved_count : 0,
    // Phase 4B: new jobs among the saved postings (a posting can be another
    // source of a job already saved); null without a run summary.
    newJobs: typeof result?.run_summary?.postings?.new_jobs === "number" ? result.run_summary.postings.new_jobs : null,
    skipped: skipped.length,
    duplicates: count("duplicate"),
    changedDescriptions: skipped.filter((job) => /description changed/i.test(job.reason || "")).length,
    preferences: count("preferences"),
    noDescription: count("no-description"),
    // Saved for a look, without a score: the posting said too little.
    notEnoughInformation: (Array.isArray(result?.saved_jobs) ? result.saved_jobs : []).filter(
      (job) => job?.analysis_state === "insufficient_information"
    ).length,
    needsReview: (Array.isArray(result?.saved_jobs) ? result.saved_jobs : []).filter(
      (job) => job?.analysis_state === "unverified"
    ).length,
    aiFailed: count("ai-failed"),
    lowScore: count("low-score"),
    // Phase 3E: new jobs whose local match puts them in "Recommended"
    // (null: an older response without local matches).
    recommended: (Array.isArray(result?.saved_jobs) ? result.saved_jobs : []).some((job) => job?.local_match)
      ? result.saved_jobs.filter((job) => localTabFor(job) === "recommended").length
      : null,
  };
}

const PREFERENCE_LABELS = [
  ["preferred_job_titles", "Titles"],
  ["preferred_locations", "Locations"],
  ["work_arrangements", "Work arrangement"],
  ["employment_types", "Employment"],
  ["preferred_industries", "Industries"],
];

// The search preferences the profile has set, for the summary.
export function preferenceSummary(profile) {
  if (!profile || typeof profile !== "object") return [];

  return PREFERENCE_LABELS.flatMap(([key, label]) => {
    const values = uniqueSkills(profile[key]);
    return values.length ? [{ key, label, values }] : [];
  });
}

// Which ends of a horizontally scrolled row hide content (1px tolerance
// for rounding). Used by the Discover tabs (Phase 3F, visual review item 1).
export function overflowSides({ scrollLeft, scrollWidth, clientWidth }) {
  return {
    before: scrollLeft > 1,
    after: scrollLeft + clientWidth < scrollWidth - 1,
  };
}

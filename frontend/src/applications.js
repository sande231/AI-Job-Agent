// The Applications workspace: summary counts, search, filters, sorting,
// next actions and status-change rules. Pure functions (no React, no
// API calls), so they are easy to test.
//
// The rules mirror backend/services/application_lifecycle.py and the
// routes in backend/main.py; the backend always has the last word.

import { NOT_SUBMITTED, STATUSES, isSubmitted } from "./lifecycle.js";

export const VIEWS = [
  { id: "table", label: "Table" },
  { id: "board", label: "Board" },
  { id: "list", label: "List" },
];

const SUBMITTED_STATUSES = ["Applied", "Assessment", "Interview", "Offer", "Rejected"];

export const MATCH_OPTIONS = [
  { id: "any", label: "Any match" },
  { id: "50", label: "50%+" },
  { id: "60", label: "60%+" },
  { id: "70", label: "70%+" },
  { id: "80", label: "80%+" },
  { id: "90", label: "90%+" },
  { id: "none", label: "Not analyzed" },
];

export const DEADLINE_OPTIONS = [
  { id: "any", label: "Any deadline" },
  { id: "next7", label: "Due in the next 7 days" },
  { id: "next30", label: "Due in the next 30 days" },
  { id: "overdue", label: "Deadline passed" },
  { id: "none", label: "No deadline" },
];

export const INTERVIEW_OPTIONS = [
  { id: "any", label: "Any" },
  { id: "upcoming", label: "Upcoming interview" },
  { id: "scheduled", label: "Interview date set" },
  { id: "missing", label: "Interview status without a date" },
];

export const DEFAULT_FILTERS = Object.freeze({
  query: "",
  statuses: [],
  submitted: false, // "Submitted" summary: every application really sent
  match: "any",
  appliedFrom: "",
  appliedTo: "",
  deadline: "any",
  interview: "any",
  missingDate: false,
  needsReview: false,
});

export const SORT_PRESETS = [
  { id: "newest", label: "Newest application", sort: { key: "applied", dir: "desc" } },
  { id: "oldest", label: "Oldest application", sort: { key: "applied", dir: "asc" } },
  { id: "match", label: "Highest match", sort: { key: "match", dir: "desc" } },
  { id: "deadline", label: "Upcoming deadline", sort: { key: "deadline", dir: "asc" } },
  { id: "interview", label: "Upcoming interview", sort: { key: "interview", dir: "asc" } },
  { id: "company", label: "Company (A–Z)", sort: { key: "company", dir: "asc" } },
];

export const DEFAULT_SORT = Object.freeze({ key: "applied", dir: "desc" });
export const SORT_KEYS = ["applied", "company", "title", "location", "match", "status", "deadline", "interview", "added"];
export const PAGE_SIZE = 50;

// ---------------------------------------------------------------- dates

const DAY = 24 * 60 * 60 * 1000;

function text(value) {
  return typeof value === "string" ? value.trim() : "";
}

// "YYYY-MM-DD" (optionally with a time) -> local Date, or null.
export function parseDay(value) {
  const match = text(value).match(/^(\d{4})-(\d{2})-(\d{2})/);

  if (!match) {
    return null;
  }

  const [year, month, day] = match.slice(1).map(Number);
  const date = new Date(year, month - 1, day);

  return date.getFullYear() === year && date.getMonth() === month - 1 && date.getDate() === day ? date : null;
}

// "YYYY-MM-DD HH:MM[:SS]" (the backend's interview format) -> Date, or null.
export function parseDateTime(value) {
  const match = text(value).match(/^(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2})(?::(\d{2}))?$/);

  if (!match) {
    return parseDay(value);
  }

  const [year, month, day, hour, minute] = match.slice(1, 6).map(Number);
  const date = new Date(year, month - 1, day, hour, minute);

  return Number.isNaN(date.getTime()) || date.getDate() !== day ? null : date;
}

function startOfDay(date) {
  return new Date(date.getFullYear(), date.getMonth(), date.getDate());
}

// Whole days from today to the date (negative = in the past).
export function daysUntil(value, now = new Date()) {
  const date = value instanceof Date ? value : parseDay(value);

  return date ? Math.round((startOfDay(date) - startOfDay(now)) / DAY) : null;
}

export function formatDay(value, now = new Date()) {
  const date = value instanceof Date ? value : parseDay(value);

  if (!date) {
    return "";
  }

  const options = { month: "short", day: "numeric" };

  if (date.getFullYear() !== now.getFullYear()) {
    options.year = "numeric";
  }

  return date.toLocaleDateString("en-US", options);
}

// "Dec 9, 2026" (always with the year).
export function formatFullDay(value) {
  const date = value instanceof Date ? value : parseDay(value);
  return date ? date.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" }) : "";
}

export function formatDateTime(value, now = new Date()) {
  const date = parseDateTime(value);

  if (!date) {
    return "";
  }

  const hasTime = /\d{2}:\d{2}/.test(text(value));
  const day = date.toLocaleDateString("en-US", { weekday: "short", month: "short", day: "numeric", ...(date.getFullYear() !== now.getFullYear() ? { year: "numeric" } : {}) });

  return hasTime ? `${day}, ${date.toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit" })}` : day;
}

export function todayIso(now = new Date()) {
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
}

// Same rules as parse_applied_date() on the server. "" = valid.
export function appliedDateError(value, now = new Date()) {
  const raw = text(value);

  if (!/^\d{4}-\d{2}-\d{2}$/.test(raw) || !parseDay(raw)) {
    return "Enter the date as YYYY-MM-DD, e.g. 2026-12-15.";
  }

  if (raw > todayIso(now)) {
    return "The application date cannot be in the future.";
  }

  if (Number(raw.slice(0, 4)) < 2000) {
    return "Please check the year of the application date.";
  }

  return "";
}

// A datetime-local value ("YYYY-MM-DDTHH:MM") -> the backend format, or "".
export function interviewValue(value) {
  const match = text(value).match(/^(\d{4}-\d{2}-\d{2})T(\d{2}:\d{2})$/);

  return match && parseDay(match[1]) ? `${match[1]} ${match[2]}:00` : "";
}

// The backend value -> a datetime-local value for the input.
export function interviewInputValue(value) {
  const match = text(value).match(/^(\d{4}-\d{2}-\d{2})[ T](\d{2}:\d{2})/);

  return match ? `${match[1]}T${match[2]}` : "";
}

// ---------------------------------------------------------------- statuses

export function isLegacyStatus(status) {
  return !STATUSES.includes(status);
}

// Applications that really were sent - the same rule as the dashboard.
export { isSubmitted };

export function matchScore(application) {
  const value = application?.match_score;
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

// ---------------------------------------------------------------- summary

// The summary strip. Counts use each application's current status (there
// is no status history). "Submitted" is a separate total of everything
// really sent (Applied, Assessment, Interview, Offer, Rejected, and
// Withdrawn with a date) - it overlaps the stage counts on purpose and is
// never added to them.
export function summaryItems(applications) {
  const list = Array.isArray(applications) ? applications : [];
  const count = (status) => list.filter((application) => application.status === status).length;
  const legacy = [...new Set(list.map((application) => application.status).filter((status) => isLegacyStatus(status)))];
  const applied = count("Applied");
  const submitted = list.filter(isSubmitted).length;

  const items = [
    { key: "Saved", label: "Saved", count: count("Saved"), patch: { statuses: ["Saved"], submitted: false } },
    { key: "Preparing", label: "Preparing", count: count("Preparing"), patch: { statuses: ["Preparing"], submitted: false } },
    {
      key: "submitted",
      label: "Submitted",
      count: submitted,
      patch: { statuses: [], submitted: true },
      hint: `All applications you sent, at any stage. ${applied} currently Applied (waiting for a response).`,
    },
    { key: "Assessment", label: "Assessments", count: count("Assessment"), patch: { statuses: ["Assessment"], submitted: false } },
    { key: "Interview", label: "Interviews", count: count("Interview"), patch: { statuses: ["Interview"], submitted: false } },
    { key: "Offer", label: "Offers", count: count("Offer"), patch: { statuses: ["Offer"], submitted: false } },
    { key: "Rejected", label: "Rejected", count: count("Rejected"), patch: { statuses: ["Rejected"], submitted: false } },
    { key: "Withdrawn", label: "Withdrawn", count: count("Withdrawn"), patch: { statuses: ["Withdrawn"], submitted: false } },
  ];

  if (legacy.length) {
    items.push({
      key: "legacy",
      label: "Older status",
      count: list.filter((application) => isLegacyStatus(application.status)).length,
      patch: { statuses: legacy, submitted: false },
      hint: `Statuses from an older version: ${legacy.join(", ")}. Review them with Review Statuses.`,
    });
  }

  return items;
}

export function isSummaryActive(item, filters) {
  const f = { ...DEFAULT_FILTERS, ...filters };

  if (item.key === "submitted") {
    return f.submitted && f.statuses.length === 0;
  }

  return !f.submitted && f.statuses.length === item.patch.statuses.length && item.patch.statuses.every((status) => f.statuses.includes(status));
}

// ---------------------------------------------------------------- filters

function includesText(application, token) {
  return [application.company, application.title, application.location].some((value) => text(value).toLowerCase().includes(token));
}

export function filterApplications(applications, filters = DEFAULT_FILTERS, { reviewIds = new Set(), now = new Date() } = {}) {
  const f = { ...DEFAULT_FILTERS, ...filters };
  const tokens = f.query.toLowerCase().split(/\s+/).filter(Boolean);

  return (Array.isArray(applications) ? applications : []).filter((application) => {
    if (tokens.length && !tokens.every((token) => includesText(application, token))) return false;
    if (f.statuses.length && !f.statuses.includes(application.status)) return false;
    if (f.submitted && !isSubmitted(application)) return false;

    const score = matchScore(application);
    if (f.match === "none" && score !== null) return false;
    if (/^\d+$/.test(f.match) && (score === null || score < Number(f.match))) return false;

    if (f.appliedFrom || f.appliedTo) {
      const applied = parseDay(application.date_applied) ? text(application.date_applied).slice(0, 10) : "";
      if (!applied) return false;
      if (f.appliedFrom && applied < f.appliedFrom) return false;
      if (f.appliedTo && applied > f.appliedTo) return false;
    }

    const deadlineDays = daysUntil(application.deadline, now);
    if (f.deadline === "next7" && (deadlineDays === null || deadlineDays < 0 || deadlineDays > 7)) return false;
    if (f.deadline === "next30" && (deadlineDays === null || deadlineDays < 0 || deadlineDays > 30)) return false;
    if (f.deadline === "overdue" && (deadlineDays === null || deadlineDays >= 0)) return false;
    if (f.deadline === "none" && deadlineDays !== null) return false;

    const interview = parseDateTime(application.interview_date);
    if (f.interview === "upcoming" && (!interview || interview < now)) return false;
    if (f.interview === "scheduled" && !interview) return false;
    if (f.interview === "missing" && !(application.status === "Interview" && !interview)) return false;

    if (f.missingDate && !(isSubmitted(application) && !parseDay(application.date_applied))) return false;
    if (f.needsReview && !reviewIds.has(application.id)) return false;

    return true;
  });
}

export function activeChips(filters = DEFAULT_FILTERS) {
  const f = { ...DEFAULT_FILTERS, ...filters };
  const chips = [];
  const label = (options, id) => options.find((option) => option.id === id)?.label || id;

  if (f.query.trim()) chips.push({ key: "query", label: `“${f.query.trim()}”`, clear: (c) => ({ ...c, query: "" }) });
  if (f.submitted) chips.push({ key: "submitted", label: "Submitted (any stage)", clear: (c) => ({ ...c, submitted: false }) });
  for (const status of f.statuses) {
    chips.push({ key: `status-${status}`, label: status, clear: (c) => ({ ...c, statuses: c.statuses.filter((s) => s !== status) }) });
  }
  if (f.match !== "any") chips.push({ key: "match", label: f.match === "none" ? "Not analyzed" : `${f.match}%+ match`, clear: (c) => ({ ...c, match: "any" }) });
  if (f.appliedFrom || f.appliedTo) {
    const range = f.appliedFrom && f.appliedTo ? `${f.appliedFrom} to ${f.appliedTo}` : f.appliedFrom ? `from ${f.appliedFrom}` : `until ${f.appliedTo}`;
    chips.push({ key: "applied", label: `Applied ${range}`, clear: (c) => ({ ...c, appliedFrom: "", appliedTo: "" }) });
  }
  if (f.deadline !== "any") chips.push({ key: "deadline", label: label(DEADLINE_OPTIONS, f.deadline), clear: (c) => ({ ...c, deadline: "any" }) });
  if (f.interview !== "any") chips.push({ key: "interview", label: label(INTERVIEW_OPTIONS, f.interview), clear: (c) => ({ ...c, interview: "any" }) });
  if (f.missingDate) chips.push({ key: "missingDate", label: "Missing applied date", clear: (c) => ({ ...c, missingDate: false }) });
  if (f.needsReview) chips.push({ key: "needsReview", label: "Needs review", clear: (c) => ({ ...c, needsReview: false }) });

  return chips;
}

// Statuses to offer in the filter: the lifecycle plus any older status in use.
export function statusFilterOptions(applications) {
  const legacy = [...new Set((applications || []).map((application) => application.status).filter((status) => status && isLegacyStatus(status)))];
  return [...STATUSES, ...legacy];
}

// ---------------------------------------------------------------- sorting

function compareText(a, b) {
  return text(a).localeCompare(text(b), undefined, { sensitivity: "base" });
}

// Upcoming first (soonest), then past dates (most recent first), then none.
function upcomingRank(date, now) {
  if (!date) return [2, 0];
  return date >= startOfDay(now) ? [0, date.getTime()] : [1, -date.getTime()];
}

export function sortApplications(applications, sort = DEFAULT_SORT, now = new Date()) {
  const { key, dir } = { ...DEFAULT_SORT, ...sort };
  const sign = dir === "asc" ? 1 : -1;
  const list = [...(Array.isArray(applications) ? applications : [])];
  const byNewest = (a, b) => (b.id ?? 0) - (a.id ?? 0);

  const nullsLast = (a, b, compare) => {
    if (a === null && b === null) return 0;
    if (a === null) return 1;
    if (b === null) return -1;
    return sign * compare(a, b);
  };

  const comparators = {
    applied: (a, b) => nullsLast(parseDay(a.date_applied), parseDay(b.date_applied), (x, y) => x - y),
    match: (a, b) => nullsLast(matchScore(a), matchScore(b), (x, y) => x - y),
    company: (a, b) => nullsLast(text(a.company) || null, text(b.company) || null, compareText),
    title: (a, b) => nullsLast(text(a.title) || null, text(b.title) || null, compareText),
    location: (a, b) => nullsLast(text(a.location) || null, text(b.location) || null, compareText),
    status: (a, b) => {
      const rank = (application) => (STATUSES.includes(application.status) ? STATUSES.indexOf(application.status) : STATUSES.length);
      return sign * (rank(a) - rank(b));
    },
    added: (a, b) => sign * ((a.id ?? 0) - (b.id ?? 0)),
  };

  for (const dateKey of ["deadline", "interview"]) {
    const read = dateKey === "deadline" ? (application) => parseDay(application.deadline) : (application) => parseDateTime(application.interview_date);

    comparators[dateKey] = (a, b) => {
      const da = read(a);
      const db = read(b);

      if (dir === "asc") {
        const [ra, va] = upcomingRank(da, now);
        const [rb, vb] = upcomingRank(db, now);
        return ra - rb || va - vb;
      }

      return nullsLast(da, db, (x, y) => x - y);
    };
  }

  const compare = comparators[key] || comparators.applied;
  return list.sort((a, b) => compare(a, b) || byNewest(a, b));
}

export function presetFor(sort) {
  return SORT_PRESETS.find((preset) => preset.sort.key === sort?.key && preset.sort.dir === sort?.dir)?.id || "";
}

// Clicking a column header: same column flips the direction.
export function nextSort(current, key) {
  if (current?.key === key) {
    return { key, dir: current.dir === "asc" ? "desc" : "asc" };
  }

  const startsHigh = ["applied", "match", "added"].includes(key);
  return { key, dir: startsHigh ? "desc" : "asc" };
}

export function paginate(list, page, size = PAGE_SIZE) {
  const pages = Math.max(1, Math.ceil(list.length / size));
  const current = Math.min(Math.max(1, page || 1), pages);

  return { items: list.slice((current - 1) * size, current * size), page: current, pages, start: list.length ? (current - 1) * size + 1 : 0, end: Math.min(current * size, list.length) };
}

// Board columns: the lifecycle, plus one for older statuses if any.
export function boardColumns(applications) {
  const list = Array.isArray(applications) ? applications : [];
  const columns = STATUSES.map((status) => ({ status, applications: list.filter((application) => application.status === status) }));
  const legacy = list.filter((application) => isLegacyStatus(application.status));

  if (legacy.length) {
    columns.push({ status: "Older status", legacy: true, applications: legacy });
  }

  return columns;
}

// What dropping `application` on a board column would do, for the drop
// highlight: "allowed", "confirm" (a dialog asks first), "blocked" (the
// backend would refuse; also any older-status column) or "same".
export function boardDropState(application, column) {
  if (!application) return null;
  if (column.legacy) return "blocked";
  const plan = planStatusChange(application, column.status);
  if (plan.type === "none") return "same";
  if (plan.type === "blocked") return "blocked";
  if (plan.type === "direct") return "allowed";
  return "confirm";
}

// ---------------------------------------------------------------- next action

// What to do next, from the stored data only (never invented dates or
// replies). kind tells the UI which part of the details panel to open.
export function nextActions(application, now = new Date()) {
  const status = application?.status;
  const deadlineDays = daysUntil(application?.deadline, now);
  const deadline = formatDay(application?.deadline, now);
  const interview = parseDateTime(application?.interview_date);
  const dueDetail =
    deadlineDays === null ? "" : deadlineDays < 0 ? `Deadline was ${deadline}` : deadlineDays === 0 ? "Due today" : deadlineDays === 1 ? "Due tomorrow" : `Due ${deadline}`;
  const dueTone = deadlineDays !== null && deadlineDays <= 3 ? (deadlineDays < 0 ? "neutral" : "warning") : "neutral";

  switch (status) {
    case "Saved":
      return [{ kind: "prepare", label: "Prepare application", detail: dueDetail, tone: dueTone }];
    case "Preparing":
      return [
        { kind: "prepare", label: "Continue preparation", detail: dueDetail, tone: dueTone },
        { kind: "mark-applied", label: "Mark as Applied" },
      ];
    case "Applied":
      return parseDay(application.date_applied)
        ? [
            { kind: "notes", label: "Add follow-up note" },
            { kind: "overview", label: "Review application" },
          ]
        : [{ kind: "applied-date", label: "Add the date you applied", tone: "warning" }];
    case "Assessment":
      return [{ kind: "notes", label: "Review assessment details", detail: dueDetail, tone: dueTone }];
    case "Interview":
      if (!interview) return [{ kind: "interview", label: "Add interview date", tone: "warning" }];
      if (interview < now) return [{ kind: "interview", label: "Interview date passed - update", detail: formatDateTime(application.interview_date, now) }];
      return [
        { kind: "interview-prep", label: "Prepare for interview", detail: formatDateTime(application.interview_date, now), tone: "ai" },
        { kind: "interview", label: "Review schedule" },
      ];
    case "Offer":
      return [{ kind: "notes", label: "Review offer" }];
    case "Rejected":
      return [{ kind: "notes", label: "Review notes" }];
    case "Withdrawn":
      return [{ kind: "overview", label: "Review application record" }];
    default:
      return [{ kind: "review", label: "Review status", detail: `Older status: ${status || "none"}`, tone: "warning" }];
  }
}

// The one date that matters most right now, from the stored record
// (an upcoming interview, an upcoming deadline before applying, or the
// applied date). null when nothing is stored.
export function keyDate(application, now = new Date()) {
  const interview = parseDateTime(application?.interview_date);

  if (interview && interview >= now) {
    return { kind: "interview", text: `Interview ${formatDateTime(application.interview_date, now)}`, tone: "ai" };
  }

  const deadline = daysUntil(application?.deadline, now);

  if (!isSubmitted(application || {}) && deadline !== null && deadline >= 0) {
    return { kind: "deadline", text: deadline === 0 ? "Due today" : `Due ${formatDay(application.deadline, now)}`, tone: deadline <= 3 ? "warning" : "neutral" };
  }

  if (parseDay(application?.date_applied)) {
    return { kind: "applied", text: `Applied ${formatDay(application.date_applied, now)}`, tone: "neutral" };
  }

  if (isSubmitted(application || {})) {
    return { kind: "applied", text: "Applied date not recorded", tone: "warning" };
  }

  return null;
}

// ---------------------------------------------------------------- status changes

// What changing the status to `target` needs, before anything is sent.
// type: none | blocked | mark-applied | confirm | direct
export function planStatusChange(application, target) {
  const current = application?.status;
  const title = text(application?.title) || "This application";
  const applied = formatFullDay(application?.date_applied);

  if (!target || target === current) {
    return { type: "none" };
  }

  if (!STATUSES.includes(target)) {
    return { type: "blocked", title: "Not a status", message: `"${target}" is not an application status.` };
  }

  if (NOT_SUBMITTED.includes(current) && target === "Applied") {
    return { type: "mark-applied" };
  }

  if (NOT_SUBMITTED.includes(current) && SUBMITTED_STATUSES.includes(target)) {
    return {
      type: "blocked",
      title: "Mark as Applied first",
      message: `${title} is not marked as applied yet, so it cannot move to ${target}. Use Mark as Applied first so the application date is recorded.`,
    };
  }

  if (NOT_SUBMITTED.includes(target) && text(application?.date_applied)) {
    return {
      type: "confirm",
      tone: "danger",
      title: `Move back to ${target}?`,
      message: `This means you have not applied. The applied date${applied ? ` (${applied})` : ""} will be cleared.`,
      confirmLabel: `Move to ${target} and clear date`,
    };
  }

  if (target === "Withdrawn") {
    return {
      type: "confirm",
      title: "Mark as withdrawn?",
      message: text(application?.date_applied)
        ? `The applied date${applied ? ` (${applied})` : ""} is kept, so it still counts as submitted.`
        : "It was never marked as applied, so it will not count as submitted.",
      confirmLabel: "Mark as Withdrawn",
    };
  }

  if (isLegacyStatus(current)) {
    return {
      type: "confirm",
      title: `Change the older status "${current}"?`,
      message: `${title} has a status from an older version. It will be changed to ${target}.`,
      confirmLabel: `Change to ${target}`,
    };
  }

  if (current === "Withdrawn" && !text(application?.date_applied) && SUBMITTED_STATUSES.includes(target)) {
    return {
      type: "confirm",
      title: `Move to ${target}?`,
      message: "No applied date is recorded for this application. Add it afterwards with Correct date.",
      confirmLabel: `Move to ${target}`,
    };
  }

  return { type: "direct" };
}

// Statuses offered in a "Move to" menu: every lifecycle status except the
// current one; ones the backend would refuse are listed as disabled with
// the reason (so the menu explains instead of hiding).
export function moveOptions(application) {
  return STATUSES.filter((status) => status !== application?.status).map((status) => {
    const plan = planStatusChange(application, status);
    return { status, disabled: plan.type === "blocked", reason: plan.type === "blocked" ? plan.message : "", needsDialog: plan.type === "mark-applied" || plan.type === "confirm" };
  });
}

// ---------------------------------------------------------------- adding

// Same duplicate rule as "Move to Applications": the same link, or the
// same title + company + location.
export function findDuplicate(applications, candidate) {
  const norm = (value) => text(value).toLowerCase();
  const url = norm(candidate?.job_url).split("#")[0];

  return (
    (applications || []).find(
      (application) =>
        (url && norm(application.job_url).split("#")[0] === url) ||
        (norm(application.title) === norm(candidate?.title) &&
          norm(application.company) === norm(candidate?.company) &&
          norm(application.location) === norm(candidate?.location))
    ) || null
  );
}

export function newApplicationErrors(values) {
  const errors = {};

  if (!text(values?.title)) errors.title = "Enter the position.";
  if (!text(values?.company)) errors.company = "Enter the company.";
  if (text(values?.job_url) && !/^https?:\/\/\S+$/i.test(text(values.job_url))) errors.job_url = "Enter a full link starting with http:// or https://";
  if (text(values?.deadline) && !parseDay(values.deadline)) errors.deadline = "Enter the deadline as YYYY-MM-DD.";

  return errors;
}

// ---------------------------------------------------------------- links in

// Filters for links from other pages (e.g. the Dashboard's cards).
export function filtersForLink(link) {
  switch (link) {
    case "submitted":
      return { ...DEFAULT_FILTERS, submitted: true };
    case "not-applied":
      return { ...DEFAULT_FILTERS, statuses: ["Saved", "Preparing"] };
    case "upcoming-interviews":
      return { ...DEFAULT_FILTERS, interview: "upcoming" };
    case "needs-review":
      return { ...DEFAULT_FILTERS, needsReview: true };
    default:
      return STATUSES.includes(link) ? { ...DEFAULT_FILTERS, statuses: [link] } : null;
  }
}

// ---------------------------------------------------------------- saved view

// The view and sort kept in localStorage (no application data).
export function sanitizeViewPrefs(value, fallback) {
  if (!value || typeof value !== "object") {
    return fallback;
  }

  const view = VIEWS.some((option) => option.id === value.view) ? value.view : fallback.view;
  const sort =
    value.sort && SORT_KEYS.includes(value.sort.key) && ["asc", "desc"].includes(value.sort.dir)
      ? { key: value.sort.key, dir: value.sort.dir }
      : fallback.sort;

  return { view, sort };
}

// ---------------------------------------------------------------- Phase 2D.0

// What the "Submitted" total is made of: every sent application counted
// once, under the stage it is in now (Withdrawn only when it had been
// sent). Saved and Preparing are never part of it.
export function submittedBreakdown(applications) {
  const list = Array.isArray(applications) ? applications.filter(isSubmitted) : [];
  const parts = [];

  for (const status of ["Applied", "Assessment", "Interview", "Offer", "Rejected", "Withdrawn"]) {
    const count = list.filter((application) => application.status === status).length;

    if (count > 0) {
      parts.push({ status, label: status === "Withdrawn" ? "Withdrawn after applying" : status, count });
    }
  }

  return { total: list.length, parts };
}

// Filter choices kept between visits (localStorage). Only the choices
// themselves: never the search text, which can name companies or people.
export function sanitizeFilterPrefs(value, fallback = DEFAULT_FILTERS) {
  if (!value || typeof value !== "object") {
    return { ...fallback };
  }

  const pick = (key, options) => (options.some((option) => option.id === value[key]) ? value[key] : DEFAULT_FILTERS[key]);
  const day = (key) => (typeof value[key] === "string" && parseDay(value[key]) ? value[key] : "");
  const statuses = Array.isArray(value.statuses)
    ? [...new Set(value.statuses.filter((status) => typeof status === "string" && status.length > 0 && status.length <= 40))].slice(0, 20)
    : [];

  return {
    ...DEFAULT_FILTERS,
    statuses,
    submitted: value.submitted === true,
    match: pick("match", MATCH_OPTIONS),
    appliedFrom: day("appliedFrom"),
    appliedTo: day("appliedTo"),
    deadline: pick("deadline", DEADLINE_OPTIONS),
    interview: pick("interview", INTERVIEW_OPTIONS),
    missingDate: value.missingDate === true,
    needsReview: value.needsReview === true,
  };
}

// The stored form of the filters: the same, minus the search text.
export function filterPrefsToStore(filters) {
  const stored = sanitizeFilterPrefs(filters);
  delete stored.query;
  return stored;
}

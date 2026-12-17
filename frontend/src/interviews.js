// Interviews (Phase 2E): pure logic for the Interviews page. No requests,
// no storage, no React - everything here is unit-tested.
//
// Rules kept here:
// - Only stored data is shown. A missing detail stays missing; a date
//   without a time never gets one; nothing is guessed.
// - Times are the user's local time. A time saved in another time zone is
//   converted (daylight saving included) and the original is shown too.
// - A past interview is never treated as completed: it "needs an outcome"
//   until the user records one.
// - Preparation progress is separate from the outcome and from the
//   application status.

import { parseInterviewDate } from "./interviewDates.js";

const MINUTE = 60 * 1000;
const HOUR = 60 * MINUTE;
const DAY = 24 * HOUR;

export const INTERVIEW_TYPES = [
  { id: "phone_screen", label: "Phone screen" },
  { id: "video", label: "Video call" },
  { id: "onsite", label: "On-site" },
  { id: "technical", label: "Technical" },
  { id: "behavioral", label: "Behavioral" },
  { id: "panel", label: "Panel" },
  { id: "case", label: "Case study" },
  { id: "other", label: "Other" },
];

export const OUTCOMES = [
  { id: "awaiting", label: "Waiting to hear back", tone: "info" },
  { id: "next_round", label: "Moved to the next round", tone: "success" },
  { id: "offer", label: "Offer received", tone: "success" },
  { id: "not_selected", label: "Not selected", tone: "neutral" },
  { id: "withdrew", label: "I withdrew", tone: "neutral" },
  { id: "unknown", label: "Not known", tone: "neutral" },
];

export const ROUND_STATES = [
  { id: "scheduled", label: "Scheduled" },
  { id: "completed", label: "Completed" },
  { id: "cancelled", label: "Cancelled" },
];

export const PREP_FILTERS = [
  { id: "not_started", label: "Not started" },
  { id: "in_progress", label: "In progress" },
  { id: "done", label: "All tasks done" },
];

export const SORTS = [
  { id: "soonest", label: "Date: soonest first" },
  { id: "latest", label: "Date: latest first" },
  { id: "company", label: "Company A-Z" },
  { id: "prep", label: "Least prepared first" },
];

export const VIEWS = [
  { id: "calendar", label: "Calendar" },
  { id: "list", label: "List" },
];

export const DEFAULT_FILTERS = Object.freeze({ query: "", summary: "", types: [], states: [], prep: "", showCancelled: false });

export const LIMITS = {
  round_label: 80,
  location: 300,
  meeting_link: 500,
  interviewer_details: 1000,
  notes: 5000,
  questions_asked: 5000,
  topics_to_improve: 5000,
  next_steps: 2000,
  thank_you_draft: 5000,
};

const text = (value) => (typeof value === "string" ? value.trim() : "");
const label = (list, id) => list.find((item) => item.id === id)?.label || "";

export const typeLabel = (id) => label(INTERVIEW_TYPES, id) || "Type not set";
export const outcomeLabel = (id) => label(OUTCOMES, id);
export const stateLabel = (id) => label(ROUND_STATES, id);

// ---------------------------------------------------------------- dates and time zones

export function localZone() {
  try {
    return Intl.DateTimeFormat().resolvedOptions().timeZone || "";
  } catch {
    return "";
  }
}

export function isValidZone(zone) {
  if (!zone) return false;
  try {
    new Intl.DateTimeFormat("en-US", { timeZone: zone });
    return true;
  } catch {
    return false;
  }
}

// Minutes a time zone is ahead of UTC at a given instant.
function zoneOffset(date, zone) {
  const parts = new Intl.DateTimeFormat("en-US", {
    timeZone: zone,
    hourCycle: "h23",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  }).formatToParts(date);
  const get = (type) => Number(parts.find((part) => part.type === type)?.value);
  const asUtc = Date.UTC(get("year"), get("month") - 1, get("day"), get("hour") % 24, get("minute"), get("second"));
  return Math.round((asUtc - date.getTime()) / MINUTE);
}

// The wall-clock time (as shown on a clock) in a zone at an instant.
export function wallTime(date, zone) {
  const parts = new Intl.DateTimeFormat("en-US", {
    timeZone: zone,
    hourCycle: "h23",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  }).formatToParts(date);
  const get = (type) => parts.find((part) => part.type === type)?.value;
  return `${get("year")}-${get("month")}-${get("day")} ${String(Number(get("hour")) % 24).padStart(2, "0")}:${get("minute")}`;
}

// A wall-clock time in a zone -> the instant (Date). Daylight saving is
// handled by the browser's time zone data. A time that does not exist
// (clocks jump forward) lands just after the jump.
export function zonedTimeToDate(year, month, day, hour, minute, zone) {
  const target = Date.UTC(year, month - 1, day, hour, minute);
  let guess = target;
  for (let step = 0; step < 4; step += 1) {
    const next = target - zoneOffset(new Date(guess), zone) * MINUTE;
    if (next === guess) break;
    guess = next;
  }
  return new Date(guess);
}

const pad = (value) => String(value).padStart(2, "0");

export function dayKey(date) {
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

export function startOfDay(date) {
  return new Date(date.getFullYear(), date.getMonth(), date.getDate());
}

export function addDays(date, days) {
  return new Date(date.getFullYear(), date.getMonth(), date.getDate() + days);
}

export function parseDayKey(key) {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(text(key));
  if (!match) return null;
  const [year, month, day] = match.slice(1).map(Number);
  const date = new Date(year, month - 1, day);
  return date.getFullYear() === year && date.getMonth() === month - 1 && date.getDate() === day ? date : null;
}

const STORED = /^(\d{4})-(\d{2})-(\d{2})(?:[ T](\d{2}):(\d{2})(?::(\d{2}))?)?$/;

// A round's stored date as a moment in local time:
// { date, hasTime, dayKey, zone, foreignZone, original } - null when not
// scheduled, { invalid: true } when the text cannot be read.
export function roundMoment(round, zone = localZone()) {
  const value = text(round?.scheduled_at);
  if (!value) return null;
  const match = STORED.exec(value);
  if (!match) return { invalid: true, original: value };
  const [year, month, day] = match.slice(1, 4).map(Number);
  const dayDate = new Date(year, month - 1, day);
  if (dayDate.getMonth() !== month - 1 || dayDate.getDate() !== day) return { invalid: true, original: value };

  if (match[4] === undefined) {
    return { date: dayDate, hasTime: false, dayKey: dayKey(dayDate), zone: null, foreignZone: false, original: value };
  }

  const hour = Number(match[4]);
  const minute = Number(match[5]);
  if (hour > 23 || minute > 59) return { invalid: true, original: value };
  const savedZone = text(round?.time_zone);
  const foreign = Boolean(savedZone && zone && savedZone !== zone && isValidZone(savedZone));
  const date = foreign ? zonedTimeToDate(year, month, day, hour, minute, savedZone) : new Date(year, month - 1, day, hour, minute);
  return { date, hasTime: true, dayKey: dayKey(date), zone: savedZone || null, foreignZone: foreign, original: value };
}

// An application's saved interview_date (any older format) as a moment.
export function applicationMoment(value) {
  if (!text(value)) return null;
  const parsed = parseInterviewDate(value);
  if (!parsed) return { invalid: true, original: value };
  return { date: parsed.date, hasTime: parsed.hasTime, dayKey: dayKey(parsed.date), zone: null, foreignZone: false, original: value };
}

export function sameMoment(a, b) {
  return Boolean(a && b && !a.invalid && !b.invalid && a.hasTime === b.hasTime && (a.hasTime ? a.date.getTime() === b.date.getTime() : a.dayKey === b.dayKey));
}

// Has the interview started (timed) / is its day over (date only)?
export function hasPassed(moment, now = new Date()) {
  if (!moment || moment.invalid) return false;
  return moment.hasTime ? moment.date.getTime() <= now.getTime() : moment.dayKey < dayKey(now);
}

export function isToday(moment, now = new Date()) {
  return Boolean(moment && !moment.invalid && moment.dayKey === dayKey(now));
}

const DAY_FORMAT = { weekday: "short", month: "short", day: "numeric" };

// One wording everywhere for a date saved without a time. Such an
// interview is never shown as "all day" or at an invented time.
export const TIME_NOT_SET = "Time not set";

// "10 AM", "2:15 PM" - short enough for a calendar cell.
export function compactTime(date, locale = "en-US") {
  const minutes = date.getMinutes();
  return date.toLocaleTimeString(locale, minutes ? { hour: "numeric", minute: "2-digit" } : { hour: "numeric" });
}

const STATE_WORDS = { cancelled: "cancelled", completed: "completed" };

// What a calendar cell shows for one interview, and the full text for
// its tooltip and the day's screen-reader label.
export function calendarEvent(item) {
  const hasTime = Boolean(item.moment?.hasTime);
  const time = hasTime ? compactTime(item.moment.date) : TIME_NOT_SET;
  const company = itemCompany(item);
  const title = item.application?.title || "";
  const type = item.round ? INTERVIEW_TYPES.find((t) => t.value === item.round.interview_type)?.label : "";
  const state = STATE_WORDS[item.state] || "";
  const fullTime = hasTime ? formatTime(item.moment.date) : TIME_NOT_SET;
  const details = [title, type && type !== "Other" ? type : ""].filter(Boolean).join(", ");
  return {
    time,
    hasTime,
    company,
    state,
    full: `${fullTime} - ${company}${details ? ` (${details})` : ""}${state ? `, ${state}` : ""}`,
  };
}

export function formatTime(date, locale = "en-US") {
  return date.toLocaleTimeString(locale, { hour: "numeric", minute: "2-digit" });
}

export function formatDayLabel(date, now = new Date(), locale = "en-US") {
  const options = { ...DAY_FORMAT, ...(date.getFullYear() !== now.getFullYear() ? { year: "numeric" } : {}) };
  return date.toLocaleDateString(locale, options);
}

// "Tue, Dec 22, 2:00 PM" / "Tue, Dec 22 · Time not set" / "Date not scheduled".
export function formatWhen(moment, now = new Date()) {
  if (!moment) return "Date not scheduled";
  if (moment.invalid) return `Saved as "${moment.original}" (not a date this app can read)`;
  const dayText = formatDayLabel(moment.date, now);
  return moment.hasTime ? `${dayText}, ${formatTime(moment.date)}` : `${dayText} · ${TIME_NOT_SET}`;
}

// "11:00 AM in America/Los_Angeles" when the time was entered in another zone.
export function originalZoneText(moment) {
  if (!moment?.foreignZone) return "";
  const match = STORED.exec(moment.original);
  if (!match) return "";
  const hour = Number(match[4]);
  const display = new Date(2000, 0, 1, hour, Number(match[5]));
  return `${formatTime(display)} in ${moment.zone.replace(/_/g, " ")}`;
}

// "in 3 days", "tomorrow", "in 4 hours" (same day only), "2 days ago".
// Date-only interviews are counted in days only (no hours are invented).
export function relativeText(moment, now = new Date()) {
  if (!moment || moment.invalid) return "";
  const days = Math.round((startOfDay(moment.date) - startOfDay(now)) / DAY);

  if (!moment.hasTime || days !== 0) {
    if (days === 0) return "today";
    if (days === 1) return "tomorrow";
    if (days === -1) return "yesterday";
    return days > 0 ? `in ${days} days` : `${-days} days ago`;
  }

  const diff = moment.date.getTime() - now.getTime();
  const minutes = Math.round(Math.abs(diff) / MINUTE);
  const amount = minutes < 60 ? `${minutes} minute${minutes === 1 ? "" : "s"}` : `${Math.round(minutes / 60)} hour${Math.round(minutes / 60) === 1 ? "" : "s"}`;
  if (minutes === 0) return "now";
  return diff > 0 ? `in ${amount}` : `${amount} ago`;
}

// ---------------------------------------------------------------- items

function hostOf(link) {
  try {
    return new URL(link).host;
  } catch {
    return "";
  }
}

export function safeMeetingLink(link) {
  const value = text(link);
  return /^https?:\/\/[^\s/]+/i.test(value) && !/\s/.test(value) ? value : "";
}

// Everything the page shows, one item per interview:
// - kind "round": a stored round;
// - kind "legacy": an application with a saved date but no round details;
// - kind "missing": status Interview but no date anywhere;
// - kind "external": the application's saved date differs from every
//   round (e.g. an email update) - shown so it is not lost.
export function buildItems(data, { zone = localZone() } = {}) {
  const applications = Array.isArray(data?.applications) ? data.applications : [];
  const rounds = Array.isArray(data?.rounds) ? data.rounds : [];
  const byApp = new Map();
  for (const round of rounds) {
    if (!byApp.has(round.application_id)) byApp.set(round.application_id, []);
    byApp.get(round.application_id).push(round);
  }

  const items = [];
  for (const application of applications) {
    const prep = data?.preparation?.[application.id] || data?.preparation?.[String(application.id)] || null;
    const practice = data?.practice?.[application.id] || data?.practice?.[String(application.id)] || null;
    const reminders = data?.reminders?.[application.id] || data?.reminders?.[String(application.id)] || [];
    const own = (byApp.get(application.id) || []).slice().sort((a, b) => a.round_number - b.round_number);
    const base = { application, prep, practice, reminders, roundCount: own.length };
    const appMoment = applicationMoment(application.interview_date);

    if (own.length === 0) {
      items.push({
        ...base,
        key: `a${application.id}`,
        kind: appMoment ? "legacy" : "missing",
        round: null,
        moment: appMoment,
        state: "scheduled",
        outcome: null,
      });
      continue;
    }

    for (const round of own) {
      items.push({ ...base, key: `r${round.id}`, kind: "round", round, moment: roundMoment(round, zone), state: round.state, outcome: round.outcome || null });
    }

    const active = items.filter((item) => item.kind === "round" && item.application.id === application.id && item.state !== "cancelled");
    if (appMoment && !active.some((item) => sameMoment(item.moment, appMoment))) {
      items.push({ ...base, key: `x${application.id}`, kind: "external", round: null, moment: appMoment, state: "scheduled", outcome: null });
    }
  }
  return items;
}

export function itemTitle(item) {
  return text(item.application?.title) || "Untitled position";
}

export function itemCompany(item) {
  return text(item.application?.company) || "Company not provided";
}

export function roundName(item) {
  if (!item.round) return item.kind === "external" ? "Date saved on the application" : "Interview";
  const name = text(item.round.round_label);
  return item.roundCount > 1 || name ? `Round ${item.round.round_number}${name ? `: ${name}` : ""}` : "Interview";
}

// The interview type, unless the round's name already says it ("Round 2:
// Technical interview" is not followed by "Technical" again) or it is
// only "Other".
export function extraTypeLabel(round) {
  if (!round) return "";
  const label = typeLabel(round.interview_type);
  if (!label || round.interview_type === "other") return "";
  const name = text(round.round_label).toLowerCase();
  const words = label.toLowerCase().split(/[^a-z]+/).filter((word) => word.length > 2);
  return words.length && words.every((word) => name.includes(word)) ? "" : label;
}

export function meetingText(item) {
  const round = item.round;
  if (!round) return "";
  const link = safeMeetingLink(round.meeting_link);
  if (link) return `Meeting link (${hostOf(link)})`;
  return text(round.location);
}

export function isActive(item) {
  return item.state !== "cancelled" && item.state !== "completed";
}

// Why an interview needs the user's attention (facts only).
export function attentionReasons(item, now = new Date()) {
  const reasons = [];
  if (item.state === "cancelled") return reasons;
  if (item.moment?.invalid) reasons.push({ code: "unreadable", text: "The saved date cannot be read." });
  if (item.kind === "external") reasons.push({ code: "external", text: "This date is saved on the application but matches no interview round (for example from an email update)." });
  if (item.kind === "missing" || (item.kind === "round" && !item.moment && item.state === "scheduled")) {
    reasons.push({ code: "no-date", text: "No date scheduled yet." });
  }
  if (item.state === "scheduled" && hasPassed(item.moment, now) && item.kind !== "external") {
    reasons.push({ code: "outcome", text: "The interview date has passed. Record what happened when you know." });
  }
  const followUp = parseDayKey(item.round?.follow_up_date);
  if (followUp && item.state === "completed" && (!item.outcome || item.outcome === "awaiting") && dayKey(followUp) <= dayKey(now)) {
    reasons.push({ code: "follow-up", text: `Follow-up date reached (${formatDayLabel(followUp, now)}).` });
  }
  return reasons;
}

export function needsAttention(item, now = new Date()) {
  return attentionReasons(item, now).length > 0;
}

// The single most useful next step, from stored data only.
export function nextAction(item, now = new Date()) {
  if (item.state === "cancelled") return { kind: "details", label: "View details" };
  if (item.kind === "external") return { kind: "add-round", label: "Review saved date", tone: "warning" };
  if (item.kind === "legacy") {
    return hasPassed(item.moment, now) ? { kind: "add-details", label: "Add interview details", tone: "warning" } : { kind: "prepare", label: "Prepare for interview", tone: "ai" };
  }
  if (item.kind === "missing" || (!item.moment && item.state === "scheduled")) return { kind: "schedule", label: "Add the date", tone: "warning" };
  if (item.moment?.invalid) return { kind: "edit", label: "Fix the date", tone: "warning" };
  if (item.state === "completed") {
    return needsAttention(item, now) ? { kind: "notes", label: "Follow up", tone: "warning" } : { kind: "notes", label: "Notes and follow-up" };
  }
  if (hasPassed(item.moment, now)) return { kind: "outcome", label: "Record outcome", tone: "warning" };
  return { kind: "prepare", label: "Prepare for interview", tone: "ai" };
}

// ---------------------------------------------------------------- summary

export function prepProgress(item) {
  const prep = item.prep;
  if (!prep || typeof prep.total !== "number") return { done: 0, total: 0, percent: 0, known: false };
  return { done: prep.done || 0, total: prep.total, percent: prep.percent || 0, known: true };
}

function withinNextWeek(item, now) {
  if (!item.moment || item.moment.invalid || hasPassed(item.moment, now)) return false;
  return item.moment.dayKey <= dayKey(addDays(now, 6));
}

// Summary cards. Each definition is shown on the page, so a count is
// never a mystery. Cancelled interviews are never counted.
export const SUMMARY_DEFINITIONS = [
  { id: "upcoming", label: "Upcoming", hint: "Scheduled and not started yet (a date-only interview counts until its day ends)." },
  { id: "today", label: "Today", hint: "Scheduled for today's date, including ones earlier today." },
  { id: "week", label: "Next 7 days", hint: "Upcoming between now and the end of the 7th day (today included)." },
  { id: "past", label: "Past", hint: "Interviews whose time has passed, completed or not." },
  { id: "attention", label: "Needs attention", hint: "No date yet, a date that has passed without an outcome, an unreadable date, a date that matches no round, or a follow-up date reached." },
];

export function summaryMatches(id, item, now = new Date()) {
  if (item.state === "cancelled") return false;
  switch (id) {
    case "upcoming":
      return item.state === "scheduled" && Boolean(item.moment) && !item.moment.invalid && !hasPassed(item.moment, now);
    case "today":
      return item.state !== "completed" && isToday(item.moment, now);
    case "week":
      return item.state === "scheduled" && withinNextWeek(item, now);
    case "past":
      return Boolean(item.moment) && !item.moment.invalid && hasPassed(item.moment, now) && item.kind !== "external";
    case "attention":
      return needsAttention(item, now);
    default:
      return true;
  }
}

export function summaryCounts(items, now = new Date()) {
  return SUMMARY_DEFINITIONS.map((definition) => ({ ...definition, value: items.filter((item) => summaryMatches(definition.id, item, now)).length }));
}

// ---------------------------------------------------------------- filter, sort, group

export function prepState(item) {
  const progress = prepProgress(item);
  if (!progress.known || progress.done === 0) return "not_started";
  return progress.done >= progress.total ? "done" : "in_progress";
}

export function filterItems(items, filters = DEFAULT_FILTERS, now = new Date()) {
  const query = text(filters.query).toLowerCase();
  return items.filter((item) => {
    if (!filters.showCancelled && !(filters.states || []).includes("cancelled") && item.state === "cancelled") return false;
    if (query && !`${itemCompany(item)} ${itemTitle(item)}`.toLowerCase().includes(query)) return false;
    if (filters.summary && !summaryMatches(filters.summary, item, now)) return false;
    if (filters.types?.length && !filters.types.includes(item.round?.interview_type || "")) return false;
    if (filters.states?.length && !filters.states.includes(item.state)) return false;
    if (filters.prep && prepState(item) !== filters.prep) return false;
    return true;
  });
}

const timeOf = (item) => (item.moment && !item.moment.invalid ? item.moment.date.getTime() : null);

export function sortItems(items, sort = "soonest") {
  const byCompany = (a, b) => itemCompany(a).localeCompare(itemCompany(b)) || itemTitle(a).localeCompare(itemTitle(b)) || a.key.localeCompare(b.key);
  const byDate = (direction) => (a, b) => {
    const ta = timeOf(a);
    const tb = timeOf(b);
    if (ta === null && tb === null) return byCompany(a, b);
    if (ta === null) return 1; // no date: always last
    if (tb === null) return -1;
    return (ta - tb) * direction || byCompany(a, b);
  };
  const list = [...items];
  if (sort === "company") return list.sort(byCompany);
  if (sort === "latest") return list.sort(byDate(-1));
  if (sort === "prep") return list.sort((a, b) => prepProgress(a).percent - prepProgress(b).percent || byDate(1)(a, b));
  return list.sort(byDate(1));
}

export const GROUPS = [
  { id: "today", label: "Today" },
  { id: "tomorrow", label: "Tomorrow" },
  { id: "upcoming", label: "Upcoming" },
  { id: "past", label: "Past" },
  { id: "unscheduled", label: "Date not scheduled" },
  { id: "cancelled", label: "Cancelled" },
];

export function groupOf(item, now = new Date()) {
  if (item.state === "cancelled") return "cancelled";
  if (!item.moment || item.moment.invalid) return "unscheduled";
  if (item.moment.dayKey === dayKey(now)) return "today";
  if (item.moment.dayKey === dayKey(addDays(now, 1))) return "tomorrow";
  return hasPassed(item.moment, now) ? "past" : "upcoming";
}

// Groups in a fixed order; past ones newest first, the rest soonest first.
export function groupItems(items, now = new Date()) {
  const groups = GROUPS.map((group) => ({ ...group, items: [] }));
  for (const item of items) groups.find((group) => group.id === groupOf(item, now)).items.push(item);
  for (const group of groups) {
    group.items = group.id === "past" ? sortItems(group.items, "latest") : group.id === "unscheduled" || group.id === "cancelled" ? sortItems(group.items, "company") : sortItems(group.items, "soonest");
  }
  return groups.filter((group) => group.items.length > 0);
}

// ---------------------------------------------------------------- calendar

export function monthStart(date) {
  return new Date(date.getFullYear(), date.getMonth(), 1);
}

export function addMonths(date, months) {
  return new Date(date.getFullYear(), date.getMonth() + months, 1);
}

export function monthLabel(date, locale = "en-US") {
  return date.toLocaleDateString(locale, { month: "long", year: "numeric" });
}

export const WEEKDAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];

// 6 weeks x 7 days starting on Sunday, built from calendar dates (not
// by adding 24 hours), so daylight-saving days are never skipped.
export function monthGrid(month, now = new Date()) {
  const first = monthStart(month);
  const start = addDays(first, -first.getDay());
  const today = dayKey(now);
  return Array.from({ length: 42 }, (_, index) => {
    const date = addDays(start, index);
    const key = dayKey(date);
    return { key, date, day: date.getDate(), inMonth: date.getMonth() === first.getMonth(), isToday: key === today };
  });
}

// {dayKey: [items]} for the calendar (cancelled ones left out unless shown).
export function itemsByDay(items) {
  const map = new Map();
  for (const item of sortItems(items, "soonest")) {
    if (!item.moment || item.moment.invalid) continue;
    if (!map.has(item.moment.dayKey)) map.set(item.moment.dayKey, []);
    map.get(item.moment.dayKey).push(item);
  }
  return map;
}

// Arrow keys, Home/End and PageUp/PageDown in the calendar grid.
export function moveFocus(key, current, { shift = false } = {}) {
  const date = parseDayKey(current);
  if (!date) return null;
  switch (key) {
    case "ArrowLeft":
      return dayKey(addDays(date, -1));
    case "ArrowRight":
      return dayKey(addDays(date, 1));
    case "ArrowUp":
      return dayKey(addDays(date, -7));
    case "ArrowDown":
      return dayKey(addDays(date, 7));
    case "Home":
      return dayKey(addDays(date, -date.getDay()));
    case "End":
      return dayKey(addDays(date, 6 - date.getDay()));
    case "PageUp":
    case "PageDown": {
      const months = (key === "PageUp" ? -1 : 1) * (shift ? 12 : 1);
      const target = new Date(date.getFullYear(), date.getMonth() + months, 1);
      const last = new Date(target.getFullYear(), target.getMonth() + 1, 0).getDate();
      return dayKey(new Date(target.getFullYear(), target.getMonth(), Math.min(date.getDate(), last)));
    }
    default:
      return null;
  }
}

// ---------------------------------------------------------------- the schedule form

export const EMPTY_FORM = Object.freeze({
  applicationId: "",
  date: "",
  time: "",
  noDate: false,
  noTime: false,
  timeZone: "",
  interviewType: "video",
  roundLabel: "",
  duration: "",
  location: "",
  meetingLink: "",
  interviewerDetails: "",
  notes: "",
});

// Form values from a stored round (for Edit / Reschedule).
export function formFromRound(round, applicationId) {
  const match = STORED.exec(text(round?.scheduled_at));
  return {
    ...EMPTY_FORM,
    applicationId: String(applicationId ?? round?.application_id ?? ""),
    date: match ? `${match[1]}-${match[2]}-${match[3]}` : "",
    time: match?.[4] !== undefined ? `${match[4]}:${match[5]}` : "",
    noDate: !match,
    noTime: Boolean(match) && match[4] === undefined,
    timeZone: text(round?.time_zone),
    interviewType: round?.interview_type || "other",
    roundLabel: round?.round_label || "",
    duration: round?.duration_minutes ? String(round.duration_minutes) : "",
    location: round?.location || "",
    meetingLink: round?.meeting_link || "",
    interviewerDetails: round?.interviewer_details || "",
    notes: round?.notes || "",
  };
}

// Form values from a date saved on the application (legacy / external).
export function formFromApplicationDate(application) {
  const moment = applicationMoment(application?.interview_date);
  const form = { ...EMPTY_FORM, applicationId: String(application?.id ?? "") };
  if (!moment || moment.invalid) return { ...form, noDate: !moment };
  return {
    ...form,
    date: dayKey(moment.date),
    time: moment.hasTime ? `${pad(moment.date.getHours())}:${pad(moment.date.getMinutes())}` : "",
    noTime: !moment.hasTime,
  };
}

// A wall-clock time that does not exist, or happens twice, in a zone
// because of a daylight-saving change.
export function daylightSavingProblem(date, time, zone) {
  const d = /^(\d{4})-(\d{2})-(\d{2})$/.exec(text(date));
  const t = /^(\d{2}):(\d{2})$/.exec(text(time));
  if (!d || !t || !isValidZone(zone)) return "";
  const [year, month, day] = d.slice(1).map(Number);
  const [hour, minute] = t.slice(1).map(Number);
  const instant = zonedTimeToDate(year, month, day, hour, minute, zone);
  if (wallTime(instant, zone) !== `${d[0]} ${t[0]}`) {
    return "This time does not exist on that day: the clocks move forward for daylight saving. Choose another time.";
  }
  const hourEarlier = new Date(instant.getTime() - HOUR);
  const hourLater = new Date(instant.getTime() + HOUR);
  if (wallTime(hourEarlier, zone) === `${d[0]} ${t[0]}` || wallTime(hourLater, zone) === `${d[0]} ${t[0]}`) {
    return "This time happens twice on that day (the clocks go back for daylight saving). Check with the employer which one they mean.";
  }
  return "";
}

// {field: message} - empty when the form can be saved. warnings are
// shown but do not block saving.
export function scheduleErrors(form, { now = new Date(), zone = localZone(), requireApplication = true } = {}) {
  const errors = {};
  const warnings = {};
  if (requireApplication && !text(form.applicationId)) errors.applicationId = "Choose the application this interview is for.";

  if (!form.noDate) {
    const day = parseDayKey(form.date);
    if (!day) errors.date = "Choose the interview date.";
    else if (day.getFullYear() < 2000 || day.getFullYear() > 2100) errors.date = "Please check the year.";
    if (!form.noTime) {
      if (!/^\d{2}:\d{2}$/.test(text(form.time))) errors.time = "Choose the start time, or tick \"Time not known yet\".";
    }
    const usedZone = text(form.timeZone) || zone;
    if (!errors.date && !errors.time && !form.noTime) {
      const problem = daylightSavingProblem(form.date, form.time, usedZone);
      if (problem.startsWith("This time does not exist")) errors.time = problem;
      else if (problem) warnings.time = problem;
    }
    if (!errors.date && day) {
      const moment = form.noTime || errors.time ? { date: day, hasTime: false, dayKey: dayKey(day) } : roundMoment({ scheduled_at: `${form.date} ${form.time}:00`, time_zone: usedZone }, zone);
      if (moment && hasPassed(moment, now)) warnings.date = "This date has passed. That is fine for recording a past interview; it will not be marked as completed.";
    }
  }

  if (text(form.timeZone) && !isValidZone(text(form.timeZone))) errors.timeZone = "Unknown time zone.";
  if (text(form.duration)) {
    const minutes = Number(form.duration);
    if (!Number.isInteger(minutes) || minutes < 5 || minutes > 600) errors.duration = "Enter minutes between 5 and 600.";
  }
  if (text(form.meetingLink) && !safeMeetingLink(form.meetingLink)) errors.meetingLink = "The link must start with https:// and contain no spaces.";
  for (const [field, key] of [["roundLabel", "round_label"], ["location", "location"], ["meetingLink", "meeting_link"], ["interviewerDetails", "interviewer_details"], ["notes", "notes"]]) {
    if (String(form[field] || "").length > LIMITS[key]) errors[field] = `At most ${LIMITS[key]} characters.`;
  }
  return { errors, warnings };
}

// The request body for POST /applications/{id}/interviews or PUT /interviews/{id}.
export function schedulePayload(form, { zone = localZone(), fields = null } = {}) {
  const body = {
    scheduled_date: form.noDate ? null : text(form.date) || null,
    scheduled_time: form.noDate || form.noTime ? null : text(form.time) || null,
    time_zone: form.noDate || form.noTime ? null : text(form.timeZone) || zone || null,
    interview_type: form.interviewType || "other",
    round_label: text(form.roundLabel),
    duration_minutes: text(form.duration) ? Number(form.duration) : null,
    location: text(form.location),
    meeting_link: text(form.meetingLink),
    interviewer_details: text(form.interviewerDetails),
    notes: String(form.notes || "").trim(),
  };
  if (!fields) return body;
  return Object.fromEntries(Object.entries(body).filter(([key]) => fields.includes(key)));
}

export const DATE_FIELDS = ["scheduled_date", "scheduled_time", "time_zone"];

// "Reschedule from Tue, Dec 22, 2:00 PM to Wed, Dec 23, 10:00 AM?"
export function rescheduleSummary(round, form, { now = new Date(), zone = localZone() } = {}) {
  const before = formatWhen(roundMoment(round, zone), now);
  const payload = schedulePayload(form, { zone });
  const scheduled = payload.scheduled_date ? `${payload.scheduled_date}${payload.scheduled_time ? ` ${payload.scheduled_time}:00` : ""}` : null;
  const after = formatWhen(roundMoment({ scheduled_at: scheduled, time_zone: payload.time_zone }, zone), now);
  return { before, after, changed: before !== after };
}

// Which applications an interview can be scheduled for (submitted only).
export function schedulableOptions(list) {
  return (Array.isArray(list) ? list : [])
    .filter((application) => application && application.status !== "Saved" && application.status !== "Preparing")
    .map((application) => ({
      id: application.id,
      label: `${text(application.company) || "Company not provided"} - ${text(application.title) || "Untitled position"}`,
      status: application.status,
    }))
    .sort((a, b) => a.label.localeCompare(b.label));
}

// The explanation shown before saving changes the application status.
export function statusChangeNotice(application) {
  if (!application || application.status === "Interview") return "";
  return `Saving moves this application from ${application.status} to Interview. Nothing is sent to the employer.`;
}

export function sanitizeView(value, phone = false) {
  return VIEWS.some((view) => view.id === value) ? value : phone ? "list" : "calendar";
}

export function sanitizeFilters(value) {
  const source = value && typeof value === "object" ? value : {};
  const ids = (list, allowed) => (Array.isArray(list) ? list.filter((id) => allowed.some((item) => item.id === id)) : []);
  return {
    ...DEFAULT_FILTERS,
    types: ids(source.types, INTERVIEW_TYPES),
    states: ids(source.states, ROUND_STATES),
    prep: PREP_FILTERS.some((item) => item.id === source.prep) ? source.prep : "",
    showCancelled: source.showCancelled === true,
  };
}

// Chips for the active filters (search text and summary card included).
export function activeChips(filters) {
  const chips = [];
  if (text(filters.query)) chips.push({ key: "query", label: `Search: ${text(filters.query)}` });
  if (filters.summary) chips.push({ key: "summary", label: SUMMARY_DEFINITIONS.find((item) => item.id === filters.summary)?.label || filters.summary });
  for (const id of filters.types || []) chips.push({ key: `type:${id}`, label: typeLabel(id) });
  for (const id of filters.states || []) chips.push({ key: `state:${id}`, label: stateLabel(id) });
  if (filters.prep) chips.push({ key: "prep", label: `Preparation: ${label(PREP_FILTERS, filters.prep)}` });
  if (filters.showCancelled) chips.push({ key: "cancelled", label: "Showing cancelled" });
  return chips;
}

export function removeChip(filters, key) {
  if (key === "query") return { ...filters, query: "" };
  if (key === "summary") return { ...filters, summary: "" };
  if (key === "prep") return { ...filters, prep: "" };
  if (key === "cancelled") return { ...filters, showCancelled: false };
  const [kind, id] = key.split(":");
  if (kind === "type") return { ...filters, types: filters.types.filter((item) => item !== id) };
  if (kind === "state") return { ...filters, states: filters.states.filter((item) => item !== id) };
  return filters;
}

// Reminder information for one item (facts from the existing reminder
// log; nothing here sends anything).
export function reminderInfo(item, emailEnabled) {
  const sent = (item.reminders || []).filter((reminder) => {
    const moment = applicationMoment(reminder.interview_date);
    return moment && item.moment && sameMoment(moment, item.moment);
  });
  if (sent.length) {
    return { tone: "success", text: `A 24-hour email reminder was sent for this date (${sent[0].sent_at} UTC).` };
  }
  if (!emailEnabled) {
    return { tone: "neutral", text: "Email reminders are turned off, so no reminder will be sent for this interview." };
  }
  return { tone: "info", text: "One reminder email is sent about 24 hours before the interview, using the date saved on the application." };
}

// "1 question" / "3 questions".
export function plural(count, word) {
  return `${count} ${word}${count === 1 ? "" : "s"}`;
}

// The practice progress line on the Interviews page. The server counts
// with the same rule as the preparation workspace's questionStats:
// questions for the interviewer are not practice questions.
export function practiceProgressText(practice) {
  if (!practice?.total) return "No practice questions saved yet.";
  return `${practice.answered} of ${plural(practice.total, "practice question")} answered, ${practice.practiced} practiced.`;
}

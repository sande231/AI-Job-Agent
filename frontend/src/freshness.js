// Phase 4C: how fresh a saved job is and whether it may be closed, in
// plain words - only what the backend reports from the source's own
// statements and this app's own searches. Nothing here fetches or checks
// a link. A date the source states is always labelled as the source's;
// the dates this app recorded are labelled as the app's.

export const FRESHNESS_CHIPS = Object.freeze({
  older_posting: { label: "Older posting", tone: "neutral" },
  possibly_closed: { label: "May be closed", tone: "warning" },
  closed: { label: "Closed", tone: "danger" },
});

export const POSTING_DATE_FILTERS = [
  ["recent", "Posted in the last 30 days"],
  ["older", "Posted over 30 days ago"],
  ["unknown", "Posting date not stated"],
];

export const AVAILABILITY_FILTERS = [
  ["recently_observed", "Seen in a search in the last 14 days"],
  ["possibly_closed", "May be closed"],
  ["closed", "Closed"],
  ["unknown", "Availability unknown"],
];

const AVAILABILITY = new Set(["recently_observed", "possibly_closed", "closed", "unknown"]);
const AGES = new Set(["recent", "older", "unknown"]);

const text = (value) => (typeof value === "string" ? value.trim() : "");

function moment(value) {
  if (!text(value)) return null;
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? null : date;
}

// A stated calendar date ("2026-11-20") as a Date at UTC midnight; shown in UTC so it never moves a day.
function calendarDate(value) {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(text(value));
  return match ? new Date(Date.UTC(Number(match[1]), Number(match[2]) - 1, Number(match[3]))) : null;
}

function stated(value) {
  if (!value || typeof value !== "object") return null;
  const date = calendarDate(value.date);
  if (!date) return null;
  return {
    date,
    precision: text(value.precision),
    text: text(value.text),
    source: text(value.source),
    inFuture: value.in_future === true,
    passed: value.passed === true,
    // A time the source wrote with its zone is a moment: shown in the
    // reader's own time zone. Date-only and no-zone values are shown as written.
    moment: momentOf(value),
  };
}

function momentOf(value) {
  const written = text(value.text);
  if (value.precision !== "datetime" || !/(?:Z|[+-]\d{2}:?\d{2})$/i.test(written)) return null;
  const date = new Date(written);
  return Number.isNaN(date.getTime()) ? null : date;
}

export function freshnessOf(raw) {
  const value = raw?.freshness;
  if (!value || typeof value !== "object" || !AVAILABILITY.has(value.availability)) return null;
  const evidence = value.evidence && typeof value.evidence === "object" ? value.evidence : null;
  return {
    availability: value.availability,
    age: AGES.has(value.age) ? value.age : "unknown",
    state: text(value.state) || "unknown",
    posted: stated(value.posted),
    closes: stated(value.closes),
    firstSeen: moment(value.first_seen_at),
    lastSeen: moment(value.last_seen_at),
    source: text(value.source),
    evidence: evidence
      ? {
          kind: text(evidence.kind),
          source: text(evidence.source),
          at: moment(evidence.at),
          stated: text(evidence.stated),
          stillListed: evidence.still_listed === true,
          searches: Number.isInteger(evidence.searches) ? evidence.searches : 0,
          days: (Array.isArray(evidence.days) ? evidence.days : []).map(calendarDate).filter(Boolean),
        }
      : null,
  };
}

function earliestOf(value) {
  const posted = value && typeof value === "object" ? stated(value) : null;
  return posted ? { ...posted, jobId: Number.isInteger(value.job_id) ? value.job_id : null } : null;
}

export function opportunityFreshnessOf(raw) {
  const value = raw?.opportunity_freshness;
  if (!value || typeof value !== "object" || !AVAILABILITY.has(value.availability)) return null;
  return {
    availability: value.availability,
    age: AGES.has(value.age) ? value.age : "unknown",
    state: text(value.state) || "unknown",
    supportedBy: Number.isInteger(value.supported_by) ? value.supported_by : null,
    supportedBySource: text(value.supported_by_source),
    sources: Number.isInteger(value.sources) ? value.sources : 1,
    byAvailability: value.by_availability && typeof value.by_availability === "object" ? value.by_availability : {},
    // Phase 4C.1: shown in the same calendar as every other stated date.
    earliestPosted: earliestOf(value.earliest_posted),
  };
}

// ---------------------------------------------------------------- formatting

export function formatStatedDate(date, locale = "en-US") {
  return date instanceof Date && !Number.isNaN(date.getTime())
    ? date.toLocaleDateString(locale, { year: "numeric", month: "short", day: "numeric", timeZone: "UTC" })
    : "";
}

export function formatSeenDate(date, locale = "en-US") {
  return date instanceof Date && !Number.isNaN(date.getTime())
    ? date.toLocaleDateString(locale, { year: "numeric", month: "short", day: "numeric" })
    : "";
}

// A stated posting or closing date: a moment (with its zone) in the
// reader's time zone, otherwise the calendar date exactly as written.
export function formatStated(value, locale = "en-US") {
  if (!value) return "";
  return value.moment ? formatSeenDate(value.moment, locale) : formatStatedDate(value.date, locale);
}

// ---------------------------------------------------------------- Phase 4C.1: calendar days

const DAY_MS = 86400000;
export const OLDER_POSTING_DAYS = 30;
export const RECENT_OBSERVATION_DAYS = 14;

// A day number for the reader's calendar day of a moment (daylight saving
// changes nothing: only the year, month and day are used).
function localDayNumber(date) {
  return Date.UTC(date.getFullYear(), date.getMonth(), date.getDate()) / DAY_MS;
}

// The calendar day a stated date is shown on: a moment's day in the
// reader's time zone, otherwise the date exactly as written.
function shownDayNumber(value) {
  if (value?.moment) return localDayNumber(value.moment);
  return value?.date instanceof Date && !Number.isNaN(value.date.getTime()) ? Math.round(value.date.getTime() / DAY_MS) : null;
}

// Whole calendar days from a stated date to today, both in the calendar the
// date is shown in. Null when there is no date.
export function calendarDaysSince(value, now = new Date()) {
  const day = shownDayNumber(value);
  return day === null ? null : localDayNumber(now) - day;
}

// "today", "1 day ago", "12 days ago" - or "" when only the date should be
// shown: in the future, more than 30 days, or when the reader's calendar
// would contradict the frozen UTC rule ("age", in UTC calendar days) on
// either side of the 30-day line. Without an age (a job saved before
// Phase 4C) only the reader's calendar is used.
export function relativePosted(value, age, now = new Date()) {
  const days = calendarDaysSince(value, now);
  if (days === null || days < 0 || days > OLDER_POSTING_DAYS) return "";
  if (age && age !== "recent") return "";
  if (days === 0) return "today";
  return days === 1 ? "1 day ago" : `${days} days ago`;
}

// The posting date a card and the details header show: for a job with
// several sources, the earliest date any source states (the date its chip
// and the posting-date filters use), naming that source when it is not the
// one shown; otherwise the posting's own.
export function postingDateOf({ id = null, freshness = null, opportunity = null, legacy = null } = {}) {
  const earliest = opportunity && opportunity.sources > 1 ? opportunity.earliestPosted : null;
  if (earliest) {
    return { value: earliest, source: earliest.source, otherSource: earliest.jobId !== null && earliest.jobId !== id, age: opportunity.age };
  }
  if (freshness?.posted) {
    return { value: freshness.posted, source: freshness.posted.source, otherSource: false, age: (opportunity || freshness).age };
  }
  if (legacy instanceof Date && !Number.isNaN(legacy.getTime())) {
    return { value: { date: legacy, moment: legacy, source: "" }, source: "", otherSource: false, age: null };
  }
  return null;
}

// "Posted 12 days ago", "Posted Oct 1, 2026 (earliest source: Board B)".
// source: false leaves the source out (a card names it on its sources line).
export function postedPhrase(posting, now = new Date(), { source = true } = {}) {
  if (!posting) return "";
  const when = relativePosted(posting.value, posting.age, now) || formatStated(posting.value);
  if (!when) return "";
  return `Posted ${when}${source && posting.otherSource && posting.source ? ` (earliest source: ${posting.source})` : ""}`;
}

export const REPOST_NOTE =
  "This job was first found before its current posting date. The source may have updated or reposted it.";

// First found on an earlier calendar day than the date the source now
// states. A stated time with its zone is compared in the reader's calendar;
// a date alone has no zone, so the day this app found it must be earlier
// both in UTC and in the reader's calendar (found late on Nov 10 in New York
// is Nov 11 in UTC: not before a posting dated Nov 11). Not proof of a repost.
export function foundBeforePosted(fresh) {
  if (!fresh?.firstSeen || !fresh?.posted) return false;
  const posted = shownDayNumber(fresh.posted);
  if (posted === null || localDayNumber(fresh.firstSeen) >= posted) return false;
  return Boolean(fresh.posted.moment) || Math.floor(fresh.firstSeen.getTime() / DAY_MS) < posted;
}

const by = (source) => (source ? ` (stated by ${source})` : " (stated by the source)");

function list(items) {
  if (items.length <= 1) return items.join("");
  return `${items.slice(0, -1).join(", ")} and ${items[items.length - 1]}`;
}

// One sentence: what availability is based on. Never a promise that a job is open.
export function availabilitySentence(fresh, { sample = false, now = new Date() } = {}) {
  if (sample) return "Sample job: availability does not apply.";
  if (!fresh) return "";
  const e = fresh.evidence;
  if (fresh.availability === "closed" && e?.kind === "closing_date") {
    const still = e.stillListed ? " It was still listed in a search after that date." : "";
    return `Closed: ${e.source || "the source"} states a closing date of ${formatStated(fresh.closes)}.${still}`;
  }
  if (fresh.availability === "closed") {
    return `Closed: ${e?.source || "the source"} states that this posting is closed.`;
  }
  if (fresh.availability === "possibly_closed") {
    // The days are UTC calendar days (how the rule counts them), so they are
    // labelled: late in the evening in the Americas a search made "today"
    // falls on the next UTC day.
    const days = list((e?.days || []).map((day) => formatStatedDate(day)));
    return `May be closed: ${e?.searches || 2} complete searches that found it before did not return it${days ? ` (${days}; dates in UTC)` : ""}. The link was not checked.`;
  }
  if (fresh.availability === "recently_observed") {
    return `Seen in a search on ${formatSeenDate(fresh.lastSeen)}${fresh.source ? ` (${fresh.source})` : ""}.`;
  }
  // Phase 4C.1: "over 14 days ago" only when the reader's calendar agrees
  // with the rule (it counts elapsed time); otherwise the date alone.
  const seenDaysAgo = fresh.lastSeen ? localDayNumber(now) - localDayNumber(fresh.lastSeen) : null;
  return fresh.lastSeen
    ? `Availability unknown: last seen in a search on ${formatSeenDate(fresh.lastSeen)}${seenDaysAgo > RECENT_OBSERVATION_DAYS ? ", over 14 days ago" : ""}.`
    : "Availability unknown: this app has not seen it in a search since it began recording searches.";
}

// Phase 4D: a long availability explanation as its first sentence and the
// rest (shown when the reader asks). Nothing is dropped: lead + rest is the
// whole sentence.
export function availabilityParts(sentence) {
  const text = typeof sentence === "string" ? sentence : "";
  const cut = text.search(/\.\s+(?=[A-Z])/);
  if (cut < 0) return { lead: text, rest: "" };
  return { lead: text.slice(0, cut + 1), rest: text.slice(cut + 1).trim() };
}

// The opportunity across its sources (only shown when there are several).
export function opportunitySentence(opportunity) {
  if (!opportunity || opportunity.sources < 2) return "";
  const n = opportunity.sources;
  const source = opportunity.supportedBySource ? ` - based on ${opportunity.supportedBySource}` : "";
  const closedCount = opportunity.byAvailability.closed || 0;
  switch (opportunity.availability) {
    case "recently_observed":
      return `Across ${n} sources: still seen in a search${source}${closedCount ? `, although ${closedCount === 1 ? "one source is" : `${closedCount} sources are`} closed` : ""}.`;
    case "closed":
      return `Across ${n} sources: every source is closed${source}.`;
    case "possibly_closed":
      return `Across ${n} sources: may be closed${source}. No source was seen in a recent search.`;
    default:
      return `Across ${n} sources: availability unknown - no source was seen in a search in the last 14 days.`;
  }
}

// Rows for the details: the source's dates and this app's dates, labelled apart.
export function freshnessRows(fresh, { sample = false, opportunity = null } = {}) {
  if (!fresh) return [];
  const posted = fresh.posted
    ? `${formatStated(fresh.posted)}${by(fresh.posted.source)}${fresh.posted.inFuture ? " - a date in the future, shown as stated" : ""}`
    : "Not stated by the source";
  // Phase 4C.1: a job with several sources shows the earliest date any
  // source states (what its card, chip and filters use) and the shown
  // source's own date, labelled apart.
  const earliest = !sample && opportunity && opportunity.sources > 1 ? opportunity.earliestPosted : null;
  const dated = earliest
    ? [
        { key: "earliest", label: "Earliest posting date (all sources)", value: `${formatStated(earliest)}${by(earliest.source)}` },
        { key: "posted", label: "This source's posting date", value: posted },
      ]
    : [{ key: "posted", label: "Posted", value: posted }];
  const closes = fresh.closes
    ? `${formatStated(fresh.closes)}${by(fresh.closes.source)}${fresh.closes.passed ? " - passed" : ""}`
    : "Not stated by the source";
  const rows = [...dated, { key: "closes", label: "Closing date", value: closes }];
  if (!sample) {
    rows.push(
      { key: "first", label: "First found by this app", value: fresh.firstSeen ? formatSeenDate(fresh.firstSeen) : "Not recorded (saved before this app recorded it)" },
      { key: "last", label: "Last seen in a search", value: fresh.lastSeen ? formatSeenDate(fresh.lastSeen) : "Not yet recorded" },
    );
  }
  return rows;
}

// A short line for one source in the sources list.
export function sourceFreshnessLine(fresh) {
  if (!fresh) return "";
  const parts = [];
  parts.push(fresh.posted ? `Posted ${formatStated(fresh.posted)}` : "Posting date not stated");
  if (fresh.lastSeen) parts.push(`last seen ${formatSeenDate(fresh.lastSeen)}`);
  if (fresh.availability === "closed") parts.push(fresh.evidence?.kind === "closing_date" ? "closing date passed" : "states it is closed");
  else if (fresh.availability === "possibly_closed") parts.push("may be closed");
  return parts.join(" · ");
}

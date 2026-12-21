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
    earliestPosted: value.earliest_posted ? { date: calendarDate(value.earliest_posted.date), source: text(value.earliest_posted.source) } : null,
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

const by = (source) => (source ? ` (stated by ${source})` : " (stated by the source)");

function list(items) {
  if (items.length <= 1) return items.join("");
  return `${items.slice(0, -1).join(", ")} and ${items[items.length - 1]}`;
}

// One sentence: what availability is based on. Never a promise that a job is open.
export function availabilitySentence(fresh, { sample = false } = {}) {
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
  return fresh.lastSeen
    ? `Availability unknown: last seen in a search on ${formatSeenDate(fresh.lastSeen)}, over 14 days ago.`
    : "Availability unknown: this app has not seen it in a search since it began recording searches.";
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
export function freshnessRows(fresh, { sample = false } = {}) {
  if (!fresh) return [];
  const posted = fresh.posted
    ? `${formatStated(fresh.posted)}${by(fresh.posted.source)}${fresh.posted.inFuture ? " - a date in the future, shown as stated" : ""}`
    : "Not stated by the source";
  const closes = fresh.closes
    ? `${formatStated(fresh.closes)}${by(fresh.closes.source)}${fresh.closes.passed ? " - passed" : ""}`
    : "Not stated by the source";
  const rows = [
    { key: "posted", label: "Posted", value: posted },
    { key: "closes", label: "Closing date", value: closes },
  ];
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

// Reads interview dates in every format the backend may have stored
// (new ones are "YYYY-MM-DD HH:MM:SS"; older rows can differ) and shows
// them the same way everywhere. Mirrors backend/services/interview_dates.py.

const MONTHS = [
  "jan", "feb", "mar", "apr", "may", "jun",
  "jul", "aug", "sep", "oct", "nov", "dec",
];

function to24Hour(hour, meridiem) {
  if (!meridiem) {
    return hour;
  }

  const pm = meridiem.toLowerCase() === "pm";

  return (hour % 12) + (pm ? 12 : 0);
}

function build(year, month, day, hour, minute, second, hasTime) {
  const date = new Date(year, month - 1, day, hour, minute, second);

  // Reject impossible dates such as 2026-13-01 or 2026-02-30.
  if (
    Number.isNaN(date.getTime()) ||
    date.getFullYear() !== year ||
    date.getMonth() !== month - 1 ||
    date.getDate() !== day ||
    hour > 23 ||
    minute > 59 ||
    second > 59
  ) {
    return null;
  }

  return { date, hasTime };
}

const TIME = String.raw`(?:(?:\s+at)?\s+(\d{1,2}):(\d{2})(?::(\d{2})(?:\.\d+)?)?\s*([ap]m)?)?`;

const PATTERNS = [
  // 2026-12-18, 2026-12-18 14:00, 2026-12-18T14:00:00.123, 2026-12-18 2:00 PM
  {
    regex: new RegExp(String.raw`^(\d{4})-(\d{1,2})-(\d{1,2})` + TIME.replace(String.raw`(?:\s+at)?\s+`, String.raw`(?:\s+at)?[\sT]`) + "$", "i"),
    parts: (m) => [Number(m[1]), Number(m[2]), Number(m[3])],
  },
  // 12/18/2026, 12/18/2026 2:00 PM, 12/18/2026 at 2:00 PM
  {
    regex: new RegExp(String.raw`^(\d{1,2})/(\d{1,2})/(\d{4})` + TIME + "$", "i"),
    parts: (m) => [Number(m[3]), Number(m[1]), Number(m[2])],
  },
  // December 18, 2026 / Dec 18, 2026 at 2:00 PM
  {
    regex: new RegExp(String.raw`^([a-z]{3,9})\.?\s+(\d{1,2}),\s*(\d{4})` + TIME + "$", "i"),
    parts: (m) => {
      const month = MONTHS.indexOf(m[1].slice(0, 3).toLowerCase()) + 1;
      return [Number(m[3]), month, Number(m[2])];
    },
  },
];

/** { date, hasTime } in local time, or null when it is not a date. */
export function parseInterviewDate(value) {
  if (typeof value !== "string") {
    return null;
  }

  const text = value.trim().replace(/\s+/g, " ");

  if (!text) {
    return null;
  }

  for (const { regex, parts } of PATTERNS) {
    const match = text.match(regex);

    if (!match) {
      continue;
    }

    const [year, month, day] = parts(match);

    if (!month) {
      return null;
    }

    if (match[4] === undefined) {
      return build(year, month, day, 0, 0, 0, false);
    }

    const rawHour = Number(match[4]);

    if (match[7] && (rawHour < 1 || rawHour > 12)) {
      return null;
    }

    return build(
      year,
      month,
      day,
      to24Hour(rawHour, match[7]),
      Number(match[5]),
      Number(match[6] || 0),
      true
    );
  }

  // ISO 8601 with a timezone, e.g. 2026-12-18T14:00:00Z.
  if (/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}:?\d{2})$/i.test(text)) {
    const date = new Date(text);

    return Number.isNaN(date.getTime()) ? null : { date, hasTime: true };
  }

  return null;
}

/** "Dec 18, 2026, 2:00 PM"; the stored text when it cannot be read. */
export function formatInterviewDate(value, locale = undefined) {
  if (!value) {
    return "Not scheduled";
  }

  const parsed = parseInterviewDate(value);

  if (!parsed) {
    return String(value);
  }

  return parsed.hasTime
    ? parsed.date.toLocaleString(locale, {
        dateStyle: "medium",
        timeStyle: "short",
      })
    : parsed.date.toLocaleDateString(locale, { dateStyle: "medium" });
}

/**
 * Events in date order; ones whose date cannot be read go last, in
 * their original order.
 */
export function sortByInterviewDate(events) {
  const time = (event) =>
    parseInterviewDate(event.interview_date)?.date.getTime() ?? Infinity;

  return events
    .map((event, index) => ({ event, index, when: time(event) }))
    .sort((a, b) => (a.when === b.when ? a.index - b.index : a.when - b.when))
    .map(({ event }) => event);
}

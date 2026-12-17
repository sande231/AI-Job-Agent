// Phase 3C: what a posting asks for, as the backend read it from the
// posting's own text (services/job_requirements.py - fixed rules, no AI).
// Display only: nothing here changes a score, a ranking or a status.
// Eligibility (sponsorship, citizenship, clearance) is left to the
// existing "Eligibility stated in the posting" section, so it is not
// shown twice.

const text = (value) => (typeof value === "string" ? value.trim() : "");

function skillList(value) {
  const seen = new Set();
  return (Array.isArray(value) ? value : [])
    .filter((item) => item && text(item.skill))
    .map((item) => ({ skill: text(item.skill), quote: text(item.quote) }))
    .filter((item) => {
      const key = item.skill.toLowerCase();
      if (seen.has(key)) return false;
      seen.add(key);
      return true;
    });
}

const DEGREE_NAMES = { bachelor: "Bachelor's degree", master: "Master's degree", phd: "PhD" };
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

function monthYear(value) {
  const match = /^(\d{4})-(\d{2})$/.exec(text(value));
  if (!match) return "";
  const month = MONTHS[Number(match[2]) - 1];
  return month ? `${month} ${match[1]}` : "";
}

function money(value, currency, digits) {
  try {
    return new Intl.NumberFormat("en-US", {
      style: "currency",
      currency: currency || "USD",
      minimumFractionDigits: digits,
      maximumFractionDigits: digits,
    }).format(value);
  } catch {
    return `${value}`;
  }
}

export function salaryText(salary) {
  if (!salary || typeof salary !== "object") return "";
  const low = typeof salary.min === "number" ? salary.min : null;
  const high = typeof salary.max === "number" ? salary.max : null;
  if (low === null && high === null) return "";
  // Both ends with the same precision: "$28.00 – $32.50", "$40".
  const digits = [low, high].some((value) => value !== null && !Number.isInteger(value)) ? 2 : 0;
  const range =
    low !== null && high !== null && low !== high
      ? `${money(low, salary.currency, digits)} – ${money(high, salary.currency, digits)}`
      : money(low ?? high, salary.currency, digits);
  const period = salary.period === "hour" ? " per hour" : salary.period === "year" ? " per year" : "";
  return range + period;
}

function degreeText(degree) {
  const name = DEGREE_NAMES[degree?.level];
  if (!name) return "";
  if (degree.required === "or_equivalent_experience") return `${name} or equivalent experience`;
  if (degree.required === "preferred") return `${name} (preferred)`;
  return `${name} required`;
}

function yearsText(years) {
  if (typeof years !== "number" || years < 0) return "";
  if (years === 0) return "No minimum (0 years accepted)";
  return `At least ${years} ${years === 1 ? "year" : "years"}`;
}

const SOURCE_NOTE = { title: "from the job title", job_board: "from the job board's listing" };

// One fact per row: label, value and where it came from (a quote from the
// posting, or a note when it came from the title or the job board).
function facts(raw) {
  const rows = [];
  const add = (key, label, value, quote, note = "") => {
    if (value) rows.push({ key, label, value, quote: text(quote), note });
  };

  add("years", "Experience", yearsText(raw.min_years?.years), raw.min_years?.quote);
  add("degree", "Education", degreeText(raw.degree), raw.degree?.quote);
  const from = monthYear(raw.graduation_window?.from);
  const to = monthYear(raw.graduation_window?.to);
  add("graduation", "Graduation", from && to ? `Between ${from} and ${to}` : "", raw.graduation_window?.quote);
  add(
    "employment",
    "Employment",
    text(raw.employment_type?.value),
    raw.employment_type?.quote,
    SOURCE_NOTE[raw.employment_type?.source] || ""
  );
  add("salary", "Pay", salaryText(raw.salary), raw.salary?.quote, SOURCE_NOTE[raw.salary?.source] || "");
  // Who may apply from where (or e.g. "current students only"): the
  // posting's own words are the value.
  add("location", "Who can apply", raw.location_restriction?.quote ? "Limited by the posting:" : "", raw.location_restriction?.quote);
  return rows;
}

function ignoredSummary(items) {
  const list = Array.isArray(items) ? items.filter((item) => item && typeof item === "object") : [];
  const negated = [...new Set(list.filter((item) => item.reason === "negated").map((item) => text(item.skill)).filter(Boolean))];
  return {
    keywordLists: list.filter((item) => item.reason === "keyword_list").length,
    negated,
    instructions: list.filter((item) => item.reason === "instructions_to_ai").length,
  };
}

// null when the response has no requirements (older backend, or a job
// shown from a list): the section is then not shown at all.
export function postingRequirements(raw) {
  if (!raw || typeof raw !== "object" || !raw.skills || typeof raw.skills !== "object") return null;

  const required = skillList(raw.skills.required);
  const preferred = skillList(raw.skills.preferred);
  const other = skillList(raw.skills.other);
  const rows = facts(raw);
  const ignored = ignoredSummary(raw.ignored);

  return {
    required,
    preferred,
    other,
    facts: rows,
    ignored,
    hasIgnored: ignored.keywordLists > 0 || ignored.negated.length > 0 || ignored.instructions > 0,
    empty: !required.length && !preferred.length && !other.length && !rows.length,
  };
}

// Short summary for the folded section on phones ("4 required · 2 preferred").
export function requirementsSummary(found) {
  if (!found) return "";
  const parts = [];
  if (found.required.length) parts.push(`${found.required.length} required`);
  if (found.preferred.length) parts.push(`${found.preferred.length} preferred`);
  return parts.join(" · ");
}

export function ignoredText(ignored) {
  const parts = [];
  if (ignored.keywordLists) {
    parts.push(ignored.keywordLists === 1 ? "a keyword or tag list" : `${ignored.keywordLists} keyword or tag lists`);
  }
  if (ignored.negated.length) {
    parts.push(`skills the posting says are not used or not needed (${ignored.negated.join(", ")})`);
  }
  if (ignored.instructions) {
    parts.push(
      ignored.instructions === 1 ? "a sentence addressed to AI tools" : `${ignored.instructions} sentences addressed to AI tools`
    );
  }
  if (!parts.length) return "";
  const joined = parts.length === 1 ? parts[0] : `${parts.slice(0, -1).join(", ")} and ${parts[parts.length - 1]}`;
  return `Not counted as requirements: ${joined}.`;
}

// Phase 3C: what a posting asks for, as the backend read it from the
// posting's own text (services/job_requirements.py - fixed rules, no AI).
// Display only: nothing here changes a score, a ranking or a status.
//
// Phase 3C.1: when the response carries the richer reading
// (skill_classes, groups, experience, education, compensation, location,
// eligibility statements, conflicts), it is shown instead: technologies
// used in the work, either/or choices, every pay statement, who may apply,
// what the posting says about eligibility (never about the user) and
// anything unclear or contradictory. Quotes are the posting's exact words;
// the heading a line sat under is shown next to the quote, not inside it.
// Older responses (Phase 3C shape) are shown as before, and leave
// eligibility to the "Eligibility stated in the posting" section.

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

const DEGREE_NAMES = {
  // Phase 4D.2.3: a degree with no level ("A degree in Finance", "graduates in Mechanical Engineering").
  any: "Degree",
  associate: "Associate degree",
  bachelor: "Bachelor's degree",
  master: "Master's degree",
  phd: "PhD",
};
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

function monthYear(value) {
  const match = /^(\d{4})-(\d{2})$/.exec(text(value));
  if (!match) return "";
  const month = MONTHS[Number(match[2]) - 1];
  return month ? `${month} ${match[1]}` : "";
}

function money(value, currency, digits) {
  try {
    // Phase 4B: no currency is assumed; without one, the plain amount.
    return new Intl.NumberFormat("en-US", {
      ...(currency ? { style: "currency", currency } : {}),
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
  // Phase 4B: a currency or period the posting did not state ("assumed")
  // is not shown as stated.
  const assumed = Array.isArray(salary.assumed) ? salary.assumed : [];
  const currency = assumed.includes("currency") ? null : salary.currency;
  // Phase 4D.1: an amount read from the posting text with one end missing
  // was written "up to ..." or "at least ..." (a job board's single amount
  // says neither, so it is shown as given).
  const bound = salary.source === "description" && (low === null) !== (high === null) ? (low === null ? "up to " : "at least ") : "";
  const range =
    low !== null && high !== null && low !== high
      ? `${money(low, currency, digits)} – ${money(high, currency, digits)}`
      : bound + money(low ?? high, currency, digits);
  const shownPeriod = assumed.includes("period") ? null : salary.period;
  // Phase 4D.1: every stated period (the posting text can state a month, a week, a day or a total).
  const period = PERIODS[shownPeriod] || "";
  const missing = [!currency && "currency", assumed.includes("period") && "period"].filter(Boolean);
  return range + period + (missing.length ? ` (${missing.join(" and ")} not stated)` : "");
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
  if (!raw || typeof raw !== "object") return null;
  if (raw.skill_classes && typeof raw.skill_classes === "object") return understoodPosting(raw);
  if (!raw.skills || typeof raw.skills !== "object") return null;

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
    // Phase 3C.1 parts, empty for the Phase 3C shape.
    responsibility: [],
    choices: [],
    eligibility: [],
    conflicts: [],
    truncated: false,
  };
}

// ---------------------------------------------------------------- Phase 3C.1

const list = (value) => (Array.isArray(value) ? value.filter((item) => item && typeof item === "object") : []);
const isNumber = (value) => typeof value === "number" && Number.isFinite(value);

// The posting's exact words, and the heading they sat under (separately).
function source(evidence) {
  if (!evidence || typeof evidence !== "object") return { quote: "", heading: "" };
  return { quote: text(evidence.quote), heading: text(evidence.heading) };
}

function classList(items) {
  const seen = new Set();
  return list(items)
    .filter((item) => text(item.skill))
    .map((item) => ({ skill: text(item.skill), version: text(item.version), ...source(item.evidence) }))
    .filter((item) => {
      const key = item.skill.toLowerCase();
      if (seen.has(key)) return false;
      seen.add(key);
      return true;
    });
}

function joinWords(words, last = "or") {
  if (words.length <= 1) return words.join("");
  return `${words.slice(0, -1).join(", ")} ${last} ${words[words.length - 1]}`;
}

export function durationText(years) {
  if (!isNumber(years) || years < 0) return "";
  if (years > 0 && (years < 1 || !Number.isInteger(years))) {
    const months = Math.round(years * 12);
    return `${months} ${months === 1 ? "month" : "months"}`;
  }
  return `${years} ${years === 1 ? "year" : "years"}`;
}

// Phase 4D.2.1: each path of a degree-or-experience alternative in the
// posting's own terms ("degree in IT", "3 years of comparable experience",
// "master's degree with 2 years of experience"), as the matching text says it.
const OPTION_DEGREES = {
  associate: "associate degree",
  bachelor: "bachelor's degree",
  master: "master's degree",
  phd: "PhD",
  any: "degree",
};
// Phase 4D.2.4 (D2): common abbreviations in capitals, every other word in title case ("Degree in IT",
// "HVAC Technology"); a field already written with capitals is shown as written.
const FIELD_NAMES = {
  it: "IT", cs: "CS", is: "IS", hr: "HR", hvac: "HVAC", gis: "GIS", ux: "UX", ui: "UI", mis: "MIS", cis: "CIS",
  ai: "AI", ml: "ML", ems: "EMS", esl: "ESL", stem: "STEM", cnc: "CNC", cad: "CAD", erp: "ERP", seo: "SEO",
  ehs: "EHS", bsn: "BSN",
};
const SMALL_WORDS = new Set(["and", "of", "in", "or", "the", "for"]);

export function fieldName(field) {
  const value = String(field || "").trim();
  if (FIELD_NAMES[value.toLowerCase()]) return FIELD_NAMES[value.toLowerCase()];
  if (/[A-Z]/.test(value)) return value;
  return value
    .split(" ")
    .map((word) => FIELD_NAMES[word] || (SMALL_WORDS.has(word) ? word : word.charAt(0).toUpperCase() + word.slice(1)))
    .join(" ");
}

function yearsWords(years, kind) {
  const duration = durationText(years);
  return duration ? `${duration} of ${text(kind) ? `${text(kind)} ` : ""}experience` : "";
}

function optionText(option, detail = {}, completed = false) {
  if (!option || typeof option !== "object") return "";
  const fields = Array.isArray(detail?.fields) ? detail.fields.map(text).filter(Boolean) : [];
  if (OPTION_DEGREES[option.degree]) {
    // Phase 4D.2.3: "completed bachelor's degree" when the posting asks for a completed degree.
    let words = `${completed ? "completed " : ""}${OPTION_DEGREES[option.degree]}`;
    if (fields.length) words += ` in ${fields.map(fieldName).join(" or ")}`;
    if (isNumber(option.years)) words += ` with ${yearsWords(option.years, detail?.kind)}`;
    return words;
  }
  if (option.education === "equivalent") return "equivalent education";
  if (isNumber(option.years)) return yearsWords(option.years, detail?.kind);
  if (option.experience === "combination") return "an equivalent combination of education and experience";
  if (option.experience === "equivalent") return "equivalent experience";
  return "";
}

// "One of: React, Angular or Vue.js", "At least 2 of: ...", "Python and one
// of React or Angular", or the alternatives as the posting lists them.
export function choiceText(group) {
  if (!group || typeof group !== "object") return "";
  const names = (items) =>
    (Array.isArray(items) ? items : []).map((item) => (typeof item === "string" ? item : choiceText(item))).filter(Boolean);
  const items = names(group.items);
  if (["any", "at_least", "all", "ambiguous"].includes(group.type) && items.length < 2) return "";
  if (group.type === "any") return `One of ${joinWords(items)}`;
  if (group.type === "at_least" && isNumber(group.min)) return `At least ${group.min} of ${joinWords(items, "and")}`;
  if (group.type === "all") return joinWords(items.map((part) => part.replace(/^One of /, "one of ")), "and");
  if (group.type === "ambiguous") return `${joinWords(items, "/")} (the posting's and/or wording is unclear)`;
  if (group.type === "alternative") {
    // Phase 4D.2.1: wording this app cannot read reliably keeps the posting's
    // own text (quoted under it) and says it needs confirmation.
    // Phase 4D.2.2: "Education or experience"; a statement the reader could not interpret reliably says so.
    if (group.unresolved === true) {
      return "Education or experience: this app could not interpret this requirement reliably; it needs confirmation from the employer";
    }
    if (group.unclear === true) return "Education or experience: the wording is unclear and needs confirmation from the employer";
    const details = Array.isArray(group.option_details) ? group.option_details : [];
    const completed = group.completed_required === true;
    const options = list(group.options).map((option, index) => optionText(option, details[index], completed)).filter(Boolean);
    if (options.length < 2) return "";
    const words = options.join(" or ");
    return `${words.charAt(0).toUpperCase()}${words.slice(1)}.`;
  }
  return "";
}

// Phase 4D.2: every level the posting reader gives (4D.1 gave the first
// four). A value this list does not know shows nothing, as an unknown level.
export const POSTING_LEVELS = {
  intern: "Internship",
  apprentice: "Apprenticeship",
  new_grad: "New graduates",
  entry: "Entry level",
  junior: "Junior",
  mid: "Mid level",
  senior: "Senior",
  staff: "Staff or principal",
  lead: "Lead",
  manager: "Manager",
  director: "Director or executive",
};

export const STUDENT_POSITION = "Student position";

// "2 years preferred, not required" when the posting prefers years but asks
// for none.
export function preferredText(experience) {
  const low = experience?.preferred_min_years;
  const high = experience?.preferred_max_years;
  if (experience?.min_years != null || !durationText(low) || low <= 0) return "";
  const span = durationText(high) && high > low && Number.isInteger(low) && Number.isInteger(high)
    ? `${low}–${durationText(high)}` : durationText(low);
  return `${span} preferred, not required`;
}

// Phase 4D.2: "no experience required" is its own field; an older response
// without it used "optional" for the same thing.
function noExperienceNeeded(experience) {
  if (typeof experience.no_experience_required === "boolean") return experience.no_experience_required;
  return experience.optional === true;
}

function experienceRows(experience, add) {
  if (!experience || typeof experience !== "object") return;
  const evidence = list(experience.evidence);
  const byRule = (rule) => evidence.find((item) => item.rule === rule);
  const low = experience.min_years;
  const high = experience.max_years;
  let value = "";
  if (durationText(low) && durationText(high) && high > low && Number.isInteger(low) && Number.isInteger(high)) {
    value = `${low}–${durationText(high)}`;
  } else if (low === 0) value = "No minimum (0 years accepted)";
  else if (durationText(low)) value = `At least ${durationText(low)}`;
  else if (preferredText(experience)) value = preferredText(experience);
  else if (noExperienceNeeded(experience)) value = "No experience needed";
  // Phase 4D.2.3: years the posting mentions without saying they are required: its own words, to confirm.
  else if (durationText(experience.unconfirmed_min_years)) {
    value = `${durationText(experience.unconfirmed_min_years)} mentioned, not stated as required (needs confirmation from the employer)`;
  }
  // Years asked for with particular skills, in the same row.
  const specific = experience.specific && typeof experience.specific === "object" ? experience.specific : {};
  const named = Object.entries(specific)
    .filter(([, years]) => durationText(years))
    .map(([area, years]) => `${area} ${durationText(years)}`);
  if (named.length) value = value ? `${value} (${named.join(", ")})` : named.join(", ");
  add("years", "Experience", value,
    byRule("years_of_experience") || (low == null && byRule("preferred_years")) || byRule("no_experience_needed")
      || (low == null && byRule("unconfirmed_years")));
  // Phase 4D.2: the level of this opening only (never another role's
  // seniority), and where it was stated: a quote from the posting, or a note
  // when the job title states it.
  if (experience.level_status === "ambiguous") {
    add("level", "Level", "Not clearly stated (the job title gives a range)", null, "from the job title");
  } else {
    // Phase 4D.2.1: a student position ("Student Assistant") is not an internship.
    const levelName = experience.level === "intern" && experience.level_kind === "student" ? STUDENT_POSITION : POSTING_LEVELS[experience.level];
    add("level", "Level", levelName || "", experience.level_source === "title" ? null : byRule("experience_level"),
      experience.level_source === "title" ? "from the job title" : "");
  }
  if (experience.internship_experience === "required" || experience.internship_experience === "preferred") {
    add("internship", "Internships", `Internship experience ${experience.internship_experience}`, byRule("internship_experience"));
  }
}

function educationRow(education, add) {
  if (!education || typeof education !== "object") return;
  const name = DEGREE_NAMES[education.level] || "";
  const majors = Array.isArray(education.majors) ? education.majors.map(text).filter(Boolean).map(fieldName) : [];
  const details = [];
  if (education.status === "pursuing") details.push("currently studying");
  if (education.status === "completed") details.push("completed");
  if (education.required === "preferred") details.push("preferred");
  if (education.required === "or_equivalent_experience") details.push("or equivalent experience");
  if (education.required === "alternative") details.push("or another option under “Either / or”");
  if (education.required === "unclear") details.push("the degree-or-experience wording is unclear (see “Either / or”)");
  // Phase 4D FINAL (B): a degree the posting asks for that this app could not read; the posting's words are quoted.
  if (education.required === "unresolved") details.push("a degree is named, but this app could not read it; it needs confirmation from the employer");
  if (isNumber(education.min_gpa)) details.push(`minimum GPA ${education.min_gpa}`);
  if (education.returning_student === true) details.push("must be returning to school");
  const head = name ? `${name}${majors.length ? ` in ${joinWords(majors)}` : ""}` : "";
  const value = [head, details.join(", ")].filter(Boolean).join(name ? " — " : "");
  add("degree", "Education", value ? value.charAt(0).toUpperCase() + value.slice(1) : "", list(education.evidence)[0]);
}

const PERIODS = { hour: " per hour", day: " per day", week: " per week", month: " per month", year: " per year", total: " in total" };

// Phase 4D.1: what each kind of amount is called. Pay for this opening is
// "salary", "stipend" or "one_time"; the rest is supplementary compensation,
// shown apart and never as the job's pay.
export const PAY_KINDS = Object.freeze(["salary", "stipend", "one_time"]);
// Pay that is normally given for a period (a one-time payment is not).
const PERIOD_NEEDED = new Set(["salary", "stipend"]);
export const COMPENSATION_LABELS = Object.freeze({
  commission: "Commission",
  bonus: "Bonus",
  signing_bonus: "Signing bonus",
  incentive: "Performance incentive",
  on_target: "On-target earnings",
  education_assistance: "Education assistance",
  relocation: "Relocation",
  allowance: "Allowance",
  premium: "Shift or overtime premium",
});
const KIND_WORDS = {
  stipend: " stipend",
  one_time: " one-time payment",
  commission: " commission",
  bonus: " bonus",
  signing_bonus: " signing bonus",
  incentive: " performance incentive",
  on_target: " on-target earnings (not guaranteed)",
  education_assistance: " education assistance",
  relocation: " relocation assistance",
  allowance: " allowance",
  premium: " premium",
};
export const NOT_PAY_REASONS = Object.freeze({
  other_role: "another role's or other employees' pay",
  future_pay: "future pay (after a conversion, graduation or raise)",
  comparison: "a comparison or an average",
  tips: "an estimate of tips",
});

// One pay statement as the posting gives it. No conversion; a currency the
// posting does not make clear is not guessed.
export function payText(item) {
  if (!item || typeof item !== "object") return "";
  if (item.kind === "unpaid") return "Unpaid";
  if (item.kind === "commission_only") return "Commission only: the posting states no base pay";
  const low = isNumber(item.min) ? item.min : null;
  const high = isNumber(item.max) ? item.max : null;
  if (low === null && high === null) return "";
  const digits = [low, high].some((value) => value !== null && !Number.isInteger(value)) ? 2 : 0;
  // Phase 4C: a sign written without a currency code ("$", used by several
  // currencies) is shown as written; the currency is still "not stated".
  const symbol = !item.currency && typeof item.symbol === "string" && item.symbol.length <= 4 ? item.symbol : "";
  const format = (value) =>
    item.currency
      ? money(value, item.currency, digits)
      : symbol + new Intl.NumberFormat("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits }).format(value);
  // Phase 4D.1: "up to" has no minimum and "at least" no maximum; neither is invented.
  const range =
    low !== null && high !== null
      ? low !== high ? `${format(low)} – ${format(high)}` : format(low)
      : low === null ? `up to ${format(high)}` : `at least ${format(low)}`;
  const kind = KIND_WORDS[item.kind] || "";
  const where = text(item.location) ? `${text(item.location)}: ` : "";
  // Phase 4D.1: "dollars" written without a sign is kept (it does not say which dollar).
  const word = !item.currency && !symbol && /\bdollars?\b/i.test(text(item.evidence?.quote)) ? " dollars" : "";
  // A one-time payment is one amount already; "in total" would repeat it.
  const period = item.kind === "one_time" && item.period === "total" ? "" : PERIODS[item.period] || "";
  // Phase 4D.1: what the posting leaves unknown is said, never filled in.
  const missing = [!item.currency && "currency", !item.period && PERIOD_NEEDED.has(item.kind) && "period"].filter(Boolean);
  return `${where}${range}${word}${kind}${period}${missing.length ? ` (${missing.join(" and ")} not stated)` : ""}`;
}

// "the United States", "the Netherlands"; "Canada".
const place = (value) => (/^(united|netherlands|philippines|czech|bahamas)\b/i.test(value) ? `the ${value}` : value);

const RESTRICTION_TEXT = {
  country: (value) => `Must be in ${place(value)}`,
  state: (value) => `Must be in ${value}`,
  city: (value) => `Near ${value}`,
  region: (value) => `Must be in ${value}`,
  timezone: (value) => `Must work in ${value}`,
  students: (value) => `Only ${value}`,
};

function locationRows(location, add) {
  if (!location || typeof location !== "object") return;
  const arrangements = Array.isArray(location.arrangements) ? location.arrangements.map(text).filter(Boolean) : [];
  const evidence = list(location.evidence);
  const byRule = (...rules) => evidence.find((item) => rules.includes(item.rule));
  if (arrangements.length) {
    const days = isNumber(location.office_days)
      ? ` (${location.office_days} ${location.office_days === 1 ? "day" : "days"} a week in the office)`
      : "";
    add("arrangement", "Work arrangement", arrangements.join(", ") + days, byRule("hybrid", "remote", "onsite", "office_days"),
      location.arrangement_source === "job_board" ? "from the job board's listing" : "");
  }
  list(location.restrictions).forEach((item, index) => {
    const describe = RESTRICTION_TEXT[item.kind];
    if (describe && text(item.value)) add(`where-${index}`, "Who can apply", describe(text(item.value)), item.evidence);
  });
  if (location.relocation === "required") add("relocation", "Relocation", "Relocation required", byRule("relocation"));
  if (location.relocation === "offered") add("relocation", "Relocation", "Relocation help offered", byRule("relocation"));
  if (location.travel === true) add("travel", "Travel", "Some travel", byRule("travel"));
}

const SOURCE_NOTES = { title: "from the job title", job_board: "from the job board's listing" };

function understoodFacts(raw) {
  const rows = [];
  const add = (key, label, value, evidence, note = "") => {
    if (value) rows.push({ key, label, value, ...source(evidence), note });
  };

  experienceRows(raw.experience, add);
  educationRow(raw.education, add);
  const from = monthYear(raw.graduation_window?.from);
  const to = monthYear(raw.graduation_window?.to);
  add("graduation", "Graduation", from && to ? `Between ${from} and ${to}` : "", raw.graduation_window?.evidence);

  const types = list(raw.employment_types);
  if (types.length) {
    // Quote the description when any type came from it; otherwise say where
    // the type came from (the title or the job board).
    const quoted = types.find((item) => item.evidence);
    add("employment", "Employment", types.map((item) => text(item.value)).filter(Boolean).join(", "), quoted?.evidence,
      quoted ? "" : SOURCE_NOTES[types[0].source] || "");
  }
  locationRows(raw.location, add);
  list(raw.compensation).forEach((item, index) => {
    add(`pay-${index}`, "Pay", payText(item), item.context || item.evidence, item.evidence ? "" : SOURCE_NOTES[item.source] || "");
  });
  // Phase 4D.1: supplementary compensation under its own name, never "Pay".
  list(raw.supplementary_compensation).forEach((item, index) => {
    add(`extra-${index}`, COMPENSATION_LABELS[item.kind] || "Other compensation", payText(item), item.context || item.evidence);
  });
  // Amounts that look like pay but are not this job's, said plainly.
  list(raw.compensation_not_pay).forEach((item, index) => {
    const amount = text(item.evidence?.quote);
    const reason = NOT_PAY_REASONS[item.reason];
    if (amount && reason) {
      add(`not-pay-${index}`, "Not this job's pay", `${amount}: ${reason}`, item.context || item.evidence);
    }
  });
  // A sentence that gave several facts is quoted once, at its first fact.
  return rows.map((row, index) =>
    index > 0 && row.quote && row.quote === rows[index - 1].quote
      ? { ...row, quote: "", heading: "", note: "same sentence as above" }
      : row
  );
}

const SPONSORSHIP_TEXT = {
  no_sponsorship: "No visa sponsorship",
  will_sponsor: "Visa sponsorship offered",
  may_sponsor: "Visa sponsorship may be possible",
  conflicting: "Contradicts itself about visa sponsorship",
};

// What the posting says about who may apply - a statement about the
// posting, never about the user.
function eligibilityRows(eligibility) {
  if (!eligibility || typeof eligibility !== "object") return [];
  const describe = {
    work_authorization: () => "Work authorization required",
    sponsorship: () => {
      const base = SPONSORSHIP_TEXT[eligibility.sponsorship] || "";
      return base && eligibility.sponsorship === "no_sponsorship" && eligibility.no_future_sponsorship === true
        ? `${base}, now or in the future`
        : base;
    },
    citizenship: () =>
      eligibility.citizenship_required === true
        ? `Citizenship required${eligibility.permanent_residents_accepted === true ? " (permanent residents accepted)" : ""}`
        : "",
    clearance: () => (text(eligibility.clearance) ? `Security clearance: ${text(eligibility.clearance)}` : ""),
    export_control: () => "Export-control rules apply",
    cpt_opt: () =>
      ({ accepted: "CPT/OPT students may apply", not_accepted: "CPT/OPT students are not eligible", mentioned: "Mentions CPT/OPT" })[
        eligibility.cpt_opt
      ] || "",
    enrollment: () => "Current students only",
  };
  const seen = new Set();
  const rows = [];
  for (const statement of list(eligibility.statements)) {
    const topic = text(statement.topic);
    if (seen.has(topic) || !describe[topic]) continue;
    const value = describe[topic]();
    if (!value) continue;
    seen.add(topic);
    // A contradiction is quoted in full in the "Unclear" note; quoting
    // one side here would read as if it were the answer.
    const conflicting = topic === "sponsorship" && eligibility.sponsorship === "conflicting";
    rows.push(
      conflicting
        ? { key: topic, value, quote: "", heading: "", note: "see “Unclear or contradictory” above" }
        : { key: topic, value, ...source(statement.evidence), note: "" }
    );
  }
  return rows.map((row, index) =>
    index > 0 && row.quote && row.quote === rows[index - 1].quote
      ? { ...row, quote: "", heading: "", note: "same sentence as above" }
      : row
  );
}

function conflictRows(conflicts) {
  return list(conflicts)
    .filter((item) => text(item.detail))
    .map((item, index) => ({
      key: `${text(item.kind)}-${index}`,
      detail: text(item.detail),
      quotes: list(item.evidence).map((evidence) => text(evidence.quote)).filter(Boolean),
    }));
}

function understoodIgnored(raw) {
  const ignored = ignoredSummary(raw.ignored);
  const notNeeded = classList(raw.skill_classes.not_required).map((item) => item.skill);
  return { ...ignored, negated: [...new Set([...ignored.negated, ...notNeeded])] };
}

// Phase 3G: the posting's qualifications, as the local match counts them -
// an "or" group ("Python or Java") is ONE qualification, a skill outside
// every group is one. "Python or Java, Django or Flask, Docker" is three
// required qualifications naming five technologies, never "5 required".
const SKILL_GROUPS = ["any", "at_least", "all", "ambiguous"];

function groupNames(group) {
  return (Array.isArray(group?.items) ? group.items : []).flatMap((item) =>
    typeof item === "string" ? [item] : groupNames(item)
  );
}

function groupLabel(group) {
  const names = groupNames(group).map(text).filter(Boolean);
  if (group.type === "any") return joinWords(names);
  return choiceText(group);
}

export function qualifications(skills, groups, wanted) {
  const inClass = list(groups).filter(
    (group) => SKILL_GROUPS.includes(group.type) && (group.class === "preferred") === (wanted === "preferred") && groupLabel(group)
  );
  const grouped = new Set(inClass.flatMap(groupNames).map((name) => text(name).toLowerCase()));
  return [
    ...inClass.map((group, index) => ({ key: `group-${index}`, value: groupLabel(group), options: groupNames(group).length, ...source(group.evidence) })),
    ...skills
      .filter((item) => !grouped.has(item.skill.toLowerCase()))
      .map((item) => ({ key: `skill-${item.skill}`, value: item.version ? `${item.skill} ${item.version}` : item.skill, options: 1, quote: item.quote, heading: item.heading })),
  ];
}

function understoodPosting(raw) {
  const classes = raw.skill_classes;
  const required = classList(classes.required);
  const preferred = classList(classes.preferred);
  const responsibility = classList(classes.responsibility);
  const other = classList([...list(classes.company), ...list(classes.informational)]);
  const choices = list(raw.groups)
    .map((group, index) => ({
      key: `${text(group.type)}-${index}`,
      type: text(group.type),
      value: choiceText(group),
      preferred: group.class === "preferred",
      ...source(group.evidence),
    }))
    .filter((item) => item.value);
  const rows = understoodFacts(raw);
  const eligibility = eligibilityRows(raw.eligibility);
  const conflicts = conflictRows(raw.conflicts);
  const ignored = understoodIgnored(raw);

  return {
    required,
    preferred,
    requiredQualifications: qualifications(required, raw.groups, "required"),
    preferredQualifications: qualifications(preferred, raw.groups, "preferred"),
    responsibility,
    other,
    // Skill groups are shown as qualifications above; "Either / or" keeps
    // the other alternatives (a degree or equivalent experience).
    choices: choices.filter((item) => !SKILL_GROUPS.includes(item.type)),
    facts: rows,
    eligibility,
    conflicts,
    ignored,
    truncated: raw.truncated === true,
    hasIgnored: ignored.keywordLists > 0 || ignored.negated.length > 0 || ignored.instructions > 0,
    empty:
      !required.length &&
      !preferred.length &&
      !responsibility.length &&
      !other.length &&
      !choices.length &&
      !rows.length &&
      !eligibility.length &&
      !conflicts.length,
  };
}

// Short summary for the folded section on phones ("4 required · 2 preferred").
export function requirementsSummary(found) {
  if (!found) return "";
  const parts = [];
  // Phase 3G: qualifications, not technologies ("3 required (5 technologies)").
  const required = found.requiredQualifications || found.required.map((item) => ({ value: item.skill }));
  const preferred = found.preferredQualifications || found.preferred.map((item) => ({ value: item.skill }));
  if (required.length) {
    parts.push(found.required.length > required.length ? `${required.length} required (${found.required.length} technologies)` : `${required.length} required`);
  }
  if (preferred.length) {
    parts.push(found.preferred.length > preferred.length ? `${preferred.length} preferred (${found.preferred.length} technologies)` : `${preferred.length} preferred`);
  }
  if (found.conflicts?.length) parts.push(found.conflicts.length === 1 ? "1 unclear point" : `${found.conflicts.length} unclear points`);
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

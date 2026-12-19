// Phase 3F: optional AI career insights for one saved job (backend
// services/career_insights.py). Display helpers only - nothing here calls
// the backend. The free local comparison never depends on these.

export const INSIGHT_SECTIONS = [
  ["role_overview", "Role overview"],
  ["fit", "Why your background may fit"],
  ["relevant", "Relevant skills and experience"],
  ["requirements_to_review", "Requirements to review"],
  ["resume_emphasis", "Resume emphasis suggestions"],
  ["interview_topics", "Interview preparation topics"],
  ["next_steps", "Suggested next steps"],
];

export const INSIGHT_OUTDATED_REASONS = {
  profile_changed: "your profile or resume evidence changed",
  job_description_changed: "this posting changed",
  matching_rules_changed: "this app's matching rules changed",
  insight_rules_changed: "this app's checks for AI insights changed",
};

// The confirmation dialog: short, but cost, what is sent and not sent,
// storage, cancelling and the limits of the checks are all stated before
// anything is sent (Phase 3G). What is sent comes from the server
// (request.sent / request.never_sent).
export const INSIGHT_CONSENT = {
  cost: "Uses AI credits: one request when you press Send. It is not retried automatically. Cancel sends nothing.",
  saved: "The checked insights are saved for this job until you remove them (free) or remove your resume. The request itself is not stored.",
  checked: "AI text can be wrong. This server checks each item against your information and leaves out what it cannot check, but the checks cannot catch every mistake.",
  unchanged: "Your resume, profile, preferences, match labels and application status are not changed by it.",
  changed: "What would be sent changed since you opened this (your profile, your evidence choices or the posting). Review it again before sending.",
};

export const INSIGHT_ERRORS = {
  ai_service_not_configured: "AI is not set up on this server. Everything else on this page works without it.",
  ai_credits_exhausted: "The AI account has run out of credits or reached its limit. Nothing was saved.",
  ai_service_busy: "The AI service is busy or at its usage limit. Nothing was saved; try again later.",
  ai_service_timeout: "The AI service did not answer in time. Nothing was saved and it was not retried. The provider may still count the request, so whether it was billed is unknown.",
  ai_service_unavailable: "The AI service could not be reached. Nothing was saved.",
  ai_response_unusable: "The AI answer could not be used, so nothing was saved. It was not retried.",
  ai_output_limit: "The AI answer reached this feature's output limit and was cut off, so it was not used and nothing was saved. It was not retried. The provider may still count it as a used request.",
  ai_response_incomplete: "The AI service stopped its answer before it was complete, so nothing was saved. It was not retried. The provider may still count it as a used request.",
  ai_claims_unverified: "Nothing in the AI answer could be checked against your information, so nothing was saved.",
  insight_in_progress: "AI career insights for this job are already being prepared.",
  profile_needed: "Add your resume or profile first: the insights are about your information.",
  job_description_too_short: "This posting has too little description to write insights about.",
  consent_required: "Review what would be sent and confirm it first. Nothing was sent.",
  consent_outdated: "What would be sent changed since you confirmed. Nothing was sent - review it and confirm again.",
  insight_not_saved_changed: "Your information, this job or the saved insights changed while the AI was answering, so the answer was not saved. The request may still count as used.",
};

function list(value) {
  return Array.isArray(value) ? value : [];
}

function text(value) {
  return typeof value === "string" ? value.trim() : "";
}

// Phase 3G.1: what matters first. Required qualifications that need your
// attention, then evidenced strengths, resume improvements, projects to
// discuss, optional preferred qualifications, other interview topics and
// next steps. The role overview stays first as context.
export const INSIGHT_ORDER = [
  ["role_overview", "role_overview", "Role overview"],
  ["required_to_review", "requirements_to_review", "Required qualifications to review"],
  ["fit", "fit", "Why your background may fit"],
  ["relevant", "relevant", "Relevant skills and experience"],
  ["resume_emphasis", "resume_emphasis", "Resume emphasis suggestions"],
  ["projects_to_discuss", "interview_topics", "Projects to discuss"],
  ["preferred_to_review", "requirements_to_review", "Preferred qualifications (optional)"],
  ["interview_topics", "interview_topics", "Interview preparation topics"],
  ["next_steps", "next_steps", "Suggested next steps"],
];

function isPreferredOnly(item) {
  const classes = list(item?.requirement_classes);
  return classes.length > 0 && classes.every((value) => value === "preferred");
}

function isProjectTopic(item) {
  return list(item?.fact_types).includes("project");
}

// Which saved items go in a group. Insights saved before Phase 3G.1 have
// no classes or fact types: their review items count as required and their
// topics stay together, as they were shown before.
const GROUP_FILTER = {
  required_to_review: (item) => !isPreferredOnly(item),
  preferred_to_review: isPreferredOnly,
  projects_to_discuss: isProjectTopic,
  interview_topics: (item) => !isProjectTopic(item),
};

// Phase 3G.2: the kind of each AI line. Required and optional (preferred)
// lines look different; "learning opportunity" only for a requirement your
// profile does not show yet - never for a generic next step.
const NOT_SHOWN = new Set(["none", "unknown", "related", "partially"]);

export function itemKind(sectionKey, item) {
  const optional = sectionKey === "preferred_to_review";
  const required = sectionKey === "required_to_review";
  const learning = (optional || required) && list(item?.requirement_results).some((value) => NOT_SHOWN.has(value));
  if (optional) return { tag: "Optional", tone: "optional", text: learning ? "AI suggestion · learning opportunity" : "AI suggestion" };
  if (required) return { tag: "Required", tone: "required", text: learning ? "AI suggestion · learning opportunity" : "AI suggestion" };
  return { tag: "", tone: "", text: "AI suggestion" };
}

// The saved insight's sections, in priority order, skipping empty ones.
export function insightSections(content) {
  const sections = content?.sections || {};
  return INSIGHT_ORDER.map(([key, source, title]) => {
    if (key === "role_overview") {
      const overview = text(sections.role_overview?.text);
      // Phase 3G: what the posting states, from this app's reading, beside the AI's summary.
      return { key, title, overview, postingFacts: text(sections.role_overview?.posting_facts), items: [] };
    }
    const keep = GROUP_FILTER[key] || (() => true);
    const items = list(sections[source]).filter(keep).map((item, index) => ({
      key: `${key}-${index}`,
      advice: text(item?.advice),
      // Phase 3G: what the cited facts show, written by this app (a
      // statement about you is never shown in the AI's words).
      evidence: list(item?.evidence).map(text).filter(Boolean),
      replaced: Number(item?.statements_replaced) > 0,
      facts: list(item?.facts).map(text).filter(Boolean),
      requirements: list(item?.requirements).map(text).filter(Boolean),
      kind: itemKind(key, item),
    }));
    return { key, title, overview: "", postingFacts: "", items: items.filter((item) => item.advice || item.evidence.length) };
  }).filter((section) => section.overview || section.items.length);
}

// "2 suggestions were left out", grouped by reason.
export function rejectedSummary(content) {
  const rejected = list(content?.rejected);
  const byReason = new Map();
  for (const item of rejected) {
    const reason = text(item?.reason_text) || "It could not be checked.";
    byReason.set(reason, (byReason.get(reason) || 0) + 1);
  }
  return {
    count: rejected.length,
    text: rejected.length ? `${rejected.length} ${rejected.length === 1 ? "suggestion was" : "suggestions were"} left out because ${rejected.length === 1 ? "it" : "they"} could not be checked against your information.` : "",
    reasons: [...byReason.entries()].map(([reason, count]) => ({ reason, count })),
  };
}

export function outdatedText(reasons) {
  const parts = list(reasons).map((reason) => INSIGHT_OUTDATED_REASONS[reason]).filter(Boolean);
  if (!parts.length) return "";
  return `Made before ${parts.join(" and ")}. Kept as it was - it is never regenerated automatically.`;
}

export function insightErrorText(error) {
  return INSIGHT_ERRORS[error?.code] || text(error?.message) || "The request did not complete. Nothing was saved.";
}

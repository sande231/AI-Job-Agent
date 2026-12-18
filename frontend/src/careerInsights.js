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

// The confirmation dialog (spec section 14): what is generated, what it
// may cost, what is saved and what never changes. What is sent comes
// from the server (request.sent / request.never_sent).
export const INSIGHT_CONSENT = {
  generated: "Seven short sections about this job: role overview, why your background may fit, relevant skills and experience, requirements to review, resume emphasis, interview topics and next steps.",
  cost: "Uses AI credits: one request, only when you confirm. It is not retried automatically.",
  saved: "The checked insights are saved for this job until you remove them, or remove your resume. The request itself is not saved.",
  unchanged: "Your resume, profile, preferences, match labels, ranking and application status are never changed by it.",
  checked: "Every suggestion is checked on this server against your information before it is shown; anything that cannot be checked is left out and listed.",
};

export const INSIGHT_ERRORS = {
  ai_service_not_configured: "AI is not set up on this server. Everything else on this page works without it.",
  ai_credits_exhausted: "The AI account has run out of credits or reached its limit. Nothing was saved.",
  ai_service_busy: "The AI service is busy or at its usage limit. Nothing was saved; try again later.",
  ai_service_timeout: "The AI service took too long to answer. Nothing was saved, and it was not retried.",
  ai_service_unavailable: "The AI service could not be reached. Nothing was saved.",
  ai_response_unusable: "The AI answer could not be used, so nothing was saved. It was not retried.",
  ai_claims_unverified: "Nothing in the AI answer could be checked against your information, so nothing was saved.",
  insight_in_progress: "AI career insights for this job are already being prepared.",
  profile_needed: "Add your resume or profile first: the insights are about your information.",
  job_description_too_short: "This posting has too little description to write insights about.",
};

function list(value) {
  return Array.isArray(value) ? value : [];
}

function text(value) {
  return typeof value === "string" ? value.trim() : "";
}

// The saved insight's sections, in order, skipping empty ones.
export function insightSections(content) {
  const sections = content?.sections || {};
  return INSIGHT_SECTIONS.map(([key, title]) => {
    if (key === "role_overview") {
      const overview = text(sections.role_overview?.text);
      return { key, title, overview, items: [] };
    }
    const items = list(sections[key]).map((item, index) => ({
      key: `${key}-${index}`,
      advice: text(item?.advice),
      facts: list(item?.facts).map(text).filter(Boolean),
      requirements: list(item?.requirements).map(text).filter(Boolean),
    }));
    return { key, title, overview: "", items: items.filter((item) => item.advice) };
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

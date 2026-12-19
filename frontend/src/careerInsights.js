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

// The saved insight's sections, in order, skipping empty ones.
export function insightSections(content) {
  const sections = content?.sections || {};
  return INSIGHT_SECTIONS.map(([key, title]) => {
    if (key === "role_overview") {
      const overview = text(sections.role_overview?.text);
      // Phase 3G: what the posting states, from this app's reading, beside the AI's summary.
      return { key, title, overview, postingFacts: text(sections.role_overview?.posting_facts), items: [] };
    }
    const items = list(sections[key]).map((item, index) => ({
      key: `${key}-${index}`,
      advice: text(item?.advice),
      // Phase 3G: what the cited facts show, written by this app (a
      // statement about you is never shown in the AI's words).
      evidence: list(item?.evidence).map(text).filter(Boolean),
      replaced: Number(item?.statements_replaced) > 0,
      facts: list(item?.facts).map(text).filter(Boolean),
      requirements: list(item?.requirements).map(text).filter(Boolean),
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

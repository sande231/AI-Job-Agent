// Phase 3G.1: one confirmation flow for every AI writing feature.
//
// Before a paid request the dialog asks the server what would be sent
// (POST /ai/requests/preview - free, never calls the AI). The answer says
// what is sent and never sent, how many skills left out and evidence items
// marked Ignore were taken out (never which), where the result goes, and
// carries a consent key for exactly that content. The request itself is
// sent with that key; if anything changed in between (profile, privacy
// choices, the job) the server refuses with 409 consent_outdated and
// nothing is sent - the dialog then shows the new description.

export const AI_FEATURES = {
  COVER_LETTER: "cover_letter",
  MATERIALS: "materials",
  FORM_ANSWERS: "form_answers",
  PRACTICE_QUESTIONS: "practice_questions",
  THANK_YOU: "thank_you",
  SUMMARY: "summary",
};

export function previewAiRequest(api, body) {
  return api("/ai/requests/preview", { method: "POST", body });
}

/** The path with the consent key added to its query string. */
export function withConsent(path, consent) {
  if (!consent) return path;
  return `${path}${path.includes("?") ? "&" : "?"}consent=${encodeURIComponent(consent)}`;
}

export function isConsentOutdated(error) {
  return error?.code === "consent_outdated";
}

/** The new description a 409 consent_outdated (or 400 consent_required) carries, if any. */
export function requestFromError(error) {
  return error?.details?.[0]?.request || null;
}

/** Short lines for the dialog's summary (the full lists go in the details). */
export function aiRequestSummary(request) {
  if (!request) return null;
  return {
    cost: "Uses AI credits - one request when you press the button. Not retried automatically. Cancel sends nothing.",
    sent: request.sent?.length ? `Sends: ${request.sent.map(lowerFirst).join("; ")}.` : "",
    privacy: request.privacy?.text || "",
    storage: request.storage || "",
  };
}

function lowerFirst(text) {
  return text ? text.charAt(0).toLowerCase() + text.slice(1) : text;
}

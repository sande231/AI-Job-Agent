// Private topics that are never saved as an ordinary professional draft.
// Mirrors SENSITIVE_TOPIC_PATTERNS in backend/services/ai_service.py, so
// the browser can stop a save BEFORE any request is sent; the backend
// still checks again (it has the last word).

export const SENSITIVE_TOPIC_PATTERNS = {
  "work authorization / citizenship": /\b(authori[sz]ed to work|work authori[sz]ation|citizen|citizenship|green card|permanent resident)\b/i,
  "visa sponsorship": /\b(visa|sponsor|sponsorship|h-?1b)\b/i,
  demographics: /\b(race|ethnicity|gender|disability|disabled|veteran)\b/i,
  "criminal history": /\b(criminal|convicted|conviction|felony)\b/i,
  salary: /\b(salary|compensation|pay expectations?)\b/i,
  relocation: /\b(relocate|relocation|relocating)\b/i,
};

export const USER_INPUT_REQUIRED = "USER INPUT REQUIRED";

// The private topics a text mentions (sorted, no duplicates).
export function findSensitiveTopics(text) {
  const value = String(text ?? "");
  return Object.entries(SENSITIVE_TOPIC_PATTERNS)
    .filter(([, pattern]) => pattern.test(value))
    .map(([topic]) => topic)
    .sort();
}

// Why a professional answer may not be saved, or "" when it may.
// Same wording as the backend's refusal, so the message is consistent.
export function professionalSaveBlock(text) {
  const value = String(text ?? "");

  if (value.toLowerCase().includes(USER_INPUT_REQUIRED.toLowerCase())) {
    return "This answer still says USER INPUT REQUIRED. Write the answer yourself before saving.";
  }

  const topics = findSensitiveTopics(value);

  if (topics.length) {
    return `This answer mentions ${topics.join(", ")}. Answers about private topics are not saved as professional drafts: remove that part, and answer it yourself on the employer's form. Nothing was sent.`;
  }

  return "";
}

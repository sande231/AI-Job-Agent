// Small helpers shared by the UI components (no React here, so they
// are easy to test).

// "Alex Example" -> "AE"; "alex" -> "A"; nothing -> "" (the avatar then
// shows an icon instead of made-up letters).
export function initials(name) {
  const words = String(name || "")
    .trim()
    .split(/\s+/)
    .filter((word) => /\p{L}/u.test(word));

  if (words.length === 0) {
    return "";
  }

  const first = Array.from(words[0])[0];
  const last = words.length > 1 ? Array.from(words[words.length - 1])[0] : "";

  return (first + last).toUpperCase();
}

// "Alex Example" -> "Alex". Empty when there is no usable name.
export function firstName(name) {
  const word = String(name || "")
    .trim()
    .split(/\s+/)
    .find((part) => /\p{L}/u.test(part));

  return word || "";
}

// Badge tone for an application or job status. Status colors carry
// meaning (offer = success, rejected = error); the label is always shown.
const STATUS_TONES = {
  saved: "neutral",
  preparing: "info",
  applied: "primary",
  assessment: "warning",
  interview: "ai",
  offer: "success",
  rejected: "error",
  withdrawn: "neutral",
  discovered: "primary",
  review: "warning",
  // Phase 3B system statuses of a saved discovered job.
  needsreview: "neutral",
  lowmatch: "neutral",
};

export function statusTone(status) {
  const key = String(status || "").toLowerCase().replace(/[^a-z]/g, "");

  return STATUS_TONES[key] || "neutral";
}

// Display preferences kept in the browser's localStorage between
// visits: views, sorts and filter choices only. Never search text,
// application answers, notes, resume contents or credentials.
//
// Every value is checked by the caller's sanitize() when it is read,
// so a damaged or old entry falls back to the defaults.

const PREFIX = "jobAgent.";

function storage() {
  try {
    return typeof window !== "undefined" && window.localStorage ? window.localStorage : null;
  } catch {
    return null; // e.g. storage disabled by the browser
  }
}

export function readPref(key, sanitize, fallback, store = storage()) {
  if (!store) {
    return fallback;
  }

  try {
    const raw = store.getItem(PREFIX + key);
    return raw === null ? fallback : sanitize(JSON.parse(raw), fallback);
  } catch {
    return fallback;
  }
}

export function writePref(key, value, store = storage()) {
  if (!store) {
    return false;
  }

  try {
    store.setItem(PREFIX + key, JSON.stringify(value));
    return true;
  } catch {
    return false; // full or disabled: preferences are optional
  }
}

// Helpers for sanitize() functions.
export const oneOf = (value, allowed, fallback) => (allowed.includes(value) ? value : fallback);

export const stringList = (value, allowed = null, max = 30) =>
  Array.isArray(value)
    ? [...new Set(value.filter((item) => typeof item === "string" && item.length <= 80 && (!allowed || allowed.includes(item))))].slice(0, max)
    : [];

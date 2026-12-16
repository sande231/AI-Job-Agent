import { useSyncExternalStore } from "react";

const QUERY = "(prefers-reduced-motion: reduce)";

function media() {
  return typeof window !== "undefined" && window.matchMedia ? window.matchMedia(QUERY) : null;
}

function subscribe(onChange) {
  const query = media();

  if (!query) {
    return () => {};
  }

  query.addEventListener("change", onChange);
  return () => query.removeEventListener("change", onChange);
}

/** True when the user asked the system for less motion. */
export function useReducedMotion() {
  return useSyncExternalStore(subscribe, () => Boolean(media()?.matches), () => true);
}

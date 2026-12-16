import { useSyncExternalStore } from "react";

// Same width as the mobile layout in App.css (@media max-width: 600px).
export const NARROW_SCREEN_QUERY = "(max-width: 600px)";

function mediaQuery() {
  return typeof window !== "undefined" && window.matchMedia
    ? window.matchMedia(NARROW_SCREEN_QUERY)
    : null;
}

function subscribe(onChange) {
  const query = mediaQuery();

  if (!query) {
    return () => {};
  }

  query.addEventListener("change", onChange);

  return () => query.removeEventListener("change", onChange);
}

/** True on phone-sized screens; follows rotation and resizing. */
export function useNarrowScreen() {
  return useSyncExternalStore(
    subscribe,
    () => Boolean(mediaQuery()?.matches),
    () => false
  );
}

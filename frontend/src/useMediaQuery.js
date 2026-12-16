import { useCallback, useSyncExternalStore } from "react";

// Breakpoints shared by the Discover and Applications layouts
// (they match the @media rules in discover.css / applications.css).
export const PHONE_QUERY = "(max-width: 767px)";
export const WIDE_QUERY = "(min-width: 1200px)";

function media(query) {
  return typeof window !== "undefined" && window.matchMedia ? window.matchMedia(query) : null;
}

/** True while the media query matches; follows resizing and rotation. */
export function useMediaQuery(query) {
  const subscribe = useCallback(
    (onChange) => {
      const list = media(query);

      if (!list) {
        return () => {};
      }

      list.addEventListener("change", onChange);
      return () => list.removeEventListener("change", onChange);
    },
    [query]
  );

  return useSyncExternalStore(
    subscribe,
    () => Boolean(media(query)?.matches),
    () => false
  );
}

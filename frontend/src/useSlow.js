import { useEffect, useState } from "react";

// Phase 4D.1: true once something has been loading for `ms` milliseconds, so
// a drawer can say an answer is slow (it keeps waiting; nothing is retried).
export const SLOW_MS = 8000;
export const SLOW_TEXT = "This is taking longer than usual. You can keep waiting, or close this and try again later.";

export function useSlow(loading, ms = SLOW_MS) {
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    if (!loading) return undefined;
    const timer = setTimeout(() => setSlow(true), ms);
    return () => {
      clearTimeout(timer);
      setSlow(false);
    };
  }, [loading, ms]);
  return loading && slow;
}

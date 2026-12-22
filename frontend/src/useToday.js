// Phase 4D: one shared "today" for the cards and the open details panel.
//
// Relative dates ("Posted 3 days ago", "over 14 days ago") count calendar
// days in the reader's zone and are checked against the frozen server rule,
// which counts UTC days. So "today" moves at the next local midnight or
// the next UTC midnight, whichever comes first, and again whenever the page
// becomes visible or gets focus (after sleep, or a tab left in the
// background, where timers are delayed). One timer for every reader of
// it, none while nothing reads it; no polling and no network.

import { useSyncExternalStore } from "react";

const listeners = new Set();
let today = null;
let timer = null;

// "2026-12-21|2026-12-22": the local day and the UTC day.
export function dayKey(date) {
  return `${date.getFullYear()}-${date.getMonth() + 1}-${date.getDate()}|${date.toISOString().slice(0, 10)}`;
}

// The next moment either day changes (one second past it).
export function nextBoundary(date) {
  const local = new Date(date);
  local.setHours(24, 0, 1, 0); // local date arithmetic: right across daylight-saving changes
  const utc = new Date(Date.UTC(date.getUTCFullYear(), date.getUTCMonth(), date.getUTCDate() + 1, 0, 0, 1));
  return local.getTime() < utc.getTime() ? local : utc;
}

function schedule() {
  clearTimeout(timer);
  const now = Date.now();
  timer = setTimeout(refresh, Math.max(1000, nextBoundary(new Date(now)).getTime() - now));
}

// Checks the day now; tells the readers only when it changed.
export function refresh() {
  const now = new Date();
  if (!today || dayKey(now) !== dayKey(today)) {
    today = now;
    for (const listener of [...listeners]) listener();
  }
  if (listeners.size) schedule();
}

function onWake() {
  if (typeof document === "undefined" || document.visibilityState !== "hidden") refresh();
}

function subscribe(listener) {
  listeners.add(listener);
  if (listeners.size === 1) {
    if (typeof document !== "undefined") document.addEventListener("visibilitychange", onWake);
    if (typeof window !== "undefined") {
      window.addEventListener("focus", onWake);
      window.addEventListener("pageshow", onWake);
    }
    refresh();
  }
  return () => {
    listeners.delete(listener);
    if (!listeners.size) {
      clearTimeout(timer);
      timer = null;
      if (typeof document !== "undefined") document.removeEventListener("visibilitychange", onWake);
      if (typeof window !== "undefined") {
        window.removeEventListener("focus", onWake);
        window.removeEventListener("pageshow", onWake);
      }
    }
  };
}

function snapshot() {
  if (!today) today = new Date();
  return today;
}

// For tests: what is listening, and whether a timer is set.
export function todayState() {
  return { listeners: listeners.size, timer: timer !== null, today };
}

export const todayStore = { subscribe, snapshot };

export function useToday() {
  return useSyncExternalStore(subscribe, snapshot, snapshot);
}

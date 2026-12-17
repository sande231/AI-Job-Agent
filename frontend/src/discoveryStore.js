// Discover Jobs state that outlives the page component: when the user
// opens another page (or the header's Refresh remounts this one) and
// comes back, the tab, search, filters, sort, selected job, last live
// results and scroll positions are as they left them.
//
// Kept in memory - except the filter and sort choices, which are also
// kept in localStorage so they survive a reload (localPrefs.js). The
// search text and job data are never stored in the browser.

import { ARRANGEMENTS, DEFAULT_FILTERS, EMPLOYMENT_TYPES, MIN_MATCH_OPTIONS, TABS } from "./discovery.js";
import { oneOf, readPref, stringList, writePref } from "./localPrefs.js";

const PREFS_KEY = "discover.filters.v1";
const TAB_IDS = TABS.map((tab) => tab.id);
const SORT_IDS = ["match-desc", "match-asc", "newest", "recent", "company", "source"];

// A stored filter set, checked field by field (the search text is not kept).
export function sanitizeFilters(value) {
  const f = value && typeof value === "object" ? value : {};

  return {
    ...DEFAULT_FILTERS,
    location: typeof f.location === "string" && f.location.length <= 80 ? f.location : "",
    arrangements: stringList(f.arrangements, ARRANGEMENTS),
    employment: stringList(f.employment, EMPLOYMENT_TYPES),
    minMatch: oneOf(f.minMatch, MIN_MATCH_OPTIONS, 0),
    statuses: stringList(f.statuses, null, 10),
    preference: oneOf(f.preference, ["any", "no-conflicts", "all-match"], "any"),
    skills: stringList(f.skills),
  };
}

export function sanitizePrefs(value, fallback) {
  if (!value || typeof value !== "object") {
    return fallback;
  }

  const filters = {};
  const sort = {};

  for (const id of TAB_IDS) {
    filters[id] = sanitizeFilters(value.filters?.[id]);
    sort[id] = oneOf(value.sort?.[id], SORT_IDS, null);
  }

  return { filters, sort };
}

function savedPrefs() {
  return readPref(PREFS_KEY, sanitizePrefs, null);
}

// What is written to localStorage: filter choices and sorts, never the
// search text.
export function prefsToStore(filters, sort) {
  const kept = {};

  for (const id of TAB_IDS) {
    const { query: _query, ...rest } = sanitizeFilters(filters?.[id]);
    kept[id] = rest;
  }

  return { filters: kept, sort: sanitizePrefs({ sort }, null)?.sort ?? {} };
}

function storePrefs(filters, sort) {
  writePref(PREFS_KEY, prefsToStore(filters, sort));
}

function initialState(prefs = null) {
  return {
    tab: "recommended",
    filters: prefs?.filters || { recommended: DEFAULT_FILTERS, other: DEFAULT_FILTERS, live: DEFAULT_FILTERS, skipped: DEFAULT_FILTERS },
    sort: prefs?.sort || { recommended: null, other: null, live: null, skipped: null },
    selected: { recommended: null, other: null, live: null, skipped: null },
    liveJobs: null,
    liveSearch: null,
    skippedJobs: null,
    lastRun: null,
    mobileView: "list",
    listScroll: 0,
    windowScroll: 0,
  };
}

let state = initialState(savedPrefs());

export function getDiscoveryState() {
  return state;
}

export function saveDiscoveryState(patch) {
  const changedPrefs = (patch.filters && patch.filters !== state.filters) || (patch.sort && patch.sort !== state.sort);
  state = { ...state, ...patch };

  if (changedPrefs) {
    storePrefs(state.filters, state.sort);
  }

  return state;
}

// For tests.
export function resetDiscoveryState() {
  state = initialState();
  return state;
}

// Discover Jobs state that outlives the page component: when the user
// opens another page (or the header's Refresh remounts this one) and
// comes back, the tab, search, filters, sort, selected job, last live
// results and scroll positions are as they left them.
//
// Kept in memory only (a reload starts fresh) - it never holds
// anything that is not already on screen.

import { DEFAULT_FILTERS } from "./discovery.js";

function initialState() {
  return {
    tab: "recommended",
    filters: { recommended: DEFAULT_FILTERS, live: DEFAULT_FILTERS, skipped: DEFAULT_FILTERS },
    sort: { recommended: null, live: null, skipped: null },
    selected: { recommended: null, live: null, skipped: null },
    liveJobs: null,
    liveSearch: null,
    skippedJobs: null,
    lastRun: null,
    mobileView: "list",
    listScroll: 0,
    windowScroll: 0,
  };
}

let state = initialState();

export function getDiscoveryState() {
  return state;
}

export function saveDiscoveryState(patch) {
  state = { ...state, ...patch };
  return state;
}

// For tests.
export function resetDiscoveryState() {
  state = initialState();
  return state;
}

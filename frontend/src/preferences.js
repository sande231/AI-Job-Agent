// How a job fits the candidate's job preferences (Profile page).
// The backend decides each status from the posting itself
// (services/job_preferences.py); "unknown" is never shown as a match.

export const FIT_FIELDS = [
  { key: "job_title", label: "Title" },
  { key: "location", label: "Location" },
  { key: "work_arrangement", label: "Remote / hybrid / onsite" },
  { key: "employment_type", label: "Internship / full-time" },
  { key: "industry", label: "Industry" },
];

export const FIT_STATUS_TEXT = {
  match: "Matches",
  conflict: "Conflicts",
  unknown: "Not confirmed",
};

// The preferences the candidate set, in a fixed order. [] when none
// are set (or the job has no fit information, e.g. an older backend).
export function fitItems(fit) {
  if (!fit || typeof fit !== "object") {
    return [];
  }

  return FIT_FIELDS.flatMap(({ key, label }) => {
    const entry = fit[key];
    const text = FIT_STATUS_TEXT[entry?.status];

    if (!text) {
      return []; // not_set or unexpected
    }

    return [{ key, label, status: entry.status, text, detail: entry.detail || "" }];
  });
}

// Counts for the one-line summary, plus the names of any conflicts
// (always shown, even when the details are closed).
export function fitSummary(items) {
  const count = (status) => items.filter((item) => item.status === status).length;

  return {
    match: count("match"),
    conflict: count("conflict"),
    unknown: count("unknown"),
    conflictLabels: items.filter((item) => item.status === "conflict").map((item) => item.label),
  };
}

function describeSearch(search) {
  return search.where ? `"${search.keyword}" in ${search.where}` : `"${search.keyword}"`;
}

// One sentence about what live discovery searched, for the status line.
export function planSummary(plan) {
  const searches = Array.isArray(plan?.searches) ? plan.searches : [];

  if (searches.length === 0) {
    return "";
  }

  const parts = [`Searched ${searches.map(describeSearch).join(", ")}.`];
  const left = plan.not_searched || {};
  const leftOut = [...(left.titles || []), ...(left.locations || [])];

  if (leftOut.length > 0) {
    parts.push(`Not searched this time (limit of ${searches.length} searches): ${leftOut.join(", ")}.`);
  }

  for (const note of plan.notes || []) {
    parts.push(note);
  }

  return parts.join(" ");
}

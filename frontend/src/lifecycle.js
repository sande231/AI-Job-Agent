// The application lifecycle as the frontend shows it.
// Mirrors backend/services/application_lifecycle.py.

export const STATUSES = [
  "Saved",
  "Preparing",
  "Applied",
  "Assessment",
  "Interview",
  "Offer",
  "Rejected",
  "Withdrawn",
];

export const NOT_SUBMITTED = ["Saved", "Preparing"];

const SUBMITTED = ["Applied", "Assessment", "Interview", "Offer", "Rejected"];

// True when the user really applied (Withdrawn counts only with a date).
export function isSubmitted(application) {
  const status = application?.status;

  if (SUBMITTED.includes(status)) {
    return true;
  }

  return status === "Withdrawn" && Boolean(application?.date_applied);
}

export function canMarkAsApplied(application) {
  return NOT_SUBMITTED.includes(application?.status);
}

// Statuses offered in the dropdown. A job that has not been applied to
// can only move between Saved / Preparing / Withdrawn - "Applied" is the
// separate "Mark as Applied" action, which records the date.
export function statusOptions(application) {
  const current = application?.status;
  const options = canMarkAsApplied(application)
    ? ["Saved", "Preparing", "Withdrawn"]
    : [...STATUSES];

  // Keep an unknown, older status visible instead of hiding it.
  if (current && !options.includes(current)) {
    return [current, ...options];
  }

  return options;
}

// CSS class for a status badge, e.g. "status preparing".
export function statusClass(status) {
  const name = String(status || "unknown")
    .toLowerCase()
    .replace(/[^a-z]/g, "");

  return `status ${name || "unknown"}`;
}

export function countByStatus(applications) {
  const counts = { All: applications.length };

  for (const status of STATUSES) {
    counts[status] = 0;
  }

  for (const application of applications) {
    counts[application.status] = (counts[application.status] || 0) + 1;
  }

  return counts;
}

export function filterApplications(applications, filter) {
  if (!filter || filter === "All") {
    return applications;
  }

  return applications.filter((application) => application.status === filter);
}

// Today's date as YYYY-MM-DD in the user's local time zone.
export function todayIso(now = new Date()) {
  const month = String(now.getMonth() + 1).padStart(2, "0");
  const day = String(now.getDate()).padStart(2, "0");

  return `${now.getFullYear()}-${month}-${day}`;
}

// "42.9%" or "—" when nothing has been submitted yet.
export function formatResponseRate(rate) {
  return typeof rate === "number" ? `${rate}%` : "—";
}

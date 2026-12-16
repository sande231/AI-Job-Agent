// Dashboard data: loading and the numbers shown. Everything here comes
// from the backend's real data - no invented trends, growth percentages
// or sample analytics. When data is missing, the result says so and the
// page shows an honest empty state.

import { apiRequest, getErrorMessage, isHttpStatus } from "./api.js";
import { STATUSES, formatResponseRate } from "./lifecycle.js";
import { fetchEmptyCompleteness } from "./profile.js";
import { countLabel } from "./text.js";
import { firstName } from "./ui.js";

/**
 * Loads the three read-only sources the dashboard uses (no AI, no paid
 * calls). Only /dashboard is required; the others fail on their own.
 */
export async function loadDashboardData() {
  const [dashboard, applications, profile] = await Promise.allSettled([
    apiRequest("/dashboard"),
    apiRequest("/applications"),
    apiRequest("/profile"),
  ]);

  const failed = (result) => (result.status === "rejected" ? getErrorMessage(result.reason) : "");
  const profileMissing = profile.status === "rejected" && isHttpStatus(profile.reason, 404);
  // No profile yet: the same criteria as the Profile page (0 of 11).
  const emptyCompleteness = profileMissing ? await fetchEmptyCompleteness(apiRequest) : null;

  return {
    loading: false,
    dashboard: dashboard.status === "fulfilled" ? dashboard.value : null,
    error: failed(dashboard),
    applications:
      applications.status === "fulfilled" && Array.isArray(applications.value?.applications)
        ? applications.value.applications
        : null,
    applicationsError: failed(applications),
    profile: profile.status === "fulfilled" ? profile.value : null,
    // 404 = no resume uploaded yet (not an error).
    profileMissing,
    emptyCompleteness,
    profileError:
      profile.status === "rejected" && !isHttpStatus(profile.reason, 404) ? failed(profile) : "",
  };
}

export function greeting(profileName) {
  const name = firstName(profileName);

  return {
    title: name ? `Welcome back, ${name}` : "Welcome back",
    subtitle: "Here's what's happening with your job search.",
  };
}

const count = (value) => (Number.isFinite(value) ? value : 0);

/** The four headline numbers, each with a short, factual explanation. */
export function primaryMetrics(stats = {}, upcomingCount = 0) {
  const submitted = count(stats.applications_submitted);
  const awaiting = count(stats.awaiting_response);
  const saved = count(stats.not_yet_applied);
  const preparing = count(stats.preparing);
  const interviews = count(stats.interviews);
  const upcoming = count(upcomingCount);

  return [
    {
      key: "submitted",
      label: "Applications Submitted",
      value: submitted,
      hint: submitted === 0 ? "None submitted yet" : `${awaiting} awaiting a response`,
      page: "applications",
      link: "submitted",
      tone: "primary",
    },
    {
      key: "saved",
      label: "Saved Jobs",
      value: saved,
      hint: saved === 0 ? "Nothing saved yet" : preparing > 0 ? `${preparing} being prepared` : "Not applied yet",
      page: "applications",
      link: "not-applied",
      tone: "neutral",
    },
    {
      key: "interviews",
      label: "Interviews",
      value: interviews,
      hint: upcoming > 0 ? `${upcoming} upcoming` : "None upcoming",
      page: "interviews",
      tone: "ai",
    },
    {
      key: "response",
      label: "Response Rate",
      value: formatResponseRate(stats.response_rate),
      hint: submitted > 0 ? `Of ${countLabel(submitted, "submitted application")}` : "Shown once you apply",
      page: "applications",
      link: "submitted",
      tone: "success",
    },
  ];
}

/** Assessments, offers, rejections and withdrawals (secondary summary). */
export function outcomeSummary(stats = {}) {
  return [
    { key: "assessments", label: "Assessments", value: count(stats.assessments) },
    { key: "offers", label: "Offers", value: count(stats.offers) },
    { key: "rejections", label: "Rejections", value: count(stats.rejections) },
    { key: "withdrawn", label: "Withdrawn", value: count(stats.withdrawn) },
  ];
}

/** Every lifecycle status in order, with its count (zeros included). */
export function statusDistribution(byStatus = {}) {
  const rows = STATUSES.map((status) => ({ status, count: count(byStatus?.[status]) }));

  return { rows, total: rows.reduce((sum, row) => sum + row.count, 0) };
}

const MONTH_LABELS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const MAX_MONTHS = 12;

function appliedMonth(value) {
  const match = typeof value === "string" && value.trim().match(/^(\d{4})-(\d{2})-(\d{2})/);

  if (!match) {
    return null;
  }

  const year = Number(match[1]);
  const month = Number(match[2]);
  const day = Number(match[3]);
  const date = new Date(year, month - 1, day);

  if (date.getFullYear() !== year || date.getMonth() !== month - 1 || date.getDate() !== day) {
    return null;
  }

  return year * 12 + (month - 1);
}

/**
 * Applications marked as applied, per month, from each application's real
 * applied date. Months without applications are shown as 0 between the
 * first applied date and the current month (at most the last 12 months).
 * Applications without an applied date (Saved / Preparing, or older rows)
 * are counted in `undated`, not guessed.
 */
export function applicationActivity(applications, today = new Date()) {
  const list = Array.isArray(applications) ? applications : [];
  const totals = new Map();
  let undated = 0;

  for (const application of list) {
    const month = appliedMonth(application?.date_applied);

    if (month === null) {
      undated += 1;
      continue;
    }

    totals.set(month, (totals.get(month) || 0) + 1);
  }

  const dated = list.length - undated;

  if (dated === 0) {
    return { months: [], dated, undated, outsideRange: 0 };
  }

  const keys = [...totals.keys()];
  const current = today.getFullYear() * 12 + today.getMonth();
  const last = Math.max(current, ...keys);
  const first = Math.max(Math.min(...keys), last - (MAX_MONTHS - 1));
  const months = [];

  for (let month = first; month <= last; month += 1) {
    const year = Math.floor(month / 12);
    const index = month % 12;

    months.push({
      key: `${year}-${String(index + 1).padStart(2, "0")}`,
      label: MONTH_LABELS[index],
      fullLabel: `${MONTH_LABELS[index]} ${year}`,
      count: totals.get(month) || 0,
    });
  }

  const shown = months.reduce((sum, month) => sum + month.count, 0);

  return { months, dated, undated, outsideRange: dated - shown };
}

/** "2026-10-15" -> "Oct 15, 2026"; other text is shown as stored. */
export function formatAppliedDate(value, locale = undefined) {
  const month = appliedMonth(value);

  if (month === null) {
    return value ? String(value) : "—";
  }

  const [year, monthNumber, day] = value.trim().slice(0, 10).split("-").map(Number);

  return new Date(year, monthNumber - 1, day).toLocaleDateString(locale, {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}

/** Profile completeness from GET /profile, or null without a profile. */
export function profileCompleteness(profile) {
  const completeness = profile?.completeness;

  if (!completeness || !Number.isFinite(completeness.percent)) {
    return null;
  }

  return {
    percent: Math.max(0, Math.min(100, Math.round(completeness.percent))),
    completed: count(completeness.completed),
    total: count(completeness.total),
    missing: Array.isArray(completeness.missing) ? completeness.missing : [],
  };
}

// Phase 4B: duplicate postings - one card per opportunity, its sources,
// possible duplicates and the person's decisions. Display helpers only:
// every decision is made on the server (no AI), and nothing here changes
// a match, a rank or an application.

import { countLabel } from "./text.js";

function count(value) {
  return typeof value === "number" && Number.isFinite(value) && value > 0 ? Math.floor(value) : 0;
}

export function duplicateInfo(raw) {
  const info = raw?.duplicates;
  if (!info || typeof info !== "object") {
    return { opportunityId: raw?.id ?? null, representative: true, sources: 1, possible: 0, groupedByYou: false };
  }
  return {
    opportunityId: info.opportunity_id ?? raw?.id ?? null,
    representative: info.representative !== false,
    sources: Math.max(1, count(info.sources)),
    possible: count(info.possible_duplicates),
    groupedByYou: info.grouped_by_you === true,
  };
}

// The saved jobs shown as cards: one per opportunity (its representative
// posting). The other sources stay saved and are listed in the details.
export function oneCardPerOpportunity(jobs) {
  return (Array.isArray(jobs) ? jobs : []).filter((job) => duplicateInfo(job).representative);
}

export function sourcesText(sources) {
  return sources > 1 ? `Available through ${sources} sources` : "";
}

export function possibleText(possible) {
  if (possible <= 0) return "";
  return `May be the same job as ${countLabel(possible, "other saved posting", "other saved postings")}`;
}

// How many cards have possible duplicates to review (each pair once).
export function reviewCount(summary) {
  return count(summary?.opportunities_to_review);
}

export const SOURCE_TYPE_NOTE = {
  "Employer's job system": "The employer's own listing",
  "Job board": "Listed by a job board",
  "Public job board": "Listed on a public job board",
  "Sample data": "Sample data - not a live posting",
  "Added by you": "Added by you",
};

// posted: false when the source's dates are shown on their own line
// (Phase 4C: the stated date, never shifted by the reader's time zone).
export function sourceFacts(entry, { posted = true } = {}) {
  const facts = [];
  if (entry?.source_type) facts.push(entry.source_type);
  if (entry?.location) facts.push(entry.location);
  if (posted && entry?.posted_at) {
    const date = new Date(entry.posted_at);
    if (!Number.isNaN(date.getTime())) {
      facts.push(`Posted ${date.toLocaleDateString("en-US", { year: "numeric", month: "short", day: "numeric" })}`);
    }
  }
  if (entry?.description_partial) facts.push("Short excerpt only");
  if (entry?.requisition_id) facts.push(`Requisition ${entry.requisition_id}`);
  return facts;
}

// Only http(s) links are offered (opened by the person, never fetched).
export function safeLink(value) {
  if (typeof value !== "string") return null;
  try {
    const url = new URL(value);
    return url.protocol === "https:" || url.protocol === "http:" ? url.href : null;
  } catch {
    return null;
  }
}

// What a decision does, asked before it is made.
export function confirmation(kind, { sources = 2, title = "" } = {}) {
  const job = title ? `“${title}”` : "these postings";
  switch (kind) {
    case "group":
      return {
        title: "Group as one job?",
        message: `${job} will be shown as one job with all of their sources. Every posting stays saved, with its own match and application. You can undo this.`,
        confirm: "Group selected jobs",
      };
    case "different":
      return {
        title: "Mark as different jobs?",
        message: "These postings will be kept apart and not suggested as duplicates again. Nothing is deleted. You can undo this.",
        confirm: "These are different jobs",
      };
    case "separate":
      return {
        title: "Separate this posting?",
        message: `This posting will be shown as its own job, apart from the other ${countLabel(sources - 1, "source")}. Nothing is deleted. You can undo this.`,
        confirm: "Separate posting",
      };
    case "representative":
      return {
        title: "Show this posting for the job?",
        message: "Its title, details and match will be shown on the job's card. The other sources stay listed. You can undo this.",
        confirm: "Show this posting",
      };
    default:
      return { title: "Confirm", message: "", confirm: "Confirm" };
  }
}

export const DONE_TEXT = {
  group: "Grouped as one job.",
  different: "Marked as different jobs.",
  separate: "Posting separated.",
  representative: "This posting is now shown for the job.",
};

// The Find & Save run summary (Phase 4B correction A): a short line and
// details to expand.
export function runSummaryText(run) {
  if (!run || typeof run !== "object") return null;
  const searches = run.searches || {};
  const postings = run.postings || {};
  const n = (value) => count(value);
  const headline = [
    `${n(searches.finished)} of ${countLabel(n(searches.planned), "search", "searches")} finished`,
    `${countLabel(n(postings.new_jobs), "new job")} saved`,
    n(postings.sources_of_saved_jobs) + n(postings.sources_found_together) > 0 &&
      `${countLabel(n(postings.sources_of_saved_jobs) + n(postings.sources_found_together), "more source")} of the same jobs`,
    n(postings.already_saved) > 0 && `${n(postings.already_saved)} already saved`,
  ]
    .filter(Boolean)
    .join(" · ");
  const rows = [
    ["Searches planned", n(searches.planned)],
    ["Searches finished", n(searches.finished)],
    ["Searches that failed", n(searches.failed)],
    ["Searches not tried", n(searches.not_tried)],
    ["Postings received", n(postings.received)],
    ["Could not be used", n(postings.unusable)],
    ["Repeated within this search", n(postings.repeated_in_search)],
    ["Without a usable link", n(postings.without_link)],
    ["Already saved", n(postings.already_saved)],
    ["More sources of jobs already saved", n(postings.sources_of_saved_jobs)],
    ["Found through several sources in this search", n(postings.sources_found_together)],
    ["New jobs saved", n(postings.new_jobs)],
  ];
  return {
    headline,
    rows,
    partialMessage: typeof run.partial_message === "string" ? run.partial_message : "",
    // Phase 4D: new postings of a hidden source (saved, not shown).
    hiddenSaved: n(run.hidden?.saved_postings),
  };
}

// Phase 4D: what the Manage sources drawer says about each job source.
// Facts are counts with their units (rules 4d.1 on the server), never a
// score, a percentage or a ranking. A fact the app has no record of is
// "Not recorded", never zero. No link is ever visited, so link availability
// is "Not checked" (Phase 4D.1; never "working" or "broken"). Nothing here
// calls the server.

import { countLabel } from "./text.js";
import { formatTimestamp } from "./materials.js";

export const RULES_VERSION = "4d.1";

const count = (value) => (typeof value === "number" && Number.isFinite(value) && value >= 0 ? value : null);

// "3 postings", or "Not recorded" for an unknown count.
export function amount(value, one, many) {
  const n = count(value);
  return n === null ? NOT_RECORDED : countLabel(n, one, many);
}

export const NOT_RECORDED = "Not recorded";
export const NOT_CHECKED = "Not checked";

// An instant from the server, in the reader's zone; unknown stays unknown.
export function when(value) {
  return typeof value === "string" && value ? formatTimestamp(value) || NOT_RECORDED : NOT_RECORDED;
}

const FAILURE_TEXT = {
  rate_limited: "the source asked this app to wait",
  timeout: "the source took too long to answer",
  unavailable: "the source could not be reached",
  not_configured: "the source is not set up on this server",
  auth_failed: "the source did not accept this server's key",
  invalid_response: "the source sent an answer this app could not read",
  request_rejected: "the source rejected the search",
  cancelled: "the search was stopped",
  out_of_time: "the run ran out of time before this search",
};

export function failureText(failure) {
  if (!failure || typeof failure !== "object" || !failure.at) return "None recorded";
  const kind = FAILURE_TEXT[failure.kind] || (failure.kind ? "the search did not finish" : "outcome not recorded (older search)");
  return `${when(failure.at)} - ${kind}`;
}

// The sections of a source's facts. Each row: [label, fact path, unit
// (one, many), evidence fact or null, explanation].
export const SECTIONS = [
  {
    id: "postings",
    title: "Saved postings",
    rows: [
      ["Saved postings", "postings.saved", ["posting", "postings"], null, "Each posting this app saved from the source, counted once however often it was found again."],
      ["Jobs", "postings.opportunities", ["job", "jobs"], null, "Postings grouped as the same job count as one job."],
      ["Jobs also listed by another source", "postings.shared_opportunities", ["job", "jobs"], null, "Of those jobs, how many another source also lists."],
      ["Full description", "postings.description.complete", ["posting", "postings"], null, "The source sent a description that was not cut short."],
      ["Short excerpt only", "postings.description.partial", ["posting", "postings"], "description.partial", "The source sent only part of the description, or it was cut to this app's size limit. The source's limit, not the employer's."],
      ["No description", "postings.description.missing", ["posting", "postings"], "description.missing", "The source sent no description."],
    ],
  },
  {
    id: "links",
    title: "Links",
    rows: [
      // Phase 4D.1: "complete", never "valid" or "working": the link is not checked.
      ["Complete web address", "postings.links.valid", ["posting", "postings"], "links.not_checked", "A complete http or https address. Whether it still works is not checked: this app does not automatically visit job links."],
      ["No link", "postings.links.missing", ["posting", "postings"], "links.missing", "No link to the posting or an application was saved (for example, a job you added without one)."],
      ["Not a complete web address", "postings.links.invalid", ["posting", "postings"], "links.invalid", "The link is not a complete http or https address."],
      ["Not offered as a link", "postings.links.unsafe", ["posting", "postings"], "links.unsafe", "The link is not a web address (such as \"javascript:\") or contains a user name or password, so it is never shown as a link."],
      ["Application link from the source", "postings.links.application_link", ["posting", "postings"], null, "The source gave a separate link for applying."],
    ],
    // Phase 4D.1: was "Confirmed broken: none.", which could be read as "every link works".
    availability: "Not checked",
    note: "This app does not automatically visit job links, so it cannot say whether any link still works. Open a link to check it yourself.",
  },
  {
    id: "repeats",
    title: "Duplicates and reposts",
    rows: [
      ["Same job saved again from this source", "postings.duplicates.same_source", ["posting", "postings"], "duplicates.same_source", "Grouped with another posting of this source for the same job."],
      ["Same job also from another source", "postings.duplicates.other_sources", ["posting", "postings"], "duplicates.other_sources", "The same job is saved from another source too."],
      ["Possible duplicates to review", "postings.duplicates.possible", ["posting", "postings"], "duplicates.possible", "May be the same job as another saved posting; not grouped until you decide."],
      ["Posted again with a later date", "postings.reposts.confirmed", ["posting", "postings"], "reposts.confirmed", "Grouped with an earlier posting of this source for the same job, which states an earlier date."],
      ["Date may have changed", "postings.reposts.possible", ["posting", "postings"], "reposts.possible", "The stated date moved later, or this app found the posting before the date it now states. Not proof of a repost."],
    ],
  },
  {
    id: "warnings",
    title: "Posting warnings",
    rows: [
      ["Postings with a warning", "postings.warnings.postings", ["posting", "postings"], "warnings.postings", "Postings with at least one of the warnings below. A warning is about the posting's text, not a judgement of the employer or the source."],
      ["Instructions aimed at AI tools", "postings.warnings.instructions_to_ai", ["posting", "postings"], "warnings.instructions_to_ai", "The text contains a sentence that tries to instruct an AI tool. It is never followed."],
      ["Too little information to compare", "postings.warnings.too_little_information", ["posting", "postings"], "warnings.too_little_information", "Too little about the job itself to compare it with your profile."],
    ],
  },
  {
    id: "age",
    title: "Posting dates and availability",
    rows: [
      ["Posted in the last 30 days", "postings.age.recent", ["posting", "postings"], null, "By the date the source states (UTC calendar days)."],
      ["Posted over 30 days ago", "postings.age.older", ["posting", "postings"], "age.older", "By the date the source states."],
      ["No posting date stated", "postings.age.not_stated", ["posting", "postings"], "age.not_stated", "The source did not state when the job was posted. The date this app found it is never used instead."],
      ["Recently seen in a search", "postings.availability.recently_observed", ["posting", "postings"], null, "Seen in one of this app's searches in the last 14 days."],
      ["Possibly closed", "postings.availability.possibly_closed", ["posting", "postings"], "availability.possibly_closed", "Missing from complete searches that would have found it. Not proof that it closed."],
      ["Closed (the source says so)", "postings.availability.closed", ["posting", "postings"], "availability.closed", "A closing date that has passed, or a closed status, stated by the source."],
      ["Closed here, still listed elsewhere", "postings.availability.conflicting", ["posting", "postings"], "availability.conflicting", "This source says closed; another source still lists the same job."],
      ["Availability unknown", "postings.availability.unknown", ["posting", "postings"], null, "Not seen in a recent search, and nothing says it closed."],
    ],
  },
];

export const SEARCH_ROWS = [
  ["Find & Save runs that searched this source", "searches.runs.recorded", ["run", "runs"], "Each time you used Find & Save, counted once for this source."],
  ["Completed", "searches.runs.complete", ["run", "runs"], "Every planned search of this source finished."],
  ["Partly completed", "searches.runs.partial", ["run", "runs"], "Some searches finished and some did not."],
  ["Failed", "searches.runs.failed", ["run", "runs"], "No search of this source finished."],
  ["Asked to wait", "searches.runs.rate_limited", ["run", "runs"], "The source asked this app to wait before searching again. This app does not retry by itself."],
  ["Outcome not recorded", "searches.runs.outcome_not_recorded", ["run", "runs"], "Runs from before this version, known only from their search records."],
  ["Searches planned", "searches.searches.planned", ["search", "searches"], "One search per keyword and place in your preferences."],
  ["Searches finished", "searches.searches.complete", ["search", "searches"], null],
  ["Searches failed", "searches.searches.failed", ["search", "searches"], null],
  ["Searches not tried", "searches.searches.not_tried", ["search", "searches"], "Not tried because the source asked to wait or an earlier search failed."],
  ["Requests sent", "searches.requests.sent", ["request", "requests"], "Requests this app sent to the source. Not recorded for runs before this version."],
  ["Results received", "searches.results.received", ["result", "results"], "Results the source sent, before duplicates and unusable results were set aside. A result found again is counted again here, never as a new posting."],
  ["Results that could not be used", "searches.results.unusable", ["result", "results"], "For example, a result without a title. The source's data, not the employer's."],
  ["Results without a usable link", "searches.results.without_link", ["result", "results"], "Results not saved because they had no safe link."],
];

export function factAt(source, path) {
  return path.split(".").reduce((value, key) => (value && typeof value === "object" ? value[key] : undefined), source);
}

// The source's one-line summary in the list.
export function sourceSummary(source) {
  const postings = source?.postings || {};
  const parts = [amount(postings.saved, "saved posting", "saved postings")];
  if (count(postings.opportunities) !== null && postings.opportunities !== postings.saved) {
    parts.push(amount(postings.opportunities, "job", "jobs"));
  }
  if (source?.sample) parts.push("never searched (sample data)");
  else if (source?.searches) {
    const last = source.searches.last_successful_search;
    parts.push(last ? `last successful search ${when(last)}` : "no successful search recorded");
  }
  return parts.join(" · ");
}

// What hiding a source does, said before the person decides.
export function hideEffectText(source) {
  const effect = source?.hide_effect || {};
  const name = source?.name || "this source";
  const lines = [
    `${amount(effect.postings, "saved posting", "saved postings")} from ${name} will no longer be shown in Discover Jobs, on the Dashboard or in job trends.`,
  ];
  if (count(effect.jobs_still_shown_through_another_source) > 0) {
    lines.push(
      `${countLabel(effect.jobs_still_shown_through_another_source, "job stays", "jobs stay")} shown through another source.`,
    );
  }
  if (count(effect.jobs_left_out) > 0) {
    lines.push(`${countLabel(effect.jobs_left_out, "job is", "jobs are")} listed only by ${name} and will not be shown.`);
  }
  if (count(effect.applications_kept) > 0) {
    lines.push(`${countLabel(effect.applications_kept, "application stays", "applications stay")} in Applications, unchanged.`);
  }
  lines.push("Nothing is deleted, and Find & Save still searches it. You can show it again at any time.");
  return lines.join(" ");
}

export function sourceTypeText(source) {
  return source?.type_label || "Source type not recorded";
}

// The list's note about hidden sources (from the list's "visibility").
export function hiddenNote(visibility) {
  const hidden = count(visibility?.hidden_postings);
  if (!hidden) return "";
  return `${countLabel(hidden, "saved posting from a hidden source is", "saved postings from hidden sources are")} not shown - kept, not deleted.`;
}

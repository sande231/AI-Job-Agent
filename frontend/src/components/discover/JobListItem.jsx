import { AlertTriangle, CalendarClock, Copy, EyeOff, Filter, History, Info, Layers } from "lucide-react";

import { cardFreshness, isSavedTab, stateCategory } from "../../discovery";
import { FRESHNESS_CHIPS, postedPhrase } from "../../freshness";
import { possibleText, sourcesText } from "../../duplicates";
import { EXPERIENCE_CONFIRM_TEXT, excludedText, filteredText, matchSummaryText } from "../../localMatch";
import StatusBadge from "../ui/StatusBadge";
import CompanyMark from "./CompanyMark";

const SKIP_LABELS = {
  duplicate: "Already discovered",
  preferences: "Preference conflict",
  "no-description": "No description",
  "ai-failed": "AI analysis failed",
  "low-score": "Below review threshold",
  other: "Skipped",
};

// One compact row of the job list. The whole row is a button; the
// selected row is marked with aria-current. With a local match (Phase
// 3E) the row shows its label and what is matched; an AI score is not
// shown here (it is in the details, under "AI analysis").
//
// Phase 3F (visual review item 9): one label, then plain text - title,
// company, location, arrangement, type, posting age, required coverage,
// the one conflict that matters most and up to three technologies. No
// status badge beside a local label (the two used to disagree). A long
// title wraps to two lines and stays whole in the tooltip and to screen
// readers.
function JobListItem({ job, selected, onSelect, onKeyDown, now }) {
  const category = stateCategory(job.state, job.score);
  // Phase 4C: the age is the source's posting date ("Posted ..."), never the
  // date this app found it. An older posting shows its date and one chip;
  // a card shows a chip only for older, may-be-closed or closed jobs.
  const fresh = cardFreshness(job);
  const chip = fresh && !job.sample ? FRESHNESS_CHIPS[fresh.state] : null;
  // Phase 4C.1: the same posting date as the chip and the filters (for
  // several sources, the earliest any source states, naming that source),
  // counted in the calendar the date is shown in; the date alone when the
  // count would contradict the UTC rule behind the chip.
  // The source is named on the (unclamped) sources line, so the two-line
  // facts line never cuts it off.
  const named = Boolean(job.posting?.otherSource && job.posting.source && job.sources > 1);
  const age = postedPhrase(job.posting, now, { source: !named });
  const facts = [job.location || "Location not provided", ...job.extraArrangements, job.employment, age].filter(Boolean);
  const match = job.match;
  // Phase 3G: a local match shows the skills of yours that matched
  // ("Matched: Python · Flask"); with none, the posting's skills are
  // labelled as the posting's, never shown as if they were yours.
  const matched = match ? match.matchedSkills.slice(0, 3) : [];
  const tags = (match ? (matched.length ? matched : match.skills) : job.matchingSkills).slice(0, 3);
  const tagLabel = match ? (matched.length ? "Matched:" : "Posting asks for:") : "";
  const coverage = match ? [match.coverageText, match.reviewText].filter(Boolean).join(" · ") : "";
  // One conflict line: a strict filter or an excluded keyword first, then
  // flexible preference conflicts.
  const filtered = match?.filtered ? filteredText(match) : "";
  const showStatus = !match && job.status && isSavedTab(job.tab);

  return (
    <li className="job-row-item">
      <button
        type="button"
        className={`job-row${selected ? " is-selected" : ""}`}
        aria-current={selected ? "true" : undefined}
        onClick={() => onSelect(job)}
        onKeyDown={onKeyDown}
        data-job-key={job.key}
        title={`${job.title || "Untitled position"} - ${job.company || "Company not provided"}`}
      >
        <CompanyMark company={job.company} />
        <span className="job-row-main">
          <span className="job-row-title">{job.title || "Untitled position"}</span>
          <span className="job-row-company">{job.company || "Company not provided"}</span>
          <span className="job-row-facts">{facts.join(" · ")}</span>
          {chip && (
            <span className={`job-row-freshness tone-${chip.tone}`}>
              <CalendarClock size={13} aria-hidden="true" /> {chip.label}
            </span>
          )}
          {job.sources > 1 && (
            <span className="job-row-sources">
              <Layers size={13} aria-hidden="true" /> {sourcesText(job.sources)}
              {named ? ` · earliest date from ${job.posting.source}` : ""}
            </span>
          )}
          {job.possibleDuplicates > 0 && (
            <span className="job-row-possible">
              <Copy size={13} aria-hidden="true" /> {possibleText(job.possibleDuplicates)}
            </span>
          )}

          {job.sample && (
            <span className="job-row-reason job-row-sample">
              <Info size={13} aria-hidden="true" /> Sample job - not a live posting
            </span>
          )}
          {job.tab === "skipped" && (
            <span className="job-row-reason">{SKIP_LABELS[job.reasonKind] || SKIP_LABELS.other}</span>
          )}
          {!match && job.outdated && (
            <span className="job-row-reason">
              <History size={13} aria-hidden="true" /> Outdated analysis
            </span>
          )}
          {coverage && <span className="job-row-coverage">{coverage}</span>}
          {match?.experienceNeedsConfirmation && !filtered && !match.excluded && (
            <span className="job-row-confirm">
              <Info size={13} aria-hidden="true" /> {EXPERIENCE_CONFIRM_TEXT}
            </span>
          )}
          {filtered ? (
            <span className="job-row-conflict is-excluded">
              <Filter size={13} aria-hidden="true" />
              {filtered}
            </span>
          ) : match?.excluded ? (
            <span className="job-row-conflict is-excluded">
              <EyeOff size={13} aria-hidden="true" />
              {excludedText(match)}
            </span>
          ) : (
            job.conflicts.length > 0 && (
              <span className="job-row-conflict">
                <AlertTriangle size={13} aria-hidden="true" />
                Conflicts: {job.conflicts.join(", ")}
              </span>
            )
          )}
        </span>

        <span className="job-row-side">
          {match ? (
            <span className={`match-label-pill tone-${match.tone}`} title={matchSummaryText(match)}>
              {match.labelText}
            </span>
          ) : job.score !== null ? (
            <span className={`match-pill tone-${category.tone}`} title={category.label}>
              {job.score}%<span className="sr-only"> match, {category.label}</span>
            </span>
          ) : (
            job.tab !== "live" && <span className="match-pill is-empty">{category.label}</span>
          )}
        </span>

        {(tags.length > 0 || showStatus) && (
          <span className="job-row-foot">
            {showStatus && <StatusBadge status={job.status} className="job-row-status" />}
            {tags.length > 0 && (
              <span className="job-row-tech">
                {tagLabel ? <span className="job-row-tech-label">{tagLabel} </span> : <span className="sr-only">Technologies: </span>}
                {tags.join(" · ")}
              </span>
            )}
          </span>
        )}
      </button>
    </li>
  );
}

export default JobListItem;

import { ChevronRight, History, Search } from "lucide-react";

import { localMatchOf } from "../../localMatch";
import Button from "../ui/Button";
import EmptyState from "../ui/EmptyState";
import StatusBadge from "../ui/StatusBadge";

// The best matches among saved jobs (from /dashboard). Phase 3E: the
// backend picks them by the local match, in the same order as Discover
// Jobs ("Best match"), and each shows its label and what is matched. An
// older response without local matches shows the saved AI score as
// before. "View" opens the job - nothing is analyzed or paid for here.
function TopJobs({ jobs, onViewJob, onDiscover }) {
  const list = Array.isArray(jobs) ? jobs : [];

  if (list.length === 0) {
    return (
      <EmptyState
        compact
        icon={Search}
        title="No recommended jobs yet"
        description="Find jobs to see the best matches for your profile here. Matching runs on this server - no AI."
        action={
          <Button variant="secondary" size="sm" onClick={onDiscover}>
            Discover jobs
          </Button>
        }
      />
    );
  }

  return (
    <ul className="item-list">
      {list.slice(0, 5).map((job) => {
        const match = localMatchOf(job);

        if (match) {
          return (
            <li key={job.id}>
              <button
                type="button"
                className="item-row"
                onClick={() => onViewJob(job)}
                aria-label={`View job: ${job.title} at ${job.company}. ${match.labelText}. ${match.coverageText}`}
              >
                <span className={`match-label-pill tone-${match.tone}`}>{match.labelText}</span>
                <span className="item-main">
                  <span className="item-title">{job.title}</span>
                  <span className="item-meta">
                    {job.company}
                    {job.location ? ` · ${job.location}` : ""}
                  </span>
                  {match.coverageText && <span className="item-note is-plain">{match.coverageText}</span>}
                </span>
                <StatusBadge status={job.status} className="item-badge" />
                <ChevronRight className="item-chevron" size={16} aria-hidden="true" />
              </button>
            </li>
          );
        }

        return (
        <li key={job.id}>
          <button
            type="button"
            className="item-row"
            onClick={() => onViewJob(job)}
            aria-label={`View analysis: ${job.title} at ${job.company}`}
          >
            <span className={`score-pill${job.match_score === null || job.match_score === undefined ? " is-empty" : ""}`}>
              {job.match_score ?? "—"}
              {job.match_score !== null && job.match_score !== undefined && <span className="score-pill-unit">%</span>}
            </span>
            <span className="item-main">
              <span className="item-title">{job.title}</span>
              <span className="item-meta">
                {job.company}
                {job.location ? ` · ${job.location}` : ""}
                {job.match_label ? ` · ${job.match_label}` : ""}
              </span>
              {job.analysis_outdated === true && (
                <span className="item-note">
                  <History size={12} aria-hidden="true" /> Outdated analysis - reanalyze in Discover Jobs
                </span>
              )}
            </span>
            <StatusBadge status={job.status} className="item-badge" />
            <ChevronRight className="item-chevron" size={16} aria-hidden="true" />
          </button>
        </li>
        );
      })}
    </ul>
  );
}

export default TopJobs;

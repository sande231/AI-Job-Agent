import { ChevronRight, History, Search } from "lucide-react";

import Button from "../ui/Button";
import EmptyState from "../ui/EmptyState";
import StatusBadge from "../ui/StatusBadge";

// Highest-scored discovered jobs (from /dashboard). "View" opens the saved
// analysis - nothing is analyzed or paid for here. The backend ranks
// current analyses first; an outdated one is marked, with its label from
// the same score policy as Discover Jobs (match_label).
function TopJobs({ jobs, onViewJob, onDiscover }) {
  const list = Array.isArray(jobs) ? jobs : [];

  if (list.length === 0) {
    return (
      <EmptyState
        compact
        icon={Search}
        title="No recommended jobs yet"
        description="Discover jobs to see the best matches for your profile here."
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
      {list.slice(0, 5).map((job) => (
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
      ))}
    </ul>
  );
}

export default TopJobs;

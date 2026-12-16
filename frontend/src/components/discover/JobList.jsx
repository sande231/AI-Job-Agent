import { forwardRef } from "react";

import JobListItem from "./JobListItem";

// Up/Down/Home/End move between rows (and select them, like a list box).
function moveFocus(event) {
  const keys = { ArrowDown: 1, ArrowUp: -1, Home: "first", End: "last" };
  const step = keys[event.key];

  if (!step) {
    return;
  }

  const rows = [...event.currentTarget.closest(".job-list").querySelectorAll(".job-row")];
  const index = rows.indexOf(event.currentTarget);
  const next = step === "first" ? rows[0] : step === "last" ? rows[rows.length - 1] : rows[index + step];

  if (next) {
    event.preventDefault();
    next.focus();
    next.click();
  }
}

// The scrollable list of jobs for the current tab and filters.
const JobList = forwardRef(function JobList({ jobs, selectedKey, onSelect, label, now, onScroll }, ref) {
  return (
    <div className="job-list-scroll" ref={ref} onScroll={onScroll}>
      <ul className="job-list" aria-label={label}>
        {jobs.map((job) => (
          <JobListItem
            key={job.key}
            job={job}
            selected={job.key === selectedKey}
            onSelect={onSelect}
            onKeyDown={moveFocus}
            now={now}
          />
        ))}
      </ul>
    </div>
  );
});

export default JobList;

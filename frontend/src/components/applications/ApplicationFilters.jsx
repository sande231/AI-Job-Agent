import { useRef } from "react";
import { X } from "lucide-react";

import { DEADLINE_OPTIONS, DEFAULT_FILTERS, INTERVIEW_OPTIONS, MATCH_OPTIONS, statusFilterOptions } from "../../applications";
import { toggleValue } from "../../discovery";
import { countLabel } from "../../text";
import { useDialogFocus } from "../../useDialogFocus";
import Button from "../ui/Button";

function Choice({ name, options, value, onChange }) {
  return (
    <div className="filter-options is-stacked">
      {options.map((option) => (
        <label key={option.id} className={`filter-option${value === option.id ? " is-checked" : ""}`}>
          <input type="radio" name={name} checked={value === option.id} onChange={() => onChange(option.id)} />
          {option.label}
        </label>
      ))}
    </div>
  );
}

// The filter controls for applications. Missing data never matches a
// filter on that data (an application without a deadline is not "due
// soon"; one without a score is not "70%+").
export function ApplicationFilterFields({ filters, applications, onChange, reviewAvailable }) {
  const set = (patch) => onChange({ ...filters, ...patch });
  const statuses = statusFilterOptions(applications);

  return (
    <div className="job-filters">
      <fieldset className="filter-group">
        <legend>Status</legend>
        <div className="filter-options">
          {statuses.map((status) => (
            <label key={status} className={`filter-option${filters.statuses.includes(status) ? " is-checked" : ""}`}>
              <input
                type="checkbox"
                checked={filters.statuses.includes(status)}
                onChange={() => set({ statuses: toggleValue(filters.statuses, status), submitted: false })}
              />
              {status}
            </label>
          ))}
        </div>
        <label className={`filter-option is-wide${filters.submitted ? " is-checked" : ""}`}>
          <input type="checkbox" checked={filters.submitted} onChange={() => set({ submitted: !filters.submitted, statuses: [] })} />
          Submitted, any stage
        </label>
      </fieldset>

      <fieldset className="filter-group">
        <legend>AI match</legend>
        <select aria-label="Minimum AI match" value={filters.match} onChange={(event) => set({ match: event.target.value })}>
          {MATCH_OPTIONS.map((option) => (
            <option key={option.id} value={option.id}>
              {option.label}
            </option>
          ))}
        </select>
      </fieldset>

      <fieldset className="filter-group">
        <legend>Date applied</legend>
        <p className="filter-hint">Applications without a recorded date are left out.</p>
        <div className="filter-dates">
          <label>
            <span>From</span>
            <input type="date" value={filters.appliedFrom} max={filters.appliedTo || undefined} onChange={(event) => set({ appliedFrom: event.target.value })} />
          </label>
          <label>
            <span>To</span>
            <input type="date" value={filters.appliedTo} min={filters.appliedFrom || undefined} onChange={(event) => set({ appliedTo: event.target.value })} />
          </label>
        </div>
      </fieldset>

      <fieldset className="filter-group">
        <legend>Deadline</legend>
        <Choice name="app-filter-deadline" options={DEADLINE_OPTIONS} value={filters.deadline} onChange={(deadline) => set({ deadline })} />
      </fieldset>

      <fieldset className="filter-group">
        <legend>Interview</legend>
        <Choice name="app-filter-interview" options={INTERVIEW_OPTIONS} value={filters.interview} onChange={(interview) => set({ interview })} />
      </fieldset>

      <fieldset className="filter-group">
        <legend>Records to check</legend>
        <div className="filter-options is-stacked">
          <label className={`filter-option${filters.missingDate ? " is-checked" : ""}`}>
            <input type="checkbox" checked={filters.missingDate} onChange={() => set({ missingDate: !filters.missingDate })} />
            Submitted, but no applied date
          </label>
          <label className={`filter-option${filters.needsReview ? " is-checked" : ""}`}>
            <input type="checkbox" checked={filters.needsReview} disabled={!reviewAvailable} onChange={() => set({ needsReview: !filters.needsReview })} />
            Flagged by Review statuses
          </label>
        </div>
        {!reviewAvailable && <p className="filter-hint">The status check could not be loaded. Open Review statuses to try again.</p>}
      </fieldset>
    </div>
  );
}

// Filters in a modal panel: a side drawer on wide screens, a bottom
// sheet on phones. Changes apply at once; the button shows the result.
function ApplicationFilters({ open, onClose, filters, applications, onChange, shown, reviewAvailable }) {
  const panelRef = useRef(null);
  useDialogFocus(open, panelRef, onClose);

  if (!open) {
    return null;
  }

  return (
    <div className="filter-drawer-root">
      <div className="filter-drawer-backdrop" onClick={onClose} aria-hidden="true" />
      <div
        ref={panelRef}
        id="application-filters-dialog"
        className="filter-drawer"
        role="dialog"
        aria-modal="true"
        aria-labelledby="application-filters-title"
        tabIndex={-1}
      >
        <div className="filter-drawer-header">
          <h2 id="application-filters-title">Filters</h2>
          <Button variant="ghost" size="sm" iconOnly icon={X} onClick={onClose} data-autofocus>
            Close filters
          </Button>
        </div>
        <div className="filter-drawer-body">
          <ApplicationFilterFields filters={filters} applications={applications} onChange={onChange} reviewAvailable={reviewAvailable} />
        </div>
        <div className="filter-drawer-footer">
          <Button variant="ghost" onClick={() => onChange({ ...DEFAULT_FILTERS, query: filters.query })}>
            Clear filters
          </Button>
          <Button variant="primary" onClick={onClose}>
            Show {countLabel(shown, "application")}
          </Button>
        </div>
      </div>
    </div>
  );
}

export default ApplicationFilters;

import { useRef } from "react";
import { X } from "lucide-react";

import { toggleValue } from "../../discovery";
import { DEFAULT_FILTERS, INTERVIEW_TYPES, PREP_FILTERS, ROUND_STATES } from "../../interviews";
import { countLabel } from "../../text";
import { useDialogFocus } from "../../useDialogFocus";
import Button from "../ui/Button";

// Filters in a side drawer (bottom sheet on phones). Changes apply at once.
function InterviewFilters({ open, onClose, filters, onChange, shown }) {
  const panelRef = useRef(null);
  useDialogFocus(open, panelRef, onClose);
  if (!open) return null;
  const set = (patch) => onChange({ ...filters, ...patch });

  return (
    <div className="filter-drawer-root">
      <div className="filter-drawer-backdrop" onClick={onClose} aria-hidden="true" />
      <div ref={panelRef} id="interview-filters-dialog" className="filter-drawer" role="dialog" aria-modal="true" aria-labelledby="interview-filters-title" tabIndex={-1}>
        <div className="filter-drawer-header">
          <h2 id="interview-filters-title">Filters</h2>
          <Button variant="ghost" size="sm" iconOnly icon={X} onClick={onClose} data-autofocus>
            Close filters
          </Button>
        </div>
        <div className="filter-drawer-body">
          <div className="job-filters">
            <fieldset className="filter-group">
              <legend>Interview type</legend>
              <p className="filter-hint">Interviews saved without details have no type and are left out.</p>
              <div className="filter-options">
                {INTERVIEW_TYPES.map((type) => (
                  <label key={type.id} className={`filter-option${filters.types.includes(type.id) ? " is-checked" : ""}`}>
                    <input type="checkbox" checked={filters.types.includes(type.id)} onChange={() => set({ types: toggleValue(filters.types, type.id) })} />
                    {type.label}
                  </label>
                ))}
              </div>
            </fieldset>

            <fieldset className="filter-group">
              <legend>Interview state</legend>
              <div className="filter-options">
                {ROUND_STATES.map((state) => (
                  <label key={state.id} className={`filter-option${filters.states.includes(state.id) ? " is-checked" : ""}`}>
                    <input type="checkbox" checked={filters.states.includes(state.id)} onChange={() => set({ states: toggleValue(filters.states, state.id) })} />
                    {state.label}
                  </label>
                ))}
              </div>
              <label className={`filter-option is-wide${filters.showCancelled ? " is-checked" : ""}`}>
                <input type="checkbox" checked={filters.showCancelled} onChange={() => set({ showCancelled: !filters.showCancelled })} />
                Also show cancelled interviews
              </label>
            </fieldset>

            <fieldset className="filter-group">
              <legend>Preparation</legend>
              <div className="filter-options is-stacked">
                {[{ id: "", label: "Any" }, ...PREP_FILTERS].map((option) => (
                  <label key={option.id || "any"} className={`filter-option${filters.prep === option.id ? " is-checked" : ""}`}>
                    <input type="radio" name="interview-filter-prep" checked={filters.prep === option.id} onChange={() => set({ prep: option.id })} />
                    {option.label}
                  </label>
                ))}
              </div>
            </fieldset>
          </div>
        </div>
        <div className="filter-drawer-footer">
          <Button variant="ghost" onClick={() => onChange({ ...DEFAULT_FILTERS, query: filters.query, summary: filters.summary })}>
            Clear filters
          </Button>
          <Button variant="primary" onClick={onClose}>
            Show {countLabel(shown, "interview")}
          </Button>
        </div>
      </div>
    </div>
  );
}

export default InterviewFilters;

import { useRef } from "react";
import { X } from "lucide-react";

import { DEFAULT_FILTERS } from "../../discovery";
import { countLabel } from "../../text";
import { useDialogFocus } from "../../useDialogFocus";
import Button from "../ui/Button";
import JobFilters from "./JobFilters";

// Filters in a modal panel: a side drawer on wide screens, a bottom
// sheet on phones. Changes apply immediately; the count shows the result.
function FilterDrawer({ open, onClose, filters, options, onChange, shown }) {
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
        id="job-filters-dialog"
        className="filter-drawer"
        role="dialog"
        aria-modal="true"
        aria-labelledby="job-filters-title"
        tabIndex={-1}
      >
        <div className="filter-drawer-header">
          <h2 id="job-filters-title">Filters</h2>
          <Button variant="ghost" size="sm" iconOnly icon={X} onClick={onClose} data-autofocus>
            Close filters
          </Button>
        </div>
        <div className="filter-drawer-body">
          <JobFilters filters={filters} options={options} onChange={onChange} />
        </div>
        <div className="filter-drawer-footer">
          <Button variant="ghost" onClick={() => onChange({ ...DEFAULT_FILTERS, query: filters.query })}>
            Clear filters
          </Button>
          <Button variant="primary" onClick={onClose}>
            Show {countLabel(shown, "job")}
          </Button>
        </div>
      </div>
    </div>
  );
}

export default FilterDrawer;

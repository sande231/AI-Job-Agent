import { Search, SlidersHorizontal, X } from "lucide-react";

import { DEFAULT_FILTERS, activeFilterChips } from "../../discovery";
import { countLabel } from "../../text";
import Button from "../ui/Button";

// Search box, Filters button, sort, result count and active-filter chips.
// Everything here filters the jobs already loaded - it never searches
// the job board or calls the AI.
function DiscoveryToolbar({ filters, onFiltersChange, sort, sortOptions, onSortChange, onOpenFilters, shown, total, filtersOpen, staleNote = "" }) {
  const chips = activeFilterChips(filters);
  const panelFilters = chips.filter((chip) => chip.key !== "query").length;

  return (
    <div className="discovery-toolbar">
      <div className="toolbar-row">
        <label className="search-field">
          <Search size={16} aria-hidden="true" />
          <span className="sr-only">Search loaded jobs by title, company or location</span>
          <input
            type="search"
            value={filters.query}
            placeholder="Search jobs"
            onChange={(event) => onFiltersChange({ ...filters, query: event.target.value })}
          />
        </label>

        <Button
          variant="secondary"
          icon={SlidersHorizontal}
          onClick={onOpenFilters}
          aria-haspopup="dialog"
          aria-expanded={filtersOpen}
          aria-controls="job-filters-dialog"
          className="filters-button"
        >
          Filters
          {panelFilters > 0 && <span className="filters-count">{panelFilters}</span>}
        </Button>

      </div>

      <div className="toolbar-row is-status">
        <p className="results-count" role="status" aria-live="polite">
          {shown === total ? countLabel(total, "job") : `${shown} of ${countLabel(total, "job")}`}
          {staleNote && <span className="stale-pill">{staleNote}</span>}
        </p>
        <label className="sort-field">
          <span className="sort-label">Sort by</span>
          <select value={sort} onChange={(event) => onSortChange(event.target.value)}>
            {sortOptions.map((option) => (
              <option key={option.id} value={option.id}>
                {option.label}
              </option>
            ))}
          </select>
        </label>
      </div>

      <div className="toolbar-status">
        {chips.length > 0 && (
          <ul className="filter-chips" aria-label="Active filters">
            {chips.map((chip) => (
              <li key={chip.key}>
                <button type="button" className="filter-chip" onClick={() => onFiltersChange(chip.clear(filters))}>
                  {chip.label}
                  <X size={13} aria-hidden="true" />
                  <span className="sr-only">Remove filter</span>
                </button>
              </li>
            ))}
            <li>
              <button type="button" className="link-button" onClick={() => onFiltersChange({ ...DEFAULT_FILTERS })}>
                Clear filters
              </button>
            </li>
          </ul>
        )}
      </div>
    </div>
  );
}

export default DiscoveryToolbar;

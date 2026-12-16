import { ClipboardCheck, Columns3, List, Plus, Search, SlidersHorizontal, Table2, X } from "lucide-react";

import { DEFAULT_FILTERS, SORT_PRESETS, VIEWS, activeChips, presetFor } from "../../applications";
import { countLabel } from "../../text";
import Button from "../ui/Button";

const VIEW_ICONS = { table: Table2, board: Columns3, list: List };

// Search, Filters, Sort, view switcher, Review Statuses, Add Application,
// the result count and active-filter chips. Everything here works on the
// applications already loaded: no request, no AI.
function ApplicationsToolbar({
  filters,
  onFiltersChange,
  sort,
  onSortChange,
  view,
  views = VIEWS,
  onViewChange,
  onOpenFilters,
  filtersOpen,
  onReview,
  reviewCount,
  onAdd,
  shown,
  total,
}) {
  const chips = activeChips(filters);
  const panelCount = chips.filter((chip) => chip.key !== "query").length;
  const preset = presetFor(sort);

  return (
    <div className="app-toolbar">
      <div className="app-toolbar-row">
        <label className="search-field app-search">
          <Search size={16} aria-hidden="true" />
          <span className="sr-only">Search applications by company, position or location</span>
          <input
            type="search"
            value={filters.query}
            placeholder="Search applications"
            onChange={(event) => onFiltersChange({ ...filters, query: event.target.value })}
          />
        </label>

        <Button
          variant="secondary"
          icon={SlidersHorizontal}
          onClick={onOpenFilters}
          aria-haspopup="dialog"
          aria-expanded={filtersOpen}
          aria-controls="application-filters-dialog"
          className="filters-button"
        >
          Filters
          {panelCount > 0 && <span className="filters-count">{panelCount}</span>}
        </Button>

        <label className="sort-field app-sort">
          <span className="sort-label">Sort</span>
          <select
            value={preset || "custom"}
            onChange={(event) => {
              const chosen = SORT_PRESETS.find((option) => option.id === event.target.value);
              if (chosen) onSortChange(chosen.sort);
            }}
          >
            {!preset && <option value="custom">Column sort</option>}
            {SORT_PRESETS.map((option) => (
              <option key={option.id} value={option.id}>
                {option.label}
              </option>
            ))}
          </select>
        </label>

        <div className="view-switch" role="radiogroup" aria-label="View">
          {views.map((option) => {
            const Icon = VIEW_ICONS[option.id];
            const active = option.id === view;

            return (
              <button
                key={option.id}
                type="button"
                role="radio"
                aria-checked={active}
                tabIndex={active ? 0 : -1}
                className={`view-switch-option${active ? " is-active" : ""}`}
                onClick={() => onViewChange(option.id)}
                onKeyDown={(event) => {
                  if (!["ArrowRight", "ArrowLeft", "ArrowDown", "ArrowUp"].includes(event.key)) return;
                  event.preventDefault();
                  const step = event.key === "ArrowRight" || event.key === "ArrowDown" ? 1 : -1;
                  const index = views.findIndex((item) => item.id === view);
                  const next = views[(index + step + views.length) % views.length];
                  onViewChange(next.id);
                  event.currentTarget.parentElement?.querySelectorAll("button")[views.indexOf(next)]?.focus();
                }}
              >
                <Icon size={16} aria-hidden="true" />
                <span className="view-switch-label">{option.label}</span>
              </button>
            );
          })}
        </div>

      </div>

      <div className="app-toolbar-row is-status">
        <p className="results-count" role="status" aria-live="polite">
          {shown === total ? countLabel(total, "application") : `${shown} of ${countLabel(total, "application")}`}
        </p>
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
        <div className="app-toolbar-actions">
          <Button variant="secondary" icon={ClipboardCheck} onClick={onReview} className="review-button">
            <span className="label-long">Review statuses</span>
            <span className="label-short" aria-hidden="true">
              Review
            </span>
            {reviewCount > 0 && <span className="review-count">{reviewCount}</span>}
          </Button>
          {onAdd && (
            <Button variant="primary" icon={Plus} onClick={onAdd} className="add-button">
              <span className="label-long">Add application</span>
              <span className="label-short" aria-hidden="true">
                Add
              </span>
            </Button>
          )}
        </div>
      </div>
    </div>
  );
}

export default ApplicationsToolbar;

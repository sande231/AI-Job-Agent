import { CalendarDays, CalendarPlus, List, Search, SlidersHorizontal, X } from "lucide-react";

import { DEFAULT_FILTERS, SORTS, VIEWS, activeChips, removeChip } from "../../interviews";
import { countLabel } from "../../text";
import Button from "../ui/Button";

const VIEW_ICONS = { calendar: CalendarDays, list: List };

// Search, Filters, Sort, Calendar/List and Schedule interview. Works on
// the interviews already loaded: no request.
function InterviewsToolbar({ filters, onFiltersChange, sort, onSortChange, view, onViewChange, onOpenFilters, filtersOpen, onSchedule, canSchedule, shown, total }) {
  const chips = activeChips(filters);
  const panelCount = chips.filter((chip) => chip.key !== "query" && chip.key !== "summary").length;

  return (
    <div className="app-toolbar iv-toolbar">
      <div className="app-toolbar-row">
        <label className="search-field app-search">
          <Search size={16} aria-hidden="true" />
          <span className="sr-only">Search interviews by company or position</span>
          <input type="search" value={filters.query} placeholder="Search company or position" maxLength={200} onChange={(event) => onFiltersChange({ ...filters, query: event.target.value })} />
        </label>

        <Button variant="secondary" icon={SlidersHorizontal} onClick={onOpenFilters} aria-haspopup="dialog" aria-expanded={filtersOpen} aria-controls="interview-filters-dialog" className="filters-button">
          Filters
          {panelCount > 0 && <span className="filters-count">{panelCount}</span>}
        </Button>

        <label className="sort-field app-sort">
          <span className="sort-label">Sort</span>
          <select value={sort} onChange={(event) => onSortChange(event.target.value)} disabled={view === "calendar"} title={view === "calendar" ? "The calendar is always in date order" : undefined}>
            {SORTS.map((option) => (
              <option key={option.id} value={option.id}>
                {option.label}
              </option>
            ))}
          </select>
        </label>

        <div className="view-switch" role="radiogroup" aria-label="View">
          {VIEWS.map((option) => {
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
                  const next = VIEWS[(VIEWS.indexOf(option) + 1) % VIEWS.length];
                  onViewChange(next.id);
                  event.currentTarget.parentElement?.querySelectorAll("button")[VIEWS.indexOf(next)]?.focus();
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
          {shown === total ? countLabel(total, "interview") : `${shown} of ${countLabel(total, "interview")}`}
        </p>
        {chips.length > 0 && (
          <ul className="filter-chips" aria-label="Active filters">
            {chips.map((chip) => (
              <li key={chip.key}>
                <button type="button" className="filter-chip" onClick={() => onFiltersChange(removeChip(filters, chip.key))}>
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
          <Button variant="primary" icon={CalendarPlus} onClick={onSchedule} className="add-button" disabled={!canSchedule} title={canSchedule ? undefined : "Mark an application as applied first"}>
            <span className="label-long">Schedule interview</span>
            <span className="label-short" aria-hidden="true">
              Schedule
            </span>
          </Button>
        </div>
      </div>
    </div>
  );
}

export default InterviewsToolbar;

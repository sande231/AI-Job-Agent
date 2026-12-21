import { MIN_MATCH_OPTIONS, toggleValue } from "../../discovery";

function CheckGroup({ legend, options, values, onChange, hint }) {
  if (options.length === 0) {
    return null;
  }

  return (
    <fieldset className="filter-group">
      <legend>{legend}</legend>
      {hint && <p className="filter-hint">{hint}</p>}
      <div className="filter-options">
        {options.map((entry) => {
          // A plain string, or { value, label, count } (counts of the jobs in this tab).
          const option = typeof entry === "string" ? { value: entry, label: entry } : entry;
          return (
            <label key={option.value} className={`filter-option${values.includes(option.value) ? " is-checked" : ""}`}>
              <input type="checkbox" checked={values.includes(option.value)} onChange={() => onChange(toggleValue(values, option.value))} />
              {option.label}
              {typeof option.count === "number" && <span className="filter-count">{option.count}</span>}
            </label>
          );
        })}
      </div>
    </fieldset>
  );
}

// The filter controls. Only filters the loaded jobs can support are
// shown (from filterOptions); a job whose posting does not state a fact
// does not match a filter on that fact.
function JobFilters({ filters, options, onChange }) {
  const set = (patch) => onChange({ ...filters, ...patch });

  const labels = options.labels || [];
  const careerAreas = options.careerAreas || [];
  const levels = options.levels || [];

  return (
    <div className="job-filters">
      <CheckGroup
        legend="Match"
        hint="The label from comparing each job with your profile (no AI)."
        options={labels}
        values={filters.labels || []}
        onChange={(next) => set({ labels: next })}
      />

      {(options.reviewCount > 0 || options.excludedCount > 0) && (
        <fieldset className="filter-group">
          <legend>Review</legend>
          <div className="filter-options is-stacked">
            {options.reviewCount > 0 && (
              <label className={`filter-option${filters.needsReview ? " is-checked" : ""}`}>
                <input type="checkbox" checked={Boolean(filters.needsReview)} onChange={() => set({ needsReview: !filters.needsReview })} />
                Has a requirement that needs your review
                <span className="filter-count">{options.reviewCount}</span>
              </label>
            )}
            {options.excludedCount > 0 &&
              [
                ["any", "Show filtered-out jobs (strict preferences or excluded keywords)"],
                ["hide", "Hide filtered-out jobs"],
                ["only", "Only filtered-out jobs"],
              ].map(([value, label]) => (
                <label key={value} className={`filter-option${(filters.excluded || "any") === value ? " is-checked" : ""}`}>
                  <input type="radio" name="excluded-filter" checked={(filters.excluded || "any") === value} onChange={() => set({ excluded: value })} />
                  {label}
                  {value === "only" && <span className="filter-count">{options.excludedCount}</span>}
                </label>
              ))}
          </div>
        </fieldset>
      )}

      <CheckGroup
        legend="Career area"
        hint="Read from the job title and duties."
        options={careerAreas}
        values={filters.careerAreas || []}
        onChange={(next) => set({ careerAreas: next })}
      />

      <CheckGroup
        legend="Job level"
        hint="As the posting states it. Unknown levels are not matched."
        options={levels}
        values={filters.levels || []}
        onChange={(next) => set({ levels: next })}
      />

      {options.locations.length > 1 && (
        <label className="filter-group">
          <span className="filter-legend">Location</span>
          <select value={filters.location} onChange={(event) => set({ location: event.target.value })}>
            <option value="">Any location</option>
            {options.locations.map((location) => (
              <option key={location} value={location}>
                {location}
              </option>
            ))}
          </select>
        </label>
      )}

      <CheckGroup
        legend="Work arrangement"
        hint="As stated in the posting."
        options={options.arrangements}
        values={filters.arrangements}
        onChange={(arrangements) => set({ arrangements })}
      />

      <CheckGroup
        legend="Employment type"
        hint="As stated in the posting."
        options={options.employment}
        values={filters.employment}
        onChange={(employment) => set({ employment })}
      />

      {/* Phase 4C: off by default - every saved job stays listed. */}
      <CheckGroup
        legend="Posting date"
        hint="The date the source states, not the date this app found the job."
        options={options.postingDates || []}
        values={filters.postingDates || []}
        onChange={(postingDates) => set({ postingDates })}
      />
      <CheckGroup
        legend="Availability"
        hint="From the source's closing date or status and this app's own searches. Links are never checked automatically."
        options={options.availability || []}
        values={filters.availability || []}
        onChange={(availability) => set({ availability })}
      />

      {options.hasScores && (
        <label className="filter-group">
          <span className="filter-legend">Minimum AI score (from an AI analysis)</span>
          <select value={filters.minMatch} onChange={(event) => set({ minMatch: Number(event.target.value) })}>
            {MIN_MATCH_OPTIONS.map((value) => (
              <option key={value} value={value}>
                {value === 0 ? "Any" : `${value} or higher`}
              </option>
            ))}
          </select>
        </label>
      )}

      {options.statuses.length > 1 && (
        <CheckGroup legend="Status" options={options.statuses} values={filters.statuses} onChange={(statuses) => set({ statuses })} />
      )}

      {(options.hasFit || options.conflictCount > 0) && (
        <fieldset className="filter-group">
          <legend>Preference compatibility</legend>
          <div className="filter-options is-stacked">
            {[
              ["any", "Show all"],
              ["no-conflicts", "Hide jobs with conflicts"],
              ["conflicts", `Only jobs with conflicts${options.conflictCount ? ` (${options.conflictCount})` : ""}`],
              ["all-match", "Only jobs that match all preferences"],
            ].map(([value, label]) => (
              <label key={value} className={`filter-option${filters.preference === value ? " is-checked" : ""}`}>
                <input
                  type="radio"
                  name="preference-filter"
                  checked={filters.preference === value}
                  onChange={() => set({ preference: value })}
                />
                {label}
              </label>
            ))}
          </div>
        </fieldset>
      )}

      <CheckGroup
        legend={labels.length ? "Technologies" : "Required skills"}
        hint={
          labels.length
            ? "Skills the posting names. A job must name every one you choose."
            : "Skills identified by the saved AI analyses. Jobs without an analysis are not matched."
        }
        options={options.skills}
        values={filters.skills}
        onChange={(skills) => set({ skills })}
      />

      {!labels.length && !options.arrangements.length && !options.employment.length && !options.hasScores && options.locations.length < 2 && !options.skills.length && (
        <p className="filter-hint">These jobs have no details to filter by yet. Use the search box instead.</p>
      )}
    </div>
  );
}

export default JobFilters;

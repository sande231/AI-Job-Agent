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
        {options.map((option) => (
          <label key={option} className={`filter-option${values.includes(option) ? " is-checked" : ""}`}>
            <input type="checkbox" checked={values.includes(option)} onChange={() => onChange(toggleValue(values, option))} />
            {option}
          </label>
        ))}
      </div>
    </fieldset>
  );
}

// The filter controls. Only filters the loaded jobs can support are
// shown (from filterOptions); a job whose posting does not state a fact
// does not match a filter on that fact.
function JobFilters({ filters, options, onChange }) {
  const set = (patch) => onChange({ ...filters, ...patch });

  return (
    <div className="job-filters">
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

      {options.hasScores && (
        <label className="filter-group">
          <span className="filter-legend">Minimum match</span>
          <select value={filters.minMatch} onChange={(event) => set({ minMatch: Number(event.target.value) })}>
            {MIN_MATCH_OPTIONS.map((value) => (
              <option key={value} value={value}>
                {value === 0 ? "Any match" : `${value}% or higher`}
              </option>
            ))}
          </select>
        </label>
      )}

      {options.statuses.length > 1 && (
        <CheckGroup legend="Status" options={options.statuses} values={filters.statuses} onChange={(statuses) => set({ statuses })} />
      )}

      {options.hasFit && (
        <fieldset className="filter-group">
          <legend>Preference compatibility</legend>
          <div className="filter-options is-stacked">
            {[
              ["any", "Show all"],
              ["no-conflicts", "Hide jobs with conflicts"],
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
        legend="Required skills"
        hint="Skills identified by the saved AI analyses. Jobs without an analysis are not matched."
        options={options.skills}
        values={filters.skills}
        onChange={(skills) => set({ skills })}
      />

      {!options.arrangements.length && !options.employment.length && !options.hasScores && options.locations.length < 2 && !options.skills.length && (
        <p className="filter-hint">These jobs have no details to filter by yet. Use the search box instead.</p>
      )}
    </div>
  );
}

export default JobFilters;

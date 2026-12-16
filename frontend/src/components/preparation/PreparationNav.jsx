import { useId } from "react";

// Section navigation: a compact list on wide screens, a labelled select on
// phones (both always rendered; CSS shows one). Switching sections keeps
// everything typed in the others.
function PreparationNav({ sections, current, onSelect, marks = {}, label = "Preparation sections" }) {
  const selectId = useId();
  // The select shows one section; name the other sections with unsaved
  // edits in full below it (a phone cuts long option text).
  const unsavedElsewhere = sections.filter((section) => section.id !== current && marks[section.id]?.tone === "warning").map((section) => section.label);

  return (
    <nav className="prep-nav" aria-label={label}>
      <ol className="prep-nav-list">
        {sections.map((section, index) => {
          const mark = marks[section.id];
          return (
            <li key={section.id}>
              <button
                type="button"
                className={`prep-nav-item${section.id === current ? " is-current" : ""}`}
                aria-current={section.id === current ? "step" : undefined}
                onClick={() => onSelect(section.id)}
              >
                <span className="prep-nav-number" aria-hidden="true">
                  {index + 1}
                </span>
                <span className="prep-nav-label">{section.label}</span>
                {mark && (
                  <span className={`prep-nav-mark tone-${mark.tone}`}>
                    {mark.label}
                  </span>
                )}
              </button>
            </li>
          );
        })}
      </ol>

      <div className="prep-nav-select">
        <div className="prep-nav-select-head">
          <label htmlFor={selectId}>Section</label>
          {marks[current] && <span className={`prep-nav-mark tone-${marks[current].tone}`}>{marks[current].label}</span>}
        </div>
        <select id={selectId} value={current} aria-describedby={unsavedElsewhere.length ? `${selectId}-note` : undefined} onChange={(event) => onSelect(event.target.value)}>
          {sections.map((section, index) => (
            <option key={section.id} value={section.id}>
              {index + 1}. {section.label}
              {marks[section.id] ? ` (${marks[section.id].label})` : ""}
            </option>
          ))}
        </select>
        {unsavedElsewhere.length > 0 && (
          <p id={`${selectId}-note`} className="prep-nav-select-note">
            Unsaved changes in {unsavedElsewhere.join(", ")}.
          </p>
        )}
      </div>
    </nav>
  );
}

export default PreparationNav;

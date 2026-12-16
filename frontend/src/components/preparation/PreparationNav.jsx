import { useId } from "react";

// Section navigation: a compact list on wide screens, a labelled select on
// phones (both always rendered; CSS shows one). Switching sections keeps
// everything typed in the others.
function PreparationNav({ sections, current, onSelect, marks = {} }) {
  const selectId = useId();

  return (
    <nav className="prep-nav" aria-label="Preparation sections">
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
        <label htmlFor={selectId}>Section</label>
        <select id={selectId} value={current} onChange={(event) => onSelect(event.target.value)}>
          {sections.map((section, index) => (
            <option key={section.id} value={section.id}>
              {index + 1}. {section.label}
              {marks[section.id] ? ` (${marks[section.id].label})` : ""}
            </option>
          ))}
        </select>
      </div>
    </nav>
  );
}

export default PreparationNav;

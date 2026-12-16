import { useId, useState } from "react";
import { Info } from "lucide-react";

import { summaryCounts } from "../../interviews";

// Five counts, each a filter (press again to clear). The definitions are
// one click away, so every number can be checked against the list.
function InterviewSummary({ items, active, now, onSelect }) {
  const counts = summaryCounts(items, now);
  const [helpOpen, setHelpOpen] = useState(false);
  const helpId = useId();

  return (
    <div className="app-summary-block iv-summary-block">
      <div className="app-summary iv-summary" role="group" aria-label="Filter interviews">
        {counts.map((item) => {
          const pressed = active === item.id;
          return (
            <button
              key={item.id}
              type="button"
              className={`app-summary-item iv-summary-item is-${item.id}${pressed ? " is-active" : ""}`}
              aria-pressed={pressed}
              title={item.hint}
              onClick={() => onSelect(pressed ? "" : item.id)}
            >
              <span className="app-summary-count">{item.value}</span>
              <span className="app-summary-label">{item.label}</span>
              <span className="sr-only">. {item.hint}</span>
            </button>
          );
        })}
      </div>
      <div className="app-summary-help">
        <button type="button" className="link-button app-summary-help-toggle" aria-expanded={helpOpen} aria-controls={helpId} onClick={() => setHelpOpen((open) => !open)}>
          <Info size={14} aria-hidden="true" />
          {helpOpen ? "Hide how these are counted" : "How are these counted?"}
        </button>
        <dl id={helpId} className="iv-summary-help" hidden={!helpOpen}>
          {counts.map((item) => (
            <div key={item.id}>
              <dt>{item.label}</dt>
              <dd>{item.hint}</dd>
            </div>
          ))}
          <div>
            <dt>Not counted</dt>
            <dd>Cancelled interviews. One application can have several interview rounds; each round is counted.</dd>
          </div>
        </dl>
      </div>
    </div>
  );
}

export default InterviewSummary;

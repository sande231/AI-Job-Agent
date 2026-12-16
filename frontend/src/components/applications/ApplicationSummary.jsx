import { useId, useState } from "react";
import { Info } from "lucide-react";

import { isSummaryActive, submittedBreakdown, summaryItems } from "../../applications";

// Counts by current status. Each one filters the list (press again to
// clear). "Submitted" is a total of every application really sent, at
// any stage - it overlaps the stage counts and is shown apart from them,
// with an explanation of what it is made of (open on request, and always
// while the Submitted filter is on).
function ApplicationSummary({ applications, filters, onSelect }) {
  const items = summaryItems(applications);
  const breakdown = submittedBreakdown(applications);
  const [helpOpen, setHelpOpen] = useState(false);
  const helpId = useId();
  const submittedActive = items.some((item) => item.key === "submitted" && isSummaryActive(item, filters));
  const showHelp = helpOpen || submittedActive;

  return (
    <div className="app-summary-block">
      <div className="app-summary" role="group" aria-label="Filter by stage">
        {items.map((item) => {
          const active = isSummaryActive(item, filters);

          return (
            <button
              key={item.key}
              type="button"
              className={`app-summary-item is-${item.key.toLowerCase()}${active ? " is-active" : ""}`}
              aria-pressed={active}
              title={item.hint}
              onClick={() => onSelect(item, active)}
            >
              <span className="app-summary-count">{item.count}</span>
              <span className="app-summary-label">
                {item.label}
                {item.key === "submitted" && <span className="app-summary-note">all stages</span>}
              </span>
              {item.hint && <span className="sr-only">. {item.hint}</span>}
            </button>
          );
        })}
      </div>

      <div className="app-summary-help">
        {!submittedActive && (
          <button type="button" className="link-button app-summary-help-toggle" aria-expanded={helpOpen} aria-controls={helpId} onClick={() => setHelpOpen((open) => !open)}>
            <Info size={14} aria-hidden="true" />
            {helpOpen ? "Hide how Submitted is counted" : "How is Submitted counted?"}
          </button>
        )}
        <p id={helpId} className="app-summary-explainer" hidden={!showHelp}>
          <strong>Submitted ({breakdown.total})</strong> counts every application you have sent, once, under the stage it is in now
          {breakdown.parts.length > 0 ? ": " : "."}
          {breakdown.parts.map((part, index) => (
            <span key={part.status}>
              {index > 0 && " · "}
              {part.label} {part.count}
            </span>
          ))}
          {breakdown.parts.length > 0 && "."} These are the same applications as the stage counts, not extra ones. Saved and Preparing are not included because they have not been sent.
        </p>
      </div>
    </div>
  );
}

export default ApplicationSummary;

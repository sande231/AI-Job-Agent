import { isSummaryActive, summaryItems } from "../../applications";

// Counts by current status. Each one filters the list (press again to
// clear). "Submitted" is a total of every application really sent, at
// any stage - it overlaps the stage counts and is shown apart from them.
function ApplicationSummary({ applications, filters, onSelect }) {
  const items = summaryItems(applications);

  return (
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
  );
}

export default ApplicationSummary;

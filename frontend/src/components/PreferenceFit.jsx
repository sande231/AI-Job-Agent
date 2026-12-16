import { useId, useState } from "react";

import { fitItems, fitSummary } from "../preferences";

// A one-line summary ("2 match · 1 conflicts · 2 not confirmed"), with any
// conflicts named, and a button that shows each preference with its
// reason. Cards start closed; the job details page starts open.
function PreferenceFit({ fit, defaultOpen = false }) {
  const [open, setOpen] = useState(defaultOpen);
  const detailsId = useId();
  const items = fitItems(fit);

  if (items.length === 0) {
    return null;
  }

  const summary = fitSummary(items);
  const parts = [
    summary.match && `${summary.match} match`,
    summary.conflict &&
      `${summary.conflict} ${summary.conflict === 1 ? "conflict" : "conflicts"}`,
    summary.unknown && `${summary.unknown} not confirmed`,
  ].filter(Boolean);

  return (
    <div
      className={`preference-fit${open ? " open" : ""}`}
      role="group"
      aria-label="Fit with your job preferences"
    >
      <div className="preference-fit-summary">
        <span className="preference-fit-counts">
          Preferences: {parts.join(" · ")}
        </span>

        <button
          type="button"
          className="preference-fit-toggle"
          aria-expanded={open}
          aria-controls={detailsId}
          onClick={() => setOpen((value) => !value)}
        >
          {open ? "Hide details" : "Show details"}
        </button>
      </div>

      {!open && summary.conflictLabels.length > 0 && (
        <p className="preference-fit-conflicts">
          Conflicts: {summary.conflictLabels.join(", ")}
        </p>
      )}

      <ul id={detailsId} hidden={!open}>
        {items.map((item) => (
          <li key={item.key} className={`preference-fit-item ${item.status}`}>
            <span className="preference-fit-chip">
              {item.label}: <strong>{item.text}</strong>
            </span>
            {item.detail && <span className="preference-fit-detail">{item.detail}</span>}
          </li>
        ))}
      </ul>
    </div>
  );
}

export default PreferenceFit;

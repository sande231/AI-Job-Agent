import { useId, useState } from "react";
import { CheckCircle2, CircleHelp, XCircle } from "lucide-react";

import { PREFERENCE_NAMES } from "../../discovery";
import { fitItems, fitSummary } from "../../preferences";

const ICONS = { match: CheckCircle2, conflict: XCircle, unknown: CircleHelp };

// How the job fits the profile's job preferences: Matches, Conflicts or
// Not confirmed (decided by the backend from the posting; never guessed).
function PreferenceMatch({ fit, onEditPreferences }) {
  const [open, setOpen] = useState(false);
  const detailsId = useId();
  const items = fitItems(fit).map((item) => ({ ...item, label: PREFERENCE_NAMES[item.key] || item.label }));

  if (items.length === 0) {
    return (
      <p className="detail-muted">
        No job preferences are set, so fit is not checked.{" "}
        {onEditPreferences && (
          <button type="button" className="link-button" onClick={onEditPreferences}>
            Set preferences
          </button>
        )}
      </p>
    );
  }

  const summary = fitSummary(items);
  const counts = [
    summary.match && `Matches: ${summary.match}`,
    summary.conflict && `Conflicts: ${summary.conflict}`,
    summary.unknown && `Not confirmed: ${summary.unknown}`,
  ].filter(Boolean);

  return (
    <div className="preference-match">
      <p className="preference-match-summary">{counts.join(" · ")}</p>
      <ul className="preference-list">
        {items.map((item) => {
          const Icon = ICONS[item.status];

          return (
            <li key={item.key} className={`preference-row is-${item.status}`}>
              <Icon size={16} aria-hidden="true" />
              <span className="preference-label">{item.label}</span>
              <span className="preference-state">{item.text}</span>
            </li>
          );
        })}
      </ul>
      <button
        type="button"
        className="link-button"
        aria-expanded={open}
        aria-controls={detailsId}
        onClick={() => setOpen((value) => !value)}
      >
        {open ? "Hide reasons" : "Show reasons"}
      </button>
      <ul id={detailsId} className="preference-reasons" hidden={!open}>
        {items.map((item) => (
          <li key={item.key}>
            <strong>{item.label}:</strong> {item.detail || "No reason given."}
          </li>
        ))}
      </ul>
    </div>
  );
}

export default PreferenceMatch;

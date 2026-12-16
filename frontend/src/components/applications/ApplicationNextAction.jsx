import { AlertTriangle, ArrowRight, CalendarClock, Sparkles } from "lucide-react";

import { nextActions } from "../../applications";

const ICONS = { warning: AlertTriangle, ai: Sparkles };

// The next step for an application, worked out from its status and the
// dates already stored (see nextActions). Nothing is invented: no
// deadline, reply or interview that is not in the record.
function ApplicationNextAction({ application, now, onAction, all = false, hideDetail = false, exclude = [] }) {
  const actions = nextActions(application, now).filter((action) => !exclude.includes(action.kind));
  const shown = all ? actions : actions.slice(0, 1);

  return (
    <span className={`next-action${all ? " is-list" : ""}`}>
      {shown.map((action) => {
        const Icon = ICONS[action.tone] || (action.detail ? CalendarClock : ArrowRight);
        const content = (
          <>
            <Icon size={14} aria-hidden="true" className="next-action-icon" />
            <span className="next-action-label">{action.label}</span>
            {action.detail && !hideDetail && <span className="next-action-detail">{action.detail}</span>}
          </>
        );

        return onAction ? (
          <button
            key={action.kind + action.label}
            type="button"
            className={`next-action-item tone-${action.tone || "neutral"}`}
            onClick={(event) => {
              event.stopPropagation();
              onAction(action.kind);
            }}
          >
            {content}
          </button>
        ) : (
          <span key={action.kind + action.label} className={`next-action-item tone-${action.tone || "neutral"}`}>
            {content}
          </span>
        );
      })}
    </span>
  );
}

export default ApplicationNextAction;

import { MapPin, Video } from "lucide-react";

import { extraTypeLabel, itemCompany, itemTitle, meetingText, nextAction, roundName, safeMeetingLink } from "../../interviews";
import CompanyMark from "../discover/CompanyMark";
import Button from "../ui/Button";
import { ItemWhen, PrepMeter, StateBadge } from "./InterviewBits";

// One interview in the list or the day agenda. The title opens the
// details; the button runs the most useful next step.
function InterviewCard({ item, now, onOpen, onAction, busy = false, compact = false }) {
  const action = nextAction(item, now);
  const where = meetingText(item);
  const WhereIcon = safeMeetingLink(item.round?.meeting_link) ? Video : MapPin;
  const cancelled = item.state === "cancelled";

  return (
    <article className={`iv-card${cancelled ? " is-cancelled" : ""}${compact ? " is-compact" : ""}`} aria-busy={busy || undefined}>
      <CompanyMark company={item.application.company} />
      <div className="iv-card-main">
        <h3 className="iv-card-title">
          <button type="button" className="iv-card-open" onClick={() => onOpen(item)}>
            {itemTitle(item)}
          </button>
        </h3>
        <p className="iv-card-company">
          {itemCompany(item)}
          <span aria-hidden="true"> · </span>
          {roundName(item)}
          {extraTypeLabel(item.round) && (
            <>
              <span aria-hidden="true"> · </span>
              {extraTypeLabel(item.round)}
            </>
          )}
        </p>
        <div className="iv-card-meta">
          <ItemWhen item={item} now={now} />
          {where && (
            <span className="iv-card-where">
              <WhereIcon size={14} aria-hidden="true" />
              <span>{where}</span>
            </span>
          )}
        </div>
        <div className="iv-card-status">
          <StateBadge item={item} now={now} />
          {item.kind === "legacy" && <span className="status-badge tone-neutral">No details yet</span>}
          {item.kind === "external" && <span className="status-badge tone-warning">Date matches no round</span>}
          {!cancelled && <PrepMeter item={item} compact />}
        </div>
      </div>
      <div className="iv-card-action">
        <Button variant={action.tone === "ai" ? "primary" : "secondary"} size="sm" disabled={busy} onClick={() => (action.kind === "details" ? onOpen(item) : onAction(item, action))}>
          {action.label}
        </Button>
      </div>
    </article>
  );
}

export default InterviewCard;

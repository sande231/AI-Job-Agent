import { useState } from "react";
import { Award, Bookmark, CalendarClock, ClipboardList, History, Lock, PencilLine, Send, Undo2, XCircle } from "lucide-react";

import ApplicationCard from "./ApplicationCard";

const ICONS = {
  Saved: Bookmark,
  Preparing: PencilLine,
  Applied: Send,
  Assessment: ClipboardList,
  Interview: CalendarClock,
  Offer: Award,
  Rejected: XCircle,
  Withdrawn: Undo2,
};

const PAGE = 20;

// One board column. While a card is dragged, the column shows whether it
// can take it (drop: "allowed" | "confirm" | "blocked" | "same" | null).
function ApplicationColumn({ status, applications, legacy = false, now, isPending, selectedId, drop, over, onOpen, onMove, onDelete, dragHandlers, cardDragProps }) {
  const [limit, setLimit] = useState(PAGE);
  const Icon = legacy ? History : ICONS[status] || ClipboardList;
  const shown = applications.slice(0, limit);
  const hidden = applications.length - shown.length;
  const headingId = `board-col-${status.replace(/\s+/g, "-").toLowerCase()}`;

  return (
    <section
      className={`board-column${drop ? ` drop-${drop}` : ""}${over ? " is-over" : ""}${legacy ? " is-legacy" : ""}`}
      aria-labelledby={headingId}
      data-status={status}
      {...dragHandlers}
    >
      <header className="board-column-header">
        <h3 id={headingId} className="board-column-title">
          <Icon size={16} aria-hidden="true" />
          {status}
        </h3>
        <span className="board-column-count" aria-label={`${applications.length} applications`}>
          {applications.length}
        </span>
      </header>

      {drop === "blocked" && (
        <p className="board-drop-hint" role="note">
          <Lock size={14} aria-hidden="true" />
          Mark as Applied first
        </p>
      )}
      {drop === "confirm" && <p className="board-drop-hint is-confirm">Asks before moving</p>}

      {applications.length === 0 ? (
        <p className="board-empty">No applications</p>
      ) : (
        <ul className="board-cards">
          {shown.map((application) => (
            <li key={application.id}>
              <ApplicationCard
                application={application}
                variant="board"
                showStatus={legacy}
                now={now}
                busy={isPending(application.id)}
                selected={application.id === selectedId}
                onOpen={onOpen}
                onMove={onMove}
                onDelete={onDelete}
                dragProps={cardDragProps(application)}
              />
            </li>
          ))}
        </ul>
      )}

      {hidden > 0 && (
        <button type="button" className="link-button board-more" onClick={() => setLimit((value) => value + PAGE)}>
          Show {Math.min(hidden, PAGE)} more ({hidden} hidden)
        </button>
      )}
    </section>
  );
}

export default ApplicationColumn;

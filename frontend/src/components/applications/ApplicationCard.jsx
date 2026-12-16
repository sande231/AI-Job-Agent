import { CalendarClock, CalendarDays, Clock } from "lucide-react";

import { keyDate } from "../../applications";
import CompanyMark from "../discover/CompanyMark";
import StatusBadge from "../ui/StatusBadge";
import ApplicationNextAction from "./ApplicationNextAction";
import ApplicationStatusMenu from "./ApplicationStatusMenu";
import MatchBadge from "./MatchBadge";

const DATE_ICONS = { interview: CalendarClock, deadline: Clock, applied: CalendarDays };

// An application as a compact card: the list view (all screens) and the
// board. The whole card opens details; the menu has every other action.
function ApplicationCard({ application, now, busy, selected, onOpen, onMove, onDelete, variant = "list", showStatus = true, dragProps = {} }) {
  const title = application.title || "Untitled position";
  const company = application.company || "Company not provided";
  const date = keyDate(application, now);
  const DateIcon = date ? DATE_ICONS[date.kind] : null;

  return (
    <article
      className={`app-card is-${variant}${busy ? " is-busy" : ""}${selected ? " is-selected" : ""}`}
      aria-busy={busy || undefined}
      onClick={() => onOpen(application)}
      {...dragProps}
    >
      <div className="app-card-main">
        <CompanyMark company={application.company} size={variant === "board" ? "sm" : "md"} />
        <div className="app-card-text">
          <h3 className="app-card-title">
            <button
              type="button"
              className="app-card-open"
              title={`${title} - ${company}`}
              onClick={(event) => {
                event.stopPropagation();
                onOpen(application);
              }}
            >
              {title}
            </button>
          </h3>
          <p className="app-card-company" title={company}>
            {company}
            {variant === "list" && application.location && <span className="app-card-location"> · {application.location}</span>}
          </p>
        </div>
      </div>

      <div className="app-card-facts">
        {showStatus && <StatusBadge status={application.status} />}
        <MatchBadge application={application} />
        {date && (
          <span className={`app-card-date tone-${date.tone}`}>
            <DateIcon size={13} aria-hidden="true" />
            {date.text}
          </span>
        )}
      </div>

      <div className="app-card-next">
        <ApplicationNextAction application={application} now={now} hideDetail={date?.kind === "interview" || date?.kind === "deadline"} onAction={(kind) => onOpen(application, kind)} />
      </div>

      <div className="app-card-menu">
        <ApplicationStatusMenu
          application={application}
          busy={busy}
          onOpen={() => onOpen(application)}
          onMove={(status) => onMove(application, status)}
          onDelete={() => onDelete(application)}
        />
      </div>
    </article>
  );
}

export default ApplicationCard;

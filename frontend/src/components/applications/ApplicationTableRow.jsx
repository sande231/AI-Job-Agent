import { formatDateTime, formatDay, isSubmitted, parseDateTime, parseDay } from "../../applications";
import CompanyMark from "../discover/CompanyMark";
import StatusBadge from "../ui/StatusBadge";
import ApplicationNextAction from "./ApplicationNextAction";
import ApplicationStatusMenu from "./ApplicationStatusMenu";
import MatchBadge from "./MatchBadge";

function DateCell({ value, empty = "—", now, time = false, warnPast = false }) {
  const parsed = time ? parseDateTime(value) : parseDay(value);

  if (!parsed) {
    if (value) {
      return (
        <span className="cell-muted" title="Not a date this app can read">
          {value}
        </span>
      );
    }

    return empty === "Missing" ? (
      <span className="text-warning" title="Submitted, but no applied date is recorded">
        Missing
      </span>
    ) : (
      <span className="cell-muted">{empty}</span>
    );
  }

  const text = time ? formatDateTime(value, now) : formatDay(value, now);
  const past = warnPast && parsed < now;

  return (
    <time dateTime={String(value).slice(0, 10)} className={past ? "cell-muted" : undefined}>
      {text}
    </time>
  );
}

// One application in the table. Clicking anywhere on the row opens its
// details; the title is also a real button for keyboard users.
function ApplicationTableRow({ application, now, busy, selected, onOpen, onMove, onDelete }) {
  const title = application.title || "Untitled position";
  const company = application.company || "Company not provided";
  const appliedEmpty = isSubmitted(application) ? "Missing" : "—";

  return (
    <tr className={`app-row${busy ? " is-busy" : ""}${selected ? " is-selected" : ""}`} onClick={() => onOpen(application)} aria-busy={busy || undefined}>
      <td className="col-company">
        <span className="cell-company">
          <CompanyMark company={application.company} size="sm" />
          <span className="cell-truncate" title={company}>
            {company}
          </span>
        </span>
      </td>
      <th scope="row" className="col-title">
        <button
          type="button"
          className="app-row-open"
          title={`${title} - ${company}`}
          onClick={(event) => {
            event.stopPropagation();
            onOpen(application);
          }}
        >
          {title}
        </button>
      </th>
      <td className="col-location">
        <span className="cell-truncate" title={application.location || undefined}>
          {application.location || <span className="cell-muted">—</span>}
        </span>
      </td>
      <td className="col-match">
        <MatchBadge application={application} short />
      </td>
      <td className="col-status">
        <StatusBadge status={application.status} />
      </td>
      <td className="col-applied">
        <DateCell value={application.date_applied} empty={appliedEmpty} now={now} />
      </td>
      <td className="col-deadline">
        <DateCell value={application.deadline} now={now} warnPast />
      </td>
      <td className="col-interview">
        <DateCell value={application.interview_date} now={now} time warnPast />
      </td>
      <td className="col-next">
        <ApplicationNextAction application={application} now={now} onAction={(kind) => onOpen(application, kind)} />
      </td>
      <td className="col-menu">
        <ApplicationStatusMenu
          application={application}
          busy={busy}
          onOpen={() => onOpen(application)}
          onMove={(status) => onMove(application, status)}
          onDelete={() => onDelete(application)}
        />
      </td>
    </tr>
  );
}

export default ApplicationTableRow;

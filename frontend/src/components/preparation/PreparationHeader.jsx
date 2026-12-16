import { ArrowLeft, CalendarClock, ExternalLink, MapPin } from "lucide-react";

import { daysUntil, formatFullDay } from "../../applications";
import { canPrepare } from "../../preparation";
import { initials } from "../../ui";
import MatchBadge from "../applications/MatchBadge";
import Button from "../ui/Button";
import StatusBadge from "../ui/StatusBadge";

function deadlineText(deadline, now) {
  const days = daysUntil(deadline, now);
  if (days === null) return null;
  const when = days < 0 ? `${-days} day${days === -1 ? "" : "s"} ago` : days === 0 ? "today" : `in ${days} day${days === 1 ? "" : "s"}`;
  return { text: `${formatFullDay(deadline)} (${when})`, tone: days < 0 ? "error" : days <= 7 ? "warning" : "neutral" };
}

// Job facts at the top of the workspace. The posting link opens the
// employer's site in a new tab and changes nothing here.
function PreparationHeader({ application, now, onBack, progress = null, children }) {
  const deadline = deadlineText(application.deadline, now);

  return (
    <header className="prep-header">
      <Button variant="ghost" size="sm" icon={ArrowLeft} onClick={onBack} className="prep-back">
        Back to Applications
      </Button>

      <div className="prep-header-main">
        <span className="company-mark prep-company-mark" aria-hidden="true">
          {initials(application.company || application.title)}
        </span>
        <div className="prep-header-text">
          <p className="prep-eyebrow">{canPrepare(application) ? "Application preparation" : "Application materials (submitted)"}</p>
          <h1 className="prep-title">{application.title}</h1>
          <p className="prep-company">{application.company}</p>
          <ul className="prep-facts" aria-label="Job facts">
            <li>
              <StatusBadge status={application.status} />
            </li>
            <li>
              <MatchBadge application={application} />
            </li>
            <li>
              <MapPin size={14} aria-hidden="true" />
              {application.location || "Location not provided"}
            </li>
            <li className={deadline ? `tone-text-${deadline.tone}` : undefined}>
              <CalendarClock size={14} aria-hidden="true" />
              {deadline ? `Deadline ${deadline.text}` : "No deadline saved"}
            </li>
            {application.job_url && (
              <li>
                <a href={application.job_url} target="_blank" rel="noopener noreferrer" className="prep-posting-link">
                  Original posting
                  <ExternalLink size={14} aria-hidden="true" />
                  <span className="sr-only">(opens the employer's site in a new tab)</span>
                </a>
              </li>
            )}
          </ul>
        </div>
        {children && <div className="prep-header-actions">{children}</div>}
      </div>

      {progress}
    </header>
  );
}

export default PreparationHeader;

import { CalendarClock, ChevronRight } from "lucide-react";

import { formatInterviewDate, parseInterviewDate } from "../../interviewDates";
import EmptyState from "../ui/EmptyState";

const MAX_SHOWN = 4;

// The date block shows the day; the row adds the time (or the stored text
// when the date cannot be read).
function timeText(value) {
  const parsed = parseInterviewDate(value);

  if (!parsed) {
    return formatInterviewDate(value);
  }

  return parsed.hasTime
    ? parsed.date.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" })
    : "Time not set";
}

function DateBlock({ value }) {
  const parsed = parseInterviewDate(value);

  if (!parsed) {
    return (
      <span className="date-block is-unknown" aria-hidden="true">
        <CalendarClock size={18} />
      </span>
    );
  }

  return (
    <span className="date-block" aria-hidden="true">
      <span className="date-block-month">{parsed.date.toLocaleDateString(undefined, { month: "short" })}</span>
      <span className="date-block-day">{parsed.date.getDate()}</span>
    </span>
  );
}

// The next scheduled interviews (already sorted by the backend).
function UpcomingInterviews({ interviews, onOpen }) {
  const list = Array.isArray(interviews) ? interviews : [];

  if (list.length === 0) {
    return (
      <EmptyState
        compact
        icon={CalendarClock}
        title="No upcoming interviews"
        description="When you schedule an interview on an application, it appears here."
      />
    );
  }

  return (
    <ul className="item-list">
      {list.slice(0, MAX_SHOWN).map((interview) => (
        <li key={interview.id}>
          <button type="button" className="item-row" onClick={onOpen}>
            <DateBlock value={interview.interview_date} />
            <span className="item-main">
              <span className="item-title">{interview.title}</span>
              <span className="item-meta">
                {interview.company} · {timeText(interview.interview_date)}
              </span>
            </span>
            <ChevronRight className="item-chevron" size={16} aria-hidden="true" />
          </button>
        </li>
      ))}
      {list.length > MAX_SHOWN && (
        <li className="item-more">+{list.length - MAX_SHOWN} more on the Interviews page</li>
      )}
    </ul>
  );
}

export default UpcomingInterviews;

import { Briefcase, CalendarClock, ChevronRight, Search, UserRound } from "lucide-react";

// Shortcuts to the pages where the work happens. Each one only opens a
// page - nothing is submitted, sent or analyzed from here.
const ACTIONS = [
  { page: "discover", icon: Search, label: "Discover jobs", description: "Search live listings that match your preferences" },
  { page: "applications", icon: Briefcase, label: "Review applications", description: "Update statuses, notes and dates" },
  { page: "interviews", icon: CalendarClock, label: "Prepare for interviews", description: "See your schedule and prep notes" },
  { page: "profile", icon: UserRound, label: "Update profile & resume", description: "Keep your details and skills current" },
];

function QuickActions({ onNavigate }) {
  return (
    <ul className="item-list">
      {ACTIONS.map(({ page, icon: Icon, label, description }) => (
        <li key={page}>
          <button type="button" className="item-row" onClick={() => onNavigate(page)}>
            <span className="action-icon" aria-hidden="true">
              <Icon size={18} />
            </span>
            <span className="item-main">
              <span className="item-title">{label}</span>
              <span className="item-meta">{description}</span>
            </span>
            <ChevronRight className="item-chevron" size={16} aria-hidden="true" />
          </button>
        </li>
      ))}
    </ul>
  );
}

export default QuickActions;

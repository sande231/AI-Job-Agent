import {
  Briefcase,
  CalendarClock,
  LayoutDashboard,
  Search,
  UserRound,
} from "lucide-react";

// The five real pages. Nothing here is a placeholder: every item opens a
// working page.
export const NAV_ITEMS = [
  { id: "dashboard", label: "Dashboard", shortLabel: "Home", icon: LayoutDashboard },
  { id: "discover", label: "Discover Jobs", shortLabel: "Discover", icon: Search },
  { id: "applications", label: "Applications", shortLabel: "Applications", icon: Briefcase },
  { id: "interviews", label: "Interviews", shortLabel: "Interviews", icon: CalendarClock },
  { id: "profile", label: "Profile & Resume", shortLabel: "Profile", icon: UserRound },
];

const TITLES = {
  dashboard: "Dashboard",
  discover: "Discover Jobs",
  applications: "Applications",
  interviews: "Interviews",
  profile: "Profile & Resume",
  "job-details": "Job details",
  preparation: "Prepare application",
  "interview-prep": "Interview preparation",
};

export function pageTitle(page) {
  return TITLES[page] || "Dashboard";
}

// Phase 3G.1: the short form for narrow phones ("Discover Jobs" was cut
// to "Discover J..." at 320-390 px).
const SHORT_TITLES = { discover: "Discover", profile: "Profile", preparation: "Prepare", "interview-prep": "Interview prep" };

export function shortPageTitle(title) {
  const page = Object.keys(TITLES).find((key) => TITLES[key] === title);
  return SHORT_TITLES[page] || title;
}

// The menu item to highlight. Job details belongs to the page it was
// opened from.
export function activeNavItem(page, detailsOrigin) {
  if (page === "job-details") {
    if (detailsOrigin === "preparation") return "applications";
    if (detailsOrigin === "interview-prep") return "interviews";
    return NAV_ITEMS.some((item) => item.id === detailsOrigin) ? detailsOrigin : "discover";
  }

  if (page === "preparation") {
    return "applications";
  }

  if (page === "interview-prep") {
    return "interviews";
  }

  return NAV_ITEMS.some((item) => item.id === page) ? page : "dashboard";
}

// Remembered between visits (a UI preference, nothing personal).
export const SIDEBAR_STORAGE_KEY = "jobAgent.sidebarCollapsed";

export function readSidebarCollapsed(storage) {
  try {
    return storage?.getItem(SIDEBAR_STORAGE_KEY) === "true";
  } catch {
    return false;
  }
}

export function writeSidebarCollapsed(storage, collapsed) {
  try {
    storage?.setItem(SIDEBAR_STORAGE_KEY, collapsed ? "true" : "false");
  } catch {
    // Storage can be unavailable (private mode): the choice just isn't kept.
  }
}

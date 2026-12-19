import { Menu, RefreshCw } from "lucide-react";

import Avatar from "../ui/Avatar";
import Button from "../ui/Button";
import BrandMark from "./BrandMark";
import { shortPageTitle } from "./navigation";
import { useConnectionState } from "./useConnectionState";

// The bar above every page: page title, optional page actions, Refresh
// (reloads the current page's data) and a shortcut to the profile.
// Below 1024px it also holds the menu button and the brand mark.
function TopHeader({
  title,
  actions,
  onRefresh,
  onOpenProfile,
  onOpenMenu,
  menuOpen,
  menuButtonRef,
  profileName,
}) {
  const connection = useConnectionState();

  return (
    <header className="topbar">
      <div className="topbar-start">
        <button
          type="button"
          ref={menuButtonRef}
          className="topbar-menu-button"
          data-testid="mobile-menu-button"
          onClick={onOpenMenu}
          aria-expanded={menuOpen}
          aria-controls="mobile-drawer"
          aria-label="Open navigation menu"
        >
          <Menu size={20} aria-hidden="true" />
        </button>

        <BrandMark size={28} className="topbar-brand" />

        {shortPageTitle(title) === title ? (
          <p className="topbar-title">{title}</p>
        ) : (
          <p className="topbar-title">
            <span className="topbar-title-full">{title}</span>
            {/* Phase 3G.1: narrow phones show the short form (one of the two is hidden by CSS, so it is read once). */}
            <span className="topbar-title-short">{shortPageTitle(title)}</span>
          </p>
        )}

        {/* Phones and tablets: shown only when there is a problem (the
            desktop sidebar always shows the full status). */}
        {connection === "disconnected" && (
          <span className="topbar-connection" role="status" title="Backend not reachable">
            <span className="connection-dot" aria-hidden="true" />
            Offline
            <span className="sr-only"> - backend not reachable</span>
          </span>
        )}
      </div>

      <div className="topbar-actions">
        {actions}

        <Button
          variant="ghost"
          icon={RefreshCw}
          onClick={onRefresh}
          data-testid="header-refresh"
          className="topbar-refresh"
          title="Reload this page's data"
        >
          <span className="topbar-refresh-label">Refresh</span>
        </Button>

        <button
          type="button"
          className="topbar-profile"
          onClick={onOpenProfile}
          aria-label={`Open Profile & Resume${profileName ? ` (${profileName})` : ""}`}
          title="Profile & Resume"
        >
          <Avatar name={profileName} size={32} />
        </button>
      </div>
    </header>
  );
}

export default TopHeader;

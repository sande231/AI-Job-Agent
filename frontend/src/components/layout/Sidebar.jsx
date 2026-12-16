import { PanelLeftClose, PanelLeftOpen } from "lucide-react";

import Avatar from "../ui/Avatar";
import BrandMark from "./BrandMark";
import LiveConnectionStatus from "./ConnectionStatus";
import { NAV_ITEMS } from "./navigation";

// Desktop sidebar (hidden below 1024px, where the mobile header, drawer
// and bottom navigation take over). Collapsed = icons only, with a
// tooltip on hover and keyboard focus.
function Sidebar({ activeItem, onNavigate, collapsed, onToggleCollapsed, profileName }) {
  return (
    <aside
      className={`sidebar${collapsed ? " is-collapsed" : ""}`}
      aria-label="Main"
    >
      <div className="sidebar-brand">
        <BrandMark size={32} />
        <span className="sidebar-brand-text">
          <span className="sidebar-brand-name">AI Job Agent</span>
          <span className="sidebar-brand-tagline">Career assistant</span>
        </span>
      </div>

      <nav className="sidebar-nav" aria-label="Main navigation" id="sidebar-navigation">
        <ul>
          {NAV_ITEMS.map(({ id, label, icon: Icon }) => {
            const active = activeItem === id;

            return (
              <li key={id}>
                <button
                  type="button"
                  className={`nav-item${active ? " is-active" : ""}`}
                  aria-current={active ? "page" : undefined}
                  onClick={() => onNavigate(id)}
                >
                  <Icon className="nav-icon" size={20} aria-hidden="true" />
                  <span className="nav-label">{label}</span>
                  {collapsed && (
                    <span className="nav-tooltip" aria-hidden="true">
                      {label}
                    </span>
                  )}
                </button>
              </li>
            );
          })}
        </ul>
      </nav>

      <div className="sidebar-footer">
        <LiveConnectionStatus variant="sidebar" compact={collapsed} />

        <button
          type="button"
          className={`sidebar-profile${activeItem === "profile" ? " is-active" : ""}`}
          onClick={() => onNavigate("profile")}
          aria-label={`Open Profile & Resume${profileName ? ` (${profileName})` : ""}`}
        >
          <Avatar name={profileName} size={32} />
          <span className="sidebar-profile-text">
            <span className="sidebar-profile-name">{profileName || "Your profile"}</span>
            <span className="sidebar-profile-hint">Profile &amp; resume</span>
          </span>
          {collapsed && (
            <span className="nav-tooltip" aria-hidden="true">
              {profileName || "Your profile"}
            </span>
          )}
        </button>

        <button
          type="button"
          className="sidebar-collapse"
          data-testid="sidebar-collapse"
          onClick={onToggleCollapsed}
          aria-expanded={!collapsed}
          aria-controls="sidebar-navigation"
        >
          {collapsed ? (
            <PanelLeftOpen size={18} aria-hidden="true" />
          ) : (
            <PanelLeftClose size={18} aria-hidden="true" />
          )}
          <span className={collapsed ? "sr-only" : "sidebar-collapse-text"}>
            {collapsed ? "Expand sidebar" : "Collapse sidebar"}
          </span>
          {collapsed && (
            <span className="nav-tooltip" aria-hidden="true">
              Expand sidebar
            </span>
          )}
        </button>
      </div>
    </aside>
  );
}

export default Sidebar;

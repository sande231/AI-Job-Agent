import { useEffect, useRef } from "react";
import { X } from "lucide-react";

import Avatar from "../ui/Avatar";
import BrandMark from "./BrandMark";
import LiveConnectionStatus from "./ConnectionStatus";
import { NAV_ITEMS } from "./navigation";

// Phones: a bottom bar with the five pages.
export function BottomNavigation({ activeItem, onNavigate }) {
  return (
    <nav className="bottom-nav" aria-label="Main navigation (bottom)">
      <ul>
        {NAV_ITEMS.map(({ id, shortLabel, label, icon: Icon }) => {
          const active = activeItem === id;

          return (
            <li key={id}>
              <button
                type="button"
                className={`bottom-nav-item${active ? " is-active" : ""}`}
                aria-current={active ? "page" : undefined}
                aria-label={label}
                onClick={() => onNavigate(id)}
              >
                <Icon size={20} aria-hidden="true" />
                <span aria-hidden="true">{shortLabel}</span>
              </button>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}

const FOCUSABLE = 'button:not([disabled]), [href], input, select, textarea, [tabindex]:not([tabindex="-1"])';

// Phones and tablets: the full menu in a drawer. Escape, the close
// button or a tap outside closes it; focus stays inside while open and
// returns to the menu button afterwards.
export function MobileDrawer({ open, onClose, activeItem, onNavigate, profileName, returnFocusRef }) {
  const panelRef = useRef(null);
  const closeRef = useRef(null);

  useEffect(() => {
    if (!open) {
      return undefined;
    }

    const returnTo = returnFocusRef?.current;
    closeRef.current?.focus();
    document.body.classList.add("drawer-open");

    const onKeyDown = (event) => {
      if (event.key === "Escape") {
        event.preventDefault();
        onClose();
        return;
      }

      if (event.key !== "Tab" || !panelRef.current) {
        return;
      }

      const items = [...panelRef.current.querySelectorAll(FOCUSABLE)];
      const first = items[0];
      const last = items[items.length - 1];

      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    };

    document.addEventListener("keydown", onKeyDown);

    return () => {
      document.removeEventListener("keydown", onKeyDown);
      document.body.classList.remove("drawer-open");
      returnTo?.focus();
    };
  }, [open, onClose, returnFocusRef]);

  if (!open) {
    return null;
  }

  const go = (id) => {
    onClose();
    onNavigate(id);
  };

  return (
    <div className="drawer-root">
      <div className="drawer-backdrop" onClick={onClose} aria-hidden="true" />
      <div
        className="drawer-panel"
        id="mobile-drawer"
        role="dialog"
        aria-modal="true"
        aria-label="Navigation menu"
        ref={panelRef}
      >
        <div className="drawer-header">
          <span className="drawer-brand">
            <BrandMark size={28} />
            <span>AI Job Agent</span>
          </span>
          <button
            type="button"
            ref={closeRef}
            className="drawer-close"
            onClick={onClose}
            aria-label="Close navigation menu"
          >
            <X size={20} aria-hidden="true" />
          </button>
        </div>

        <nav aria-label="Main navigation (menu)">
          <ul className="drawer-nav">
            {NAV_ITEMS.map(({ id, label, icon: Icon }) => {
              const active = activeItem === id;

              return (
                <li key={id}>
                  <button
                    type="button"
                    className={`drawer-item${active ? " is-active" : ""}`}
                    aria-current={active ? "page" : undefined}
                    onClick={() => go(id)}
                  >
                    <Icon size={20} aria-hidden="true" />
                    {label}
                  </button>
                </li>
              );
            })}
          </ul>
        </nav>

        <div className="drawer-footer">
          <button type="button" className="drawer-profile" onClick={() => go("profile")}>
            <Avatar name={profileName} size={36} />
            <span>
              <span className="drawer-profile-name">{profileName || "Your profile"}</span>
              <span className="drawer-profile-hint">Profile &amp; resume</span>
            </span>
          </button>
          <LiveConnectionStatus variant="light" />
        </div>
      </div>
    </div>
  );
}

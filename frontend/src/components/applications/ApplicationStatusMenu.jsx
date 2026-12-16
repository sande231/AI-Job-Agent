import { useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import { ExternalLink, MoreHorizontal, PanelRightOpen, Trash2 } from "lucide-react";

import { moveOptions } from "../../applications";
import { safeLink } from "../../profile";
import { statusTone } from "../../ui";

// "More actions" for one application: open details, move to another
// status, open the original posting, delete. This is also the keyboard
// and touch alternative to dragging cards on the board. Moves the
// backend would refuse are listed as disabled, with the reason.
//
// Keyboard: Enter/Space/ArrowDown opens; arrows, Home and End move;
// Escape or Tab closes and returns focus to the button.
function ApplicationStatusMenu({ application, busy = false, onOpen, onMove, onDelete, label }) {
  const [open, setOpen] = useState(false);
  const buttonRef = useRef(null);
  const menuRef = useRef(null);
  const menuId = useId();
  const link = safeLink(application.job_url);
  const name = application.title || "Untitled position";

  const close = (focusButton = true) => {
    setOpen(false);
    if (focusButton) buttonRef.current?.focus();
  };

  // Place the menu next to its button (fixed, so table and board
  // scrolling never clip it), above the button when there is no room.
  // Returns false when the button is no longer on screen.
  const place = () => {
    const menuEl = menuRef.current;
    const buttonEl = buttonRef.current;

    if (!menuEl || !buttonEl) {
      return false;
    }

    const button = buttonEl.getBoundingClientRect();
    const menu = menuEl.getBoundingClientRect();

    if (button.bottom < 0 || button.top > window.innerHeight || button.right < 0 || button.left > window.innerWidth) {
      return false;
    }

    const below = window.innerHeight - button.bottom;
    const top = below >= menu.height + 8 || button.top < menu.height + 8 ? button.bottom + 4 : button.top - menu.height - 4;
    const left = Math.min(Math.max(8, button.right - menu.width), window.innerWidth - menu.width - 8);

    Object.assign(menuEl.style, { top: `${Math.max(8, top)}px`, left: `${left}px`, visibility: "visible" });
    return true;
  };

  const placeRef = useRef(place);

  useEffect(() => {
    placeRef.current = place;
  });

  useLayoutEffect(() => {
    if (!open) {
      return;
    }

    placeRef.current();
    menuRef.current?.querySelector('[role="menuitem"]:not([aria-disabled="true"])')?.focus({ preventScroll: true });
  }, [open]);

  useEffect(() => {
    if (!open) {
      return undefined;
    }

    const onPointer = (event) => {
      if (!menuRef.current?.contains(event.target) && !buttonRef.current?.contains(event.target)) {
        setOpen(false);
      }
    };
    // Scrolling the page, table or board moves the menu with its button;
    // it closes only when the button has left the screen.
    const onScroll = (event) => {
      if (menuRef.current?.contains(event.target)) return;
      if (!placeRef.current()) setOpen(false);
    };

    document.addEventListener("pointerdown", onPointer);
    window.addEventListener("scroll", onScroll, true);
    window.addEventListener("resize", onScroll);

    return () => {
      document.removeEventListener("pointerdown", onPointer);
      window.removeEventListener("scroll", onScroll, true);
      window.removeEventListener("resize", onScroll);
    };
  }, [open]);

  const items = () => [...(menuRef.current?.querySelectorAll('[role="menuitem"]') || [])];

  const onMenuKeyDown = (event) => {
    const list = items();
    const index = list.indexOf(document.activeElement);

    if (event.key === "Escape") {
      event.preventDefault();
      event.stopPropagation();
      close();
    } else if (event.key === "Tab") {
      close(false);
    } else if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      const step = event.key === "ArrowDown" ? 1 : -1;
      list[(index + step + list.length) % list.length]?.focus();
    } else if (event.key === "Home" || event.key === "End") {
      event.preventDefault();
      (event.key === "Home" ? list[0] : list[list.length - 1])?.focus();
    }
  };

  const choose = (action) => (event) => {
    event.stopPropagation();
    close();
    action();
  };

  const options = moveOptions(application);

  return (
    <span className="app-menu" onClick={(event) => event.stopPropagation()}>
      <button
        ref={buttonRef}
        type="button"
        className="app-menu-button"
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={open ? menuId : undefined}
        disabled={busy}
        onClick={() => (open ? close() : setOpen(true))}
        onKeyDown={(event) => {
          if (event.key === "ArrowDown" && !open) {
            event.preventDefault();
            setOpen(true);
          }
        }}
      >
        <MoreHorizontal size={18} aria-hidden="true" />
        <span className="sr-only">{label || `Actions for ${name}`}</span>
      </button>

      {open && (
        <div
          ref={menuRef}
          id={menuId}
          className="app-menu-popover"
          role="menu"
          aria-label={`Actions for ${name}`}
          style={{ visibility: "hidden", top: 0, left: 0 }}
          onKeyDown={onMenuKeyDown}
        >
          {onOpen && (
            <button type="button" role="menuitem" tabIndex={-1} className="app-menu-item" onClick={choose(onOpen)}>
              <PanelRightOpen size={16} aria-hidden="true" />
              Open details
            </button>
          )}

          <div className="app-menu-group" role="group" aria-label="Move to">
            <p className="app-menu-heading" aria-hidden="true">
              Move to
            </p>
            {options.map((option) => (
              <button
                key={option.status}
                type="button"
                role="menuitem"
                tabIndex={-1}
                className="app-menu-item"
                aria-disabled={option.disabled || undefined}
                title={option.reason || undefined}
                onClick={option.disabled ? (event) => event.stopPropagation() : choose(() => onMove(option.status))}
              >
                <span className={`app-menu-dot tone-${statusTone(option.status)}`} aria-hidden="true" />
                <span className="app-menu-text">
                  {option.status}
                  {option.needsDialog && !option.disabled && <span className="sr-only"> (asks to confirm)</span>}
                  {option.disabled && <span className="app-menu-reason">Mark as Applied first</span>}
                </span>
              </button>
            ))}
          </div>

          {link && (
            <a href={link} target="_blank" rel="noreferrer" role="menuitem" tabIndex={-1} className="app-menu-item" onClick={() => close(false)}>
              <ExternalLink size={16} aria-hidden="true" />
              Open original posting
              <span className="sr-only"> (opens in a new tab)</span>
            </a>
          )}

          {onDelete && (
            <button type="button" role="menuitem" tabIndex={-1} className="app-menu-item is-danger" onClick={choose(onDelete)}>
              <Trash2 size={16} aria-hidden="true" />
              Delete...
            </button>
          )}
        </div>
      )}
    </span>
  );
}

export default ApplicationStatusMenu;

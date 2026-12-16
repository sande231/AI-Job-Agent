// Focus handling for a modal dialog (filters drawer): focus moves into
// it, Tab stays inside, Escape closes it, and focus returns to the
// element that opened it. Dialogs can be stacked (a confirmation over
// a details drawer): only the topmost one reacts to Escape and Tab.
import { useEffect, useRef } from "react";

const openDialogs = [];

export function isTopDialog(panel) {
  return openDialogs[openDialogs.length - 1] === panel;
}

const FOCUSABLE =
  'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

export function useDialogFocus(open, panelRef, onClose) {
  // The latest onClose, without re-running the effect (which would move
  // focus back to the first control on every render).
  const closeRef = useRef(onClose);

  useEffect(() => {
    closeRef.current = onClose;
  });

  useEffect(() => {
    if (!open || !panelRef.current) {
      return undefined;
    }

    const panel = panelRef.current;
    const opener = document.activeElement;
    const focusables = () => [...panel.querySelectorAll(FOCUSABLE)].filter((el) => el.offsetParent !== null);

    (panel.querySelector("[data-autofocus]") || focusables()[0] || panel).focus();
    document.body.classList.add("drawer-open");
    openDialogs.push(panel);

    const onKeyDown = (event) => {
      if (!isTopDialog(panel)) {
        return;
      }

      if (event.key === "Escape") {
        event.preventDefault();
        closeRef.current();
        return;
      }

      if (event.key !== "Tab") {
        return;
      }

      const items = focusables();

      if (items.length === 0) {
        event.preventDefault();
        return;
      }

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
      openDialogs.splice(openDialogs.indexOf(panel), 1);

      if (openDialogs.length === 0) {
        document.body.classList.remove("drawer-open");
      }

      if (opener && typeof opener.focus === "function") {
        opener.focus();
      }
    };
  }, [open, panelRef]);
}

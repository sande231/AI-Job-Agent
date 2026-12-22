import { useId, useRef } from "react";
import { AlertTriangle } from "lucide-react";

import { useDialogFocus } from "../../useDialogFocus";
import Button from "./Button";

// An in-app confirmation (replaces window.confirm): focus moves in,
// Escape or Cancel closes it, focus returns to where it was. The
// confirm button is never the default focus for destructive actions.
function ConfirmDialog({
  open,
  title,
  message,
  confirmLabel = "Confirm",
  cancelLabel = "Cancel",
  tone = "default",
  busy = false,
  confirmDisabled = false,
  error = "",
  onConfirm,
  onCancel,
  children,
}) {
  const panelRef = useRef(null);
  const titleId = useId();
  const textId = useId();
  useDialogFocus(open, panelRef, () => {
    if (!busy) onCancel();
  });

  if (!open) {
    return null;
  }

  return (
    <div className="confirm-root">
      <div className="confirm-backdrop" aria-hidden="true" onClick={busy ? undefined : onCancel} />
      <div
        ref={panelRef}
        className={`confirm-dialog tone-${tone}`}
        role="alertdialog"
        aria-modal="true"
        aria-labelledby={titleId}
        aria-describedby={message ? textId : undefined}
        tabIndex={-1}
      >
        <h2 id={titleId} className="confirm-title">
          {tone === "danger" && <AlertTriangle size={18} aria-hidden="true" />}
          {title}
        </h2>
        {message && (
          <p id={textId} className="confirm-message">
            {message}
          </p>
        )}
        {children}
        {error && (
          <p className="detail-notice tone-error" role="alert">
            <AlertTriangle size={16} aria-hidden="true" />
            {error}
          </p>
        )}
        <div className="confirm-actions">
          <Button variant="ghost" onClick={onCancel} disabled={busy} data-autofocus>
            {cancelLabel}
          </Button>
          {/* Phase 4D: without onConfirm it is a message with one Close button. */}
          {onConfirm && (
            <Button variant={tone === "danger" ? "danger" : "primary"} onClick={onConfirm} disabled={busy || confirmDisabled}>
              {busy ? "Saving..." : confirmLabel}
            </Button>
          )}
        </div>
      </div>
    </div>
  );
}

export default ConfirmDialog;

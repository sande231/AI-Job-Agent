import { useId, useState } from "react";

/**
 * A titled panel. On wide screens it is always open. On narrow screens
 * (collapsible) it starts closed and shows a one-line summary, so long
 * cards stay short; the user opens it with the title button.
 *
 * Closing only hides the content: drafts live in the parent's state.
 */
function CollapsiblePanel({
  title,
  summary,
  collapsible = false,
  className = "application-panel",
  children,
}) {
  const [open, setOpen] = useState(false);
  const contentId = useId();

  if (!collapsible) {
    return (
      <div className={className}>
        <h3>{title}</h3>
        {children}
      </div>
    );
  }

  return (
    <div className={`${className} collapsible-panel${open ? " open" : ""}`}>
      <h3 className="collapsible-heading">
        <button
          type="button"
          className="collapsible-toggle"
          aria-expanded={open}
          aria-controls={contentId}
          onClick={() => setOpen((value) => !value)}
        >
          <span className="collapsible-title">{title}</span>
          {!open && summary && (
            <span className="collapsible-summary">{summary}</span>
          )}
          <span className="collapsible-icon" aria-hidden="true">
            {open ? "−" : "+"}
          </span>
        </button>
      </h3>

      <div id={contentId} hidden={!open}>
        {children}
      </div>
    </div>
  );
}

export default CollapsiblePanel;

import { useId, useState } from "react";
import { ChevronDown } from "lucide-react";

// A titled section of a details panel. With `collapsible` (phones) the
// title is a button that shows or hides the content; the content stays
// mounted, so nothing typed in it is lost while it is closed.
// summaryTone: "warning" (e.g. "1 conflict") or "neutral" (a plain count).
function DetailSection({
  title,
  icon: Icon,
  children,
  actions,
  collapsible = false,
  defaultOpen = true,
  summary = "",
  summaryTone = "warning",
  id,
}) {
  const headingId = useId();
  const contentId = useId();
  const [open, setOpen] = useState(defaultOpen);
  const shown = !collapsible || open;

  return (
    <section className={`jd-section${collapsible ? " is-collapsible" : ""}`} aria-labelledby={headingId} id={id}>
      <div className="jd-section-header">
        <h3 id={headingId} className="jd-section-title">
          {collapsible ? (
            <button
              type="button"
              className="jd-section-toggle"
              aria-expanded={open}
              aria-controls={contentId}
              onClick={() => setOpen((value) => !value)}
            >
              {Icon && <Icon size={18} aria-hidden="true" />}
              <span>{title}</span>
              {!open && summary && <span className={`jd-section-summary${summaryTone === "neutral" ? " is-neutral" : ""}`}>{summary}</span>}
              <ChevronDown size={18} aria-hidden="true" className={`jd-section-chevron${open ? " is-open" : ""}`} />
            </button>
          ) : (
            <>
              {Icon && <Icon size={18} aria-hidden="true" />}
              {title}
            </>
          )}
        </h3>
        {shown && actions}
      </div>
      <div id={contentId} hidden={!shown}>
        {children}
      </div>
    </section>
  );
}

export default DetailSection;

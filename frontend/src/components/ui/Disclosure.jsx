import { useId, useState } from "react";
import { ChevronDown } from "lucide-react";

// A titled section that opens and closes (button + region). Closing only
// hides the content; nothing inside is reset or reloaded.
function Disclosure({ title, summary, defaultOpen = false, className = "", headingLevel = 4, children }) {
  const [open, setOpen] = useState(defaultOpen);
  const id = useId();
  const Heading = `h${headingLevel}`;

  return (
    <div className={`disclosure${open ? " is-open" : ""}${className ? ` ${className}` : ""}`}>
      <Heading className="disclosure-heading">
        <button type="button" className="disclosure-toggle" aria-expanded={open} aria-controls={id} onClick={() => setOpen((value) => !value)}>
          <span className="disclosure-title">{title}</span>
          {summary && <span className="disclosure-summary">{summary}</span>}
          <ChevronDown size={16} aria-hidden="true" className="disclosure-icon" />
        </button>
      </Heading>
      <div id={id} className="disclosure-body" hidden={!open}>
        {children}
      </div>
    </div>
  );
}

export default Disclosure;

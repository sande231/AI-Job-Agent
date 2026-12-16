import { useId, useState } from "react";
import { ExternalLink, Info } from "lucide-react";

import { LONG_DESCRIPTION, descriptionBlocks } from "../../discovery";
import { safeLink } from "../../profile";

// The description the source provided, as paragraphs and lists. Long
// text starts collapsed. A partial description is labelled as such.
function JobDescription({ text, partial, source, jobUrl }) {
  const [expanded, setExpanded] = useState(false);
  const bodyId = useId();
  const value = typeof text === "string" ? text.trim() : "";
  const blocks = descriptionBlocks(value);
  const long = value.length > LONG_DESCRIPTION;
  const link = safeLink(jobUrl);

  return (
    <div className="job-description">
      {partial && (
        <p className="detail-notice tone-info">
          <Info size={16} aria-hidden="true" />
          <span>
            {source || "This source"} shares only a short excerpt of the posting. Requirements, salary and benefits
            may be listed only on the original page.
            {link && (
              <>
                {" "}
                <a href={link} target="_blank" rel="noopener noreferrer">
                  Read the full posting
                  <ExternalLink size={13} aria-hidden="true" />
                  <span className="sr-only"> (opens in a new tab)</span>
                </a>
              </>
            )}
          </span>
        </p>
      )}

      {blocks.length === 0 ? (
        <p className="detail-muted">The source did not provide a description.</p>
      ) : (
        <>
          <div id={bodyId} className={`job-description-body${long && !expanded ? " is-collapsed" : ""}`}>
            {blocks.map((block, index) =>
              block.type === "ul" ? (
                <ul key={index}>
                  {block.items.map((item, itemIndex) => (
                    <li key={itemIndex}>{item}</li>
                  ))}
                </ul>
              ) : (
                <p key={index}>{block.text}</p>
              )
            )}
          </div>
          {long && (
            <button
              type="button"
              className="link-button"
              aria-expanded={expanded}
              aria-controls={bodyId}
              onClick={() => setExpanded((open) => !open)}
            >
              {expanded ? "Show less" : "Show full description"}
            </button>
          )}
        </>
      )}
    </div>
  );
}

export default JobDescription;

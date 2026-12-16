import { BookmarkPlus, Check, ExternalLink } from "lucide-react";

import { safeLink } from "../../profile";
import Button from "../ui/Button";

// View Original Job + Save to Applications (or the saved state).
// Saving never marks a job as Applied.
function JobActions({ jobUrl, save, canSave, onViewApplication, compact = false }) {
  const link = safeLink(jobUrl);
  const saved = Boolean(save?.result);

  return (
    <div className={`job-actions${compact ? " is-compact" : ""}`}>
      {link ? (
        <a className="btn btn-secondary btn-md" href={link} target="_blank" rel="noopener noreferrer">
          <ExternalLink className="btn-icon" size={18} aria-hidden="true" />
          View Original Job
          <span className="sr-only"> (opens in a new tab)</span>
        </a>
      ) : (
        <span className="detail-muted job-link-missing">No link to the original posting</span>
      )}

      {saved ? (
        <>
          <span className="saved-pill" role="status">
            <Check size={16} aria-hidden="true" />
            {save.result.already ? "Already in Applications" : "Saved to Applications"}
          </span>
          {onViewApplication && (
            <Button variant="primary" onClick={onViewApplication}>
              View Application
            </Button>
          )}
        </>
      ) : (
        canSave && (
          <Button variant="primary" icon={BookmarkPlus} onClick={save.run} disabled={save.busy}>
            {save.busy ? "Saving..." : "Save to Applications"}
          </Button>
        )
      )}
    </div>
  );
}

export default JobActions;

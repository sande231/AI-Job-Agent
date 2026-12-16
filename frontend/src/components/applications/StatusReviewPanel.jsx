import { useRef } from "react";
import { AlertTriangle, CheckCircle2, ListFilter, RefreshCw, X } from "lucide-react";

import { countLabel } from "../../text";
import { useDialogFocus } from "../../useDialogFocus";
import Button from "../ui/Button";
import StatusBadge from "../ui/StatusBadge";

// "Review statuses": a read-only check of saved records that may be
// wrong (for example jobs an older version marked Applied just because
// they were moved from Discover Jobs). Nothing is changed automatically;
// each record opens in its details panel, where the user decides.
function StatusReviewPanel({ open, review, onReload, onClose, onOpenApplication, onShowInList }) {
  const panelRef = useRef(null);
  useDialogFocus(open, panelRef, onClose);

  if (!open) {
    return null;
  }

  const data = review.data;
  const loading = review.status === "loading" || (review.status === "idle" && !data);

  return (
    <div className="filter-drawer-root">
      <div className="filter-drawer-backdrop" onClick={onClose} aria-hidden="true" />
      <div ref={panelRef} className="filter-drawer review-drawer" role="dialog" aria-modal="true" aria-labelledby="status-review-title" tabIndex={-1}>
        <div className="filter-drawer-header">
          <h2 id="status-review-title">Review statuses</h2>
          <Button variant="ghost" size="sm" iconOnly icon={X} onClick={onClose} data-autofocus>
            Close review
          </Button>
        </div>
        <div className="filter-drawer-body">
          <p className="detail-muted">
            Lists records whose saved status or dates may be wrong. This is a read-only check - nothing is changed automatically. Open a record to
            correct it yourself.
          </p>

          {review.error && (
            <p className="detail-notice tone-error" role="alert">
              <AlertTriangle size={16} aria-hidden="true" />
              Could not run the check: {review.error}
            </p>
          )}

          {loading && (
            <p className="detail-muted" role="status">
              Checking...
            </p>
          )}

          {data && (
            <>
              <p className="review-summary" role="status">
                {data.flagged === 0 ? (
                  <>
                    <CheckCircle2 size={16} aria-hidden="true" /> Checked {countLabel(data.checked, "application")}: nothing to review.
                  </>
                ) : (
                  <>
                    Checked {countLabel(data.checked, "application")}: {data.flagged} may need a correction.
                  </>
                )}
              </p>
              <ul className="review-list">
                {data.items.map((item) => (
                  <li key={item.application_id} className="review-item">
                    <div className="review-item-head">
                      <div>
                        <p className="review-item-title">{item.title || "Untitled position"}</p>
                        <p className="detail-muted">{item.company || "Company not provided"}</p>
                      </div>
                      <StatusBadge status={item.status} />
                    </div>
                    <ul className="review-issues">
                      {item.issues.map((issue) => (
                        <li key={issue.code}>
                          {issue.message} <em>{issue.suggestion}</em>
                        </li>
                      ))}
                    </ul>
                    <Button size="sm" variant="secondary" onClick={() => onOpenApplication(item.application_id)}>
                      Open record
                    </Button>
                  </li>
                ))}
              </ul>
            </>
          )}
        </div>
        <div className="filter-drawer-footer">
          <Button variant="ghost" icon={RefreshCw} onClick={onReload} disabled={review.status === "loading"}>
            Check again
          </Button>
          {data?.flagged > 0 && (
            <Button variant="primary" icon={ListFilter} onClick={onShowInList}>
              Show {data.flagged} in the list
            </Button>
          )}
        </div>
      </div>
    </div>
  );
}

export default StatusReviewPanel;

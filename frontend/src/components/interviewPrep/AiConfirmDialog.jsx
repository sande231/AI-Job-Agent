import { useEffect, useState } from "react";
import { ShieldCheck, Sparkles } from "lucide-react";

import { apiRequest, getErrorMessage } from "../../api";
import { aiRequestSummary, previewAiRequest, requestFromError } from "../../aiRequest";
import ConfirmDialog from "../ui/ConfirmDialog";

// Asked before every AI writing request (Phase 3G.1: one dialog for all
// six features). It shows, from the server's own preview, what is sent,
// what is never sent, the privacy choices applied and where the result
// goes - short first, the full lists behind "Details". The confirm button
// passes the preview's consent key on; it stays disabled until the
// preview has loaded, and if the preview fails nothing can be sent.
//
// `preview`: the body for POST /ai/requests/preview ({ feature, ... }).
// `error`: the caller's error text; `errorRequest`: the new description a
// 409 consent_outdated carried (shown instead of the old one).
function AiConfirmDialog({ open, title, purpose, preview, result, confirmLabel, busy, error, errorRequest, onConfirm, onCancel }) {
  const [state, setState] = useState({ loading: false, request: null, failure: "" });
  const previewKey = JSON.stringify(preview || null);

  // Fetched when the dialog opens, when its inputs change, and again after
  // a failed request (a 409 consent_outdated means what would be sent
  // changed: the next confirmation uses the new description and key).
  useEffect(() => {
    if (!open || !preview) return undefined;
    let active = true;
    setState({ loading: true, request: null, failure: "" });
    previewAiRequest(apiRequest, preview)
      .then((data) => active && setState({ loading: false, request: data.request, failure: "" }))
      .catch((failure) => active && setState({ loading: false, request: requestFromError(failure), failure: getErrorMessage(failure) }));
    return () => {
      active = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, previewKey, error]);

  const request = errorRequest || state.request;
  const summary = aiRequestSummary(request);
  const ready = Boolean(request?.consent_key) && !state.failure;
  // Also before the first fetch has started (the first render after opening).
  const loading = state.loading || (Boolean(open && preview) && !request && !state.failure && !error);

  return (
    <ConfirmDialog
      open={open}
      title={title}
      message={purpose}
      confirmLabel={loading ? "Checking what would be sent..." : confirmLabel}
      confirmDisabled={!ready}
      busy={busy}
      error={error || state.failure}
      onConfirm={() => ready && onConfirm(request.consent_key)}
      onCancel={onCancel}
    >
      <div className="iq-ai-confirm ai-request-summary" aria-busy={loading ? "true" : undefined}>
        <p className="iq-ai-cost">
          <Sparkles size={14} aria-hidden="true" /> {summary ? summary.cost : "Uses AI credits: one request, only when you confirm."}
        </p>
        {summary && (
          <>
            {summary.sent && <p className="ai-request-line">{summary.sent}</p>}
            {summary.privacy && (
              <p className="ai-request-line">
                <ShieldCheck size={14} aria-hidden="true" /> {summary.privacy}
              </p>
            )}
            {summary.storage && <p className="ai-request-line detail-muted">{summary.storage}</p>}
            <details className="ai-request-details">
              <summary>Details: what is sent and never sent</summary>
              <div className="iq-ai-lists">
                <div>
                  <h3>Sent to the AI</h3>
                  <ul>
                    {request.sent.map((line) => (
                      <li key={line}>{line}</li>
                    ))}
                  </ul>
                </div>
                <div>
                  <h3>Never sent</h3>
                  <ul>
                    {request.never_sent.map((line) => (
                      <li key={line}>{line}</li>
                    ))}
                  </ul>
                </div>
              </div>
              <p className="detail-muted">The job posting is sent as it is, so it may still name a skill you left out - that is the posting, not a claim about you.</p>
            </details>
          </>
        )}
        {result && <p className="detail-muted">{result}</p>}
      </div>
    </ConfirmDialog>
  );
}

export default AiConfirmDialog;

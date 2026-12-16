import { Sparkles } from "lucide-react";

import ConfirmDialog from "../ui/ConfirmDialog";

// Asked before every AI request in the interview workspace: what it
// does, that it may use AI credits, and exactly what is and is not sent.
function AiConfirmDialog({ open, title, purpose, sent, notSent, result, confirmLabel, busy, error, onConfirm, onCancel }) {
  return (
    <ConfirmDialog open={open} title={title} message={purpose} confirmLabel={confirmLabel} busy={busy} error={error} onConfirm={onConfirm} onCancel={onCancel}>
      <div className="iq-ai-confirm">
        <p className="iq-ai-cost">
          <Sparkles size={14} aria-hidden="true" /> Uses AI credits: one request, only now.
        </p>
        <div className="iq-ai-lists">
          <div>
            <h3>Sent to the AI</h3>
            <ul>
              {sent.map((line) => (
                <li key={line}>{line}</li>
              ))}
            </ul>
          </div>
          <div>
            <h3>Never sent</h3>
            <ul>
              {notSent.map((line) => (
                <li key={line}>{line}</li>
              ))}
            </ul>
          </div>
        </div>
        {result && <p className="detail-muted">{result}</p>}
      </div>
    </ConfirmDialog>
  );
}

export default AiConfirmDialog;

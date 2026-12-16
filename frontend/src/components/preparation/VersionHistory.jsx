import { useEffect, useId, useState } from "react";
import { AlertTriangle, ChevronDown, History, RotateCcw } from "lucide-react";

import { getErrorMessage } from "../../api";
import { formatTimestamp, outdatedText, versionSourceLabel } from "../../materials";
import Button from "../ui/Button";
import CopyButton from "../ui/CopyButton";

// Every saved version of a document, newest first. Loaded only when
// opened (free, no AI). Restoring makes a NEW version with the old text,
// so nothing in the history is ever lost.
function VersionHistory({ document, getDocument, editable, restoreBlocked = "", onRestore }) {
  const [open, setOpen] = useState(false);
  const [state, setState] = useState({ status: "idle", versions: [], error: "" });
  const [viewing, setViewing] = useState(null);
  const bodyId = useId();
  const revision = document?.revision;

  // (Re)load when opened and whenever the document changes.
  useEffect(() => {
    if (!open || !document) return undefined;
    let cancelled = false;
    getDocument(document.id)
      .then((detail) => {
        if (!cancelled) setState({ status: "ready", versions: detail.versions || [], error: "" });
      })
      .catch((error) => {
        if (!cancelled) setState({ status: "error", versions: [], error: getErrorMessage(error) });
      });
    return () => {
      cancelled = true;
    };
  }, [open, document, revision, getDocument]);

  if (!document) return null;

  return (
    <div className="prep-history">
      <button type="button" className="prep-history-toggle" aria-expanded={open} aria-controls={bodyId} onClick={() => setOpen(!open)}>
        <History size={16} aria-hidden="true" />
        <span>Version history</span>
        <span className="prep-history-count">
          {document.version_count} {document.version_count === 1 ? "version" : "versions"}
        </span>
        <ChevronDown size={16} aria-hidden="true" className="prep-history-chevron" />
      </button>

      <div id={bodyId} className="prep-history-body" hidden={!open}>
        {open && state.status !== "ready" && state.status !== "error" && <p className="prep-muted">Loading versions...</p>}
        {state.status === "error" && (
          <p className="detail-notice tone-warning" role="alert">
            <AlertTriangle size={16} aria-hidden="true" />
            <span>{state.error}</span>
          </p>
        )}
        {restoreBlocked && editable && state.status === "ready" && <p className="prep-muted">{restoreBlocked}</p>}
        {state.status === "ready" && (
          <ol className="prep-history-list">
            {state.versions.map((version) => {
              const current = version.version === document.current_version;
              const warning = outdatedText(version.outdated_reasons);
              return (
                <li key={version.version} className={current ? "is-current" : undefined}>
                  <div className="prep-history-row">
                    <span className="prep-history-title">
                      Version {version.version}
                      {current && <span className="prep-history-current">Current</span>}
                    </span>
                    <span className="prep-history-meta">
                      {versionSourceLabel(version)} · {formatTimestamp(version.updated_at)}
                      {warning && " · may need review"}
                    </span>
                    <span className="prep-history-actions">
                      <Button variant="ghost" size="sm" onClick={() => setViewing(viewing === version.version ? null : version.version)} aria-expanded={viewing === version.version}>
                        {viewing === version.version ? "Hide" : "View"}
                        <span className="sr-only"> version {version.version}</span>
                      </Button>
                      {editable && !current && (
                        <Button variant="secondary" size="sm" icon={RotateCcw} disabled={Boolean(restoreBlocked)} onClick={() => onRestore(version)}>
                          Restore
                          <span className="sr-only"> version {version.version}</span>
                        </Button>
                      )}
                    </span>
                  </div>
                  {viewing === version.version && (
                    <div className="prep-history-preview">
                      {warning && <p className="prep-muted">{warning}</p>}
                      <pre>{version.content}</pre>
                      <CopyButton text={version.content} what={`version ${version.version}`} />
                    </div>
                  )}
                </li>
              );
            })}
          </ol>
        )}
      </div>
    </div>
  );
}

export default VersionHistory;

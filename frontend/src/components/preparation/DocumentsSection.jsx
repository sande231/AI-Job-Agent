import { useEffect, useId, useState } from "react";
import { AlertCircle, AlertTriangle, CheckCircle2, Download, FilePlus2, FileText, PenLine, Trash2 } from "lucide-react";

import { getErrorMessage } from "../../api";
import { documentFileName, downloadText } from "../../documentExport";
import { DOC_TYPE_LABELS, countsText, formatTimestamp, leftOutSkillsText, materialStates, outdatedText, versionSourceLabel } from "../../materials";
import { unresolvedPlaceholders } from "../../text";
import { registerUnsaved } from "../../unsavedChanges";
import Button from "../ui/Button";
import ConfirmDialog from "../ui/ConfirmDialog";
import CopyButton from "../ui/CopyButton";
import { SkeletonBlock } from "../ui/LoadingSkeleton";
import MaterialStates from "./MaterialStates";
import PrepSection from "./PrepSection";
import VersionHistory from "./VersionHistory";

const ORDER = { cover_letter: 0, resume_suggestions: 1, answer: 2 };
const sortDocuments = (documents) => [...documents].sort((a, b) => ORDER[a.doc_type] - ORDER[b.doc_type] || a.title.localeCompare(b.title));

// One saved document: details, then (when opened) its text, editing as
// a new version, history and restore, download and delete.
function DocumentRow({ doc, application, materials, editable, open, onToggle, onOpenSection, exportSlot, editsRef }) {
  const editorId = useId();
  const [editing, setEditing] = useState(null); // {text, revision} or null
  const [busy, setBusy] = useState("");
  const [notice, setNotice] = useState(null);
  const [dialog, setDialog] = useState(null);
  const outdated = outdatedText(doc.current?.outdated_reasons);
  const leftOut = leftOutSkillsText(doc.current?.mentions_left_out_skills);
  const text = doc.current?.content ?? "";
  const dirty = editing !== null && editing.text !== text;

  useEffect(() => {
    const edits = editsRef?.current;
    if (dirty) edits?.add(doc.id);
    else edits?.delete(doc.id);
    const unregister = registerUnsaved(`document-${doc.id}`, () => dirty);
    return () => {
      unregister();
      edits?.delete(doc.id);
    };
  }, [doc.id, dirty, editsRef]);

  const act = async (kind, action, success) => {
    setBusy(kind);
    setNotice(null);
    try {
      await action();
      if (success) setNotice({ tone: "success", text: success });
      return true;
    } catch (error) {
      setNotice({
        tone: "error",
        text: error?.code === "document_conflict" ? "This document was changed elsewhere, so your text was not saved. Copy it, then reload the page." : getErrorMessage(error),
      });
      return false;
    } finally {
      setBusy("");
    }
  };

  const saveVersion = async () => {
    const ok = await act("save", () => materials.update(doc.id, { expected_revision: editing.revision, content: editing.text, new_version: true }), "Saved as a new version.");
    if (ok) setEditing(null);
  };

  const holes = unresolvedPlaceholders(text);
  const download = () => {
    downloadText(documentFileName(doc, application), text);
    setNotice({ tone: "success", text: "Plain-text file downloaded." });
  };
  // A document with [placeholders] is only downloaded after asking.
  const startDownload = () => (holes.length ? setDialog("placeholders") : download());

  return (
    <li className={`prep-doc${open ? " is-open" : ""}`} data-document={doc.id}>
      <div className="prep-doc-row">
        <FileText size={18} aria-hidden="true" className="prep-doc-icon" />
        <div className="prep-doc-main">
          <h3 className="prep-doc-title">
            <button type="button" className="prep-doc-open" aria-expanded={open} onClick={onToggle}>
              {doc.title}
            </button>
          </h3>
          <p className="prep-doc-meta">
            <span>{DOC_TYPE_LABELS[doc.doc_type]}</span>
            <span>
              Version {doc.current_version} of {doc.version_count}
            </span>
            <span>Updated {formatTimestamp(doc.updated_at)}</span>
          </p>
        </div>
        <span className={`status-badge tone-${doc.review_state === "reviewed" ? "success" : "warning"}`}>{doc.review_state === "reviewed" ? "Reviewed" : "Draft"}</span>
        {(outdated || leftOut) && (
          <span className="status-badge tone-warning" title={[outdated, leftOut].filter(Boolean).join(" ")}>
            <AlertTriangle size={12} aria-hidden="true" /> May need review
          </span>
        )}
      </div>

      {open && (
        <div className="prep-doc-body">
          <MaterialStates
            states={materialStates({
              saved: true,
              dirty,
              version: doc.current_version,
              outdatedReasons: doc.current?.outdated_reasons,
              leftOutSkills: doc.current?.mentions_left_out_skills,
            })}
          />
          {outdated && (
            <p className="detail-notice tone-warning">
              <AlertTriangle size={16} aria-hidden="true" />
              <span>{outdated}</span>
            </p>
          )}
          {leftOut && (
            <p className="detail-notice tone-warning">
              <AlertTriangle size={16} aria-hidden="true" />
              <span>{leftOut}</span>
            </p>
          )}

          {editing === null ? (
            <pre className="prep-doc-text">{text}</pre>
          ) : (
            <>
              <label htmlFor={editorId} className="prep-editor-label">
                Edit {doc.title}
              </label>
              <textarea id={editorId} className="prep-editor" rows={10} value={editing.text} onChange={(event) => setEditing({ ...editing, text: event.target.value })} />
              <p className="prep-editor-counts">{countsText(editing.text)}</p>
            </>
          )}
          <p className="prep-muted">
            Current: {versionSourceLabel(doc.current)} · {countsText(text)}
          </p>

          {notice && (
            <p className={`app-message tone-${notice.tone}`} role={notice.tone === "error" ? "alert" : "status"}>
              {notice.tone === "error" ? <AlertCircle size={16} aria-hidden="true" /> : <CheckCircle2 size={16} aria-hidden="true" />}
              <span>{notice.text}</span>
            </p>
          )}

          {editing === null ? (
            // Grouped so they wrap as units on phones: working on the
            // document, taking a copy out, and the one destructive action.
            <div className="prep-doc-actions">
              {editable && (
                <div className="prep-action-group" role="group" aria-label="Edit and review">
                  <Button variant="secondary" size="sm" icon={PenLine} onClick={() => setEditing({ text, revision: doc.revision })}>
                    Edit
                  </Button>
                  <Button
                    variant="secondary"
                    size="sm"
                    icon={CheckCircle2}
                    disabled={Boolean(busy)}
                    onClick={() => act("review", () => materials.update(doc.id, { expected_revision: doc.revision, review_state: doc.review_state === "reviewed" ? "draft" : "reviewed" }))}
                  >
                    {doc.review_state === "reviewed" ? "Mark as draft" : "Mark as reviewed"}
                  </Button>
                  {doc.doc_type === "cover_letter" && (
                    <Button variant="ghost" size="sm" onClick={() => onOpenSection("cover-letter")}>
                      Open in the cover letter editor
                    </Button>
                  )}
                  {doc.doc_type === "answer" && (
                    <Button variant="ghost" size="sm" onClick={() => onOpenSection("answers")}>
                      Open with the other answers
                    </Button>
                  )}
                </div>
              )}
              <div className="prep-action-group" role="group" aria-label="Copy and export">
                <CopyButton text={text} what={doc.title} variant="secondary" />
                <Button variant="secondary" size="sm" icon={Download} onClick={startDownload}>
                  Download .txt
                </Button>
                {exportSlot}
              </div>
              {editable && (
                <div className="prep-action-group is-danger" role="group" aria-label="Delete">
                  <Button variant="danger" size="sm" icon={Trash2} disabled={Boolean(busy)} onClick={() => setDialog("delete")}>
                    Delete
                  </Button>
                </div>
              )}
            </div>
          ) : (
            <div className="prep-actions">
              <Button variant="primary" size="sm" icon={FilePlus2} disabled={Boolean(busy) || !dirty || !editing.text.trim()} onClick={saveVersion}>
                {busy === "save" ? "Saving..." : "Save as new version"}
              </Button>
              <Button variant="ghost" size="sm" disabled={Boolean(busy)} onClick={() => (dirty ? setDialog("discard") : setEditing(null))}>
                Cancel
              </Button>
            </div>
          )}

          <VersionHistory
            document={doc}
            getDocument={materials.getDocument}
            editable={editable}
            restoreBlocked={dirty ? "Save or cancel your edit before restoring an older version." : ""}
            onRestore={(version) => setDialog({ type: "restore", version })}
          />
        </div>
      )}

      <ConfirmDialog
        open={dialog === "placeholders"}
        title="This document still has placeholders"
        message={`Replace these before you use it: ${holes.join(", ")}. Download anyway?`}
        confirmLabel="Download anyway"
        cancelLabel="Go back and edit"
        onConfirm={() => {
          setDialog(null);
          download();
        }}
        onCancel={() => setDialog(null)}
      />
      <ConfirmDialog
        open={dialog === "delete"}
        tone="danger"
        title={`Delete "${doc.title}"?`}
        message={`This removes the document and all ${doc.version_count} ${doc.version_count === 1 ? "version" : "versions"} from this application. It cannot be undone. Download or copy it first if you may need it.`}
        confirmLabel="Delete document"
        busy={busy === "delete"}
        error={dialog === "delete" && notice?.tone === "error" ? notice.text : ""}
        onConfirm={async () => {
          const ok = await act("delete", () => materials.remove(doc.id));
          if (ok) setDialog(null);
        }}
        onCancel={() => setDialog(null)}
      />
      <ConfirmDialog
        open={dialog?.type === "restore"}
        title={`Restore version ${dialog?.version?.version ?? ""}?`}
        message="Its text becomes a new current version. Nothing in the history is deleted."
        confirmLabel="Restore"
        onConfirm={async () => {
          const version = dialog.version;
          setDialog(null);
          await act("restore", () => materials.restore(doc.id, version.version, doc.revision), `Version ${version.version} restored as a new version.`);
        }}
        onCancel={() => setDialog(null)}
      />
      <ConfirmDialog
        open={dialog === "discard"}
        tone="danger"
        title="Discard your edit?"
        message="Your unsaved text will be lost."
        confirmLabel="Discard"
        onConfirm={() => {
          setEditing(null);
          setDialog(null);
        }}
        onCancel={() => setDialog(null)}
      />
    </li>
  );
}

// Every saved document of this application. Free: viewing, editing,
// copying, downloading. Documents of submitted applications stay
// viewable (read-only).
function DocumentsSection({ application, materials, editable, onOpenSection, renderExport = () => null, editsRef = null }) {
  const [openId, setOpenId] = useState(null);

  if (materials.status === "loading") {
    return (
      <PrepSection id="documents" title="Documents">
        <div role="status" aria-busy="true">
          <span className="sr-only">Loading saved documents...</span>
          <SkeletonBlock height={180} radius={10} />
        </div>
      </PrepSection>
    );
  }

  if (materials.status === "error") {
    return (
      <PrepSection id="documents" title="Documents">
        <p className="detail-notice tone-warning" role="alert">
          <AlertCircle size={16} aria-hidden="true" />
          <span>Saved documents could not be loaded: {materials.error}</span>
        </p>
        <Button variant="secondary" size="sm" onClick={materials.reload}>
          Try again
        </Button>
      </PrepSection>
    );
  }

  const documents = sortDocuments(materials.documents);

  return (
    <PrepSection
      id="documents"
      title="Documents"
      description={
        editable
          ? "Everything saved for this application, with every version. Nothing here is ever changed automatically."
          : "Documents saved for this application. They stay viewable after you apply."
      }
    >
      {documents.length === 0 ? (
        <div className="prep-empty">
          <p className="prep-empty-title">No documents saved yet.</p>
          <p className="prep-muted">
            {editable ? "Save a cover letter or an answer and it appears here." : "Nothing was saved while this application was being prepared."}
          </p>
          {editable && (
            <div className="prep-actions">
              <Button variant="secondary" size="sm" onClick={() => onOpenSection("cover-letter")}>
                Go to Cover letter
              </Button>
              <Button variant="ghost" size="sm" onClick={() => onOpenSection("answers")}>
                Go to AI application answers
              </Button>
            </div>
          )}
        </div>
      ) : (
        <ul className="prep-doc-list">
          {documents.map((doc) => (
            <DocumentRow
              key={doc.id}
              doc={doc}
              application={application}
              materials={materials}
              editable={editable}
              open={openId === doc.id}
              onToggle={() => setOpenId(openId === doc.id ? null : doc.id)}
              onOpenSection={onOpenSection}
              exportSlot={renderExport(doc)}
              editsRef={editsRef}
            />
          ))}
        </ul>
      )}
      <p className="prep-muted prep-private-footnote">Private answers are never documents: they are not saved, listed or exported.</p>
    </PrepSection>
  );
}

export default DocumentsSection;

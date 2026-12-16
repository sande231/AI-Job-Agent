import { useId } from "react";
import { AlertTriangle, CheckCircle2, Pencil } from "lucide-react";

import Button from "../ui/Button";

// Notes for one application. The draft lives in the details drawer
// (draft === null means not editing), so closing the drawer can ask
// before unsaved notes are lost. Kept in memory only.
function ApplicationNotes({ application, draft, onDraftChange, onSave, saving, error, saved }) {
  const id = useId();
  const stored = application.notes || "";
  const editing = draft !== null;
  const dirty = editing && draft !== stored;

  if (!editing) {
    return (
      <div className="app-notes">
        {stored.trim() ? <p className="app-notes-text">{stored}</p> : <p className="detail-muted">No notes yet.</p>}
        {saved && (
          <p className="inline-status tone-success" role="status">
            <CheckCircle2 size={15} aria-hidden="true" />
            Notes saved.
          </p>
        )}
        <Button size="sm" variant="secondary" icon={Pencil} onClick={() => onDraftChange(stored)} data-notes-edit>
          {stored.trim() ? "Edit notes" : "Add notes"}
        </Button>
      </div>
    );
  }

  return (
    <div className="app-notes">
      <label className="sr-only" htmlFor={id}>
        Notes
      </label>
      <textarea
        id={id}
        className="field-input app-notes-input"
        value={draft}
        rows={6}
        placeholder="Contacts, follow-ups, what you sent, what to ask..."
        onChange={(event) => onDraftChange(event.target.value)}
        aria-describedby={`${id}-state`}
        disabled={saving}
        data-notes-input
      />
      <div className="app-notes-actions">
        <span id={`${id}-state`} className={`app-notes-state${dirty ? " is-dirty" : ""}`}>
          {saving ? "Saving..." : dirty ? "Unsaved changes" : "No changes"}
        </span>
        <Button size="sm" variant="ghost" onClick={() => onDraftChange(null)} disabled={saving}>
          Cancel
        </Button>
        <Button size="sm" variant="primary" onClick={() => onSave(draft)} disabled={saving || !dirty}>
          {saving ? "Saving..." : "Save notes"}
        </Button>
      </div>
      {error && (
        <p className="detail-notice tone-error" role="alert">
          <AlertTriangle size={16} aria-hidden="true" />
          Notes were not saved: {error}
        </p>
      )}
    </div>
  );
}

export default ApplicationNotes;

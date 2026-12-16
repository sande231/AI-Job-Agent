import { useEffect, useId, useState } from "react";
import { ArrowDown, ArrowUp, ChevronDown, Copy, ExternalLink, Pencil, Plus, Star, Trash2 } from "lucide-react";

import { getErrorMessage } from "../../api";
import { isProfileConflict, safeLink } from "../../profile";
import {
  RECORD_KINDS,
  blankEntry,
  duplicateEntry,
  entryChanged,
  entryToForm,
  formToEntry,
  moveItem,
  recordsBody,
  validateEntry,
} from "../../profileWorkspace";
import { registerUnsaved } from "../../unsavedChanges";
import Button from "../ui/Button";
import ConfirmDialog from "../ui/ConfirmDialog";

const EXTERNAL_KEYS = ["repo_url", "demo_url", "credential_url"];
const LINK_LABELS = { repo_url: "Repository", demo_url: "Demo", credential_url: "Credential" };

function EntryDetails({ kind, entry }) {
  const blocks = [];
  if (entry.legacy_text) blocks.push(<p key="legacy" className="profile-record-text">{entry.legacy_text}</p>);
  for (const key of ["description", "summary", "role"]) {
    if (entry[key]) {
      blocks.push(
        <div key={key} className="profile-record-block">
          {key === "role" && <span className="profile-record-label">Your part</span>}
          {key === "summary" && <span className="profile-record-label">Responsibilities</span>}
          <p className="profile-record-text">{entry[key]}</p>
        </div>
      );
    }
  }
  for (const [key, label] of [["achievements", kind === "projects" ? "Results" : "Achievements"], ["coursework", "Coursework"], ["honors", "Honors"]]) {
    if (entry[key]?.length) {
      blocks.push(
        <div key={key} className="profile-record-block">
          <span className="profile-record-label">{label}</span>
          <ul className="profile-record-bullets">
            {entry[key].map((item, index) => <li key={index}>{item}</li>)}
          </ul>
        </div>
      );
    }
  }
  for (const key of ["technologies", "skills"]) {
    if (entry[key]?.length) {
      blocks.push(
        <ul key={key} className="profile-tag-list" aria-label={key === "skills" ? "Skills used" : "Technologies"}>
          {entry[key].map((item) => <li key={item} className="profile-tag">{item}</li>)}
        </ul>
      );
    }
  }
  const links = EXTERNAL_KEYS.filter((key) => entry[key]);
  if (links.length || entry.credential_id) {
    blocks.push(
      <p key="links" className="profile-record-links">
        {links.map((key) => {
          const href = safeLink(entry[key]);
          return href ? (
            <a key={key} href={href} target="_blank" rel="noopener noreferrer">
              {LINK_LABELS[key]} <ExternalLink size={13} aria-hidden="true" />
              <span className="sr-only"> (opens in a new tab)</span>
            </a>
          ) : (
            <span key={key}>{entry[key]}</span>
          );
        })}
        {entry.credential_id && <span className="profile-muted">Credential ID {entry.credential_id}</span>}
      </p>
    );
  }
  return blocks.length ? <div className="profile-record-details">{blocks}</div> : <p className="profile-muted">No more details yet.</p>;
}

function EntryField({ field, id, value, error, onChange }) {
  const describedBy = error ? `${id}-error` : field.help ? `${id}-help` : undefined;
  const common = { id, "aria-invalid": Boolean(error), "aria-describedby": describedBy, className: `profile-input${error ? " has-error" : ""}` };
  let input;

  if (field.kind === "checkbox") {
    return (
      <div className="profile-field profile-check-field">
        <label className="profile-choice">
          <input type="checkbox" id={id} checked={Boolean(value)} onChange={(event) => onChange(event.target.checked)} />
          {field.label}
        </label>
      </div>
    );
  }

  if (field.kind === "select") {
    input = (
      <select {...common} value={value} onChange={(event) => onChange(event.target.value)}>
        <option value="">{field.required ? "Choose…" : "Not set"}</option>
        {field.options.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}
      </select>
    );
  } else if (field.kind === "textarea" || field.kind === "lines") {
    input = <textarea {...common} rows={field.kind === "lines" ? 3 : 3} value={value} onChange={(event) => onChange(event.target.value)} />;
  } else {
    input = (
      <input
        {...common}
        type={field.kind === "month" ? "month" : "text"}
        inputMode={field.kind === "url" ? "url" : undefined}
        value={value}
        placeholder={field.placeholder || (field.kind === "month" ? "YYYY-MM" : "")}
        autoComplete="off"
        onChange={(event) => onChange(event.target.value)}
      />
    );
  }

  const wide = ["textarea", "lines", "tags"].includes(field.kind);
  return (
    <div className={`profile-field${wide ? " wide" : ""}`}>
      <label htmlFor={id}>
        {field.label}
        {field.optional && <span className="profile-optional"> (optional)</span>}
      </label>
      {input}
      {error ? <p className="profile-field-error" id={`${id}-error`}>{error}</p> : field.help ? <p className="profile-field-help" id={`${id}-help`}>{field.help}</p> : null}
    </div>
  );
}

// Education, experience, projects or certifications: compact cards that
// expand, an editor for one entry at a time (kept in memory only), and
// reorder / duplicate / confirmed remove. Every change sends the whole
// list with the profile version it started from (409 = changed elsewhere).
function RecordsSection({ kind, profile, onSave, onReload, onDirty }) {
  const config = RECORD_KINDS[kind];
  const entries = profile?.[config.column] || [];
  const structured = profile?.records_saved?.[kind] ?? true;
  const formId = useId();
  const [expanded, setExpanded] = useState(() => new Set());
  // {index: number | null (new), entry, form}
  const [editor, setEditor] = useState(null);
  const [errors, setErrors] = useState({});
  const [status, setStatus] = useState({ busy: false, error: "", message: "", conflict: false });
  const [baseVersion, setBaseVersion] = useState(0);
  const [removing, setRemoving] = useState(null);

  const dirty = Boolean(editor) && (editor.index === null ? entryChanged(kind, blankEntry(kind), editor.form) || editor.fromCopy : entryChanged(kind, editor.entry, editor.form));

  useEffect(() => registerUnsaved(`profile-${kind}`, () => dirty), [kind, dirty]);
  useEffect(() => onDirty?.(kind, dirty), [onDirty, kind, dirty]);

  const save = async (nextEntries, { message, keepEditor = false } = {}) => {
    setStatus({ busy: true, error: "", message: "", conflict: false });
    try {
      const result = await onSave(config.section, recordsBody(kind, nextEntries), editor ? baseVersion : profile?.version ?? 0);
      if (!keepEditor) setEditor(null);
      setStatus({ busy: false, error: "", message: result?.changed_fields?.length ? message : "No changes to save.", conflict: false });
      return true;
    } catch (error) {
      setStatus({ busy: false, error: getErrorMessage(error), message: "", conflict: isProfileConflict(error) });
      return false;
    }
  };

  const openEditor = (index, entry, fromCopy = false) => {
    if (editor && dirty && !window.confirm(`Discard your unsaved changes to this ${config.noun}?`)) return;
    setEditor({ index, entry, form: entryToForm(kind, entry), fromCopy });
    setBaseVersion(profile?.version ?? 0);
    setErrors({});
    setStatus({ busy: false, error: "", message: "", conflict: false });
  };

  const cancel = () => {
    if (dirty && !window.confirm(`Discard your unsaved changes to this ${config.noun}?`)) return;
    setEditor(null);
    setErrors({});
    setStatus((current) => ({ ...current, error: "", conflict: false }));
  };

  const update = (key) => (value) => {
    setEditor((current) => ({ ...current, form: { ...current.form, [key]: value } }));
    setErrors((current) => {
      if (!current[key] && !current._entry) return current;
      const next = { ...current };
      delete next[key];
      delete next._entry;
      return next;
    });
  };

  const submit = async (event) => {
    event.preventDefault();
    const found = validateEntry(kind, editor.form);
    setErrors(found);
    if (Object.keys(found).length) {
      setStatus({ busy: false, error: "Please fix the highlighted fields.", message: "", conflict: false });
      return;
    }
    const entry = formToEntry(kind, editor.form);
    // Always based on the latest saved list (another section may have
    // been saved meanwhile); the edited entry is matched by its id.
    const current = profile?.[config.column] || [];
    const position = editor.index === null ? -1 : current.findIndex((item) => item.id && item.id === editor.entry.id);
    const next = position >= 0 ? current.map((item, index) => (index === position ? entry : item)) : [...current, entry];
    await save(next, { message: editor.index === null ? "Added." : "Saved." });
  };

  const keepEdits = async () => {
    const latest = await onReload?.({ quiet: true });
    if (!latest) return;
    setBaseVersion(latest.version ?? 0);
    setStatus({ busy: false, error: "", message: "The latest version is loaded. Your edits are kept - Save to add them.", conflict: false });
  };

  const discardAndReload = () => {
    setEditor(null);
    setStatus({ busy: false, error: "", message: "", conflict: false });
    onReload?.();
  };

  const toggle = (key) =>
    setExpanded((current) => {
      const next = new Set(current);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });

  const limitReached = entries.length >= config.limit;
  const visibleFields = editor ? config.fields.filter((field) => !field.hiddenWhen?.(editor.form)) : [];

  const editorForm = editor && (
    <form className="profile-record-editor" onSubmit={submit} noValidate aria-labelledby={`${formId}-title`}>
      <h3 id={`${formId}-title`} className="profile-record-editor-title">
        {editor.index === null ? config.addLabel : `Edit ${config.title(editor.entry)}`}
        {dirty && <span className="profile-unsaved">Unsaved changes</span>}
      </h3>
      {status.error && <div className="discovery-error" role="alert">{status.error}</div>}
      {status.conflict && (
        <div className="profile-conflict" role="alert">
          <p>Your profile was changed in another tab or window, so nothing was saved. Your edits are still here.</p>
          <div className="profile-conflict-actions">
            <Button variant="primary" onClick={keepEdits}>Keep my edits and review</Button>
            <Button onClick={discardAndReload}>Discard my edits and load the latest</Button>
          </div>
        </div>
      )}
      {errors._entry && <p className="profile-field-error" role="alert">{errors._entry}</p>}
      {editor.form.legacy_text !== "" && (
        <div className="profile-field wide">
          <label htmlFor={`${formId}-legacy`}>Original text (from your earlier profile or resume)</label>
          <textarea id={`${formId}-legacy`} className="profile-input" rows={2} value={editor.form.legacy_text} onChange={(event) => update("legacy_text")(event.target.value)} aria-describedby={`${formId}-legacy-help`} />
          <p className="profile-field-help" id={`${formId}-legacy-help`}>
            Kept exactly as it was. Fill in the boxes below to add structure; you can clear this text once the details are there.
          </p>
        </div>
      )}
      <div className="profile-field-grid">
        {visibleFields.map((field) => (
          <EntryField key={field.key} field={field} id={`${formId}-${field.key}`} value={editor.form[field.key]} error={errors[field.key]} onChange={update(field.key)} />
        ))}
      </div>
      <div className="profile-edit-actions">
        <Button onClick={cancel} disabled={status.busy}>Cancel</Button>
        <Button type="submit" variant="primary" disabled={status.busy || !dirty}>
          {status.busy ? "Saving..." : editor.index === null ? "Add" : "Save"}
        </Button>
      </div>
    </form>
  );

  return (
    <section className="profile-section-card" aria-labelledby={`${kind}-title`}>
      <header className="profile-section-header">
        <div>
          <h2 id={`${kind}-title`} className="profile-section-title" tabIndex={-1}>
            {sectionTitle(kind)}
            <span className="profile-count">{entries.length}</span>
          </h2>
          <p>{config.description}</p>
        </div>
        {!(editor && editor.index === null) && (
          <Button variant="secondary" icon={Plus} onClick={() => openEditor(null, blankEntry(kind))} disabled={limitReached || status.busy}>
            {config.addLabel}
          </Button>
        )}
      </header>

      {!structured && entries.length > 0 && (
        <p className="detail-notice tone-info">
          These entries come from text saved earlier. They are kept exactly as written; edit one to add dates and details.
        </p>
      )}
      {limitReached && <p className="profile-field-help">You have reached the limit of {config.limit}. Remove one to add another.</p>}
      {status.message && !editor && <p className="profile-inline-success" role="status">{status.message}</p>}
      {status.error && !editor && (
        <div className="discovery-error" role="alert">
          {status.error}
          {status.conflict && (
            <Button onClick={discardAndReload}>
              Load the latest version
            </Button>
          )}
        </div>
      )}

      {editor && editor.index === null && editorForm}

      {entries.length === 0 && !editor ? (
        <div className="profile-empty">
          <p>Nothing here yet.</p>
          <Button variant="primary" icon={Plus} onClick={() => openEditor(null, blankEntry(kind))}>{config.addLabel}</Button>
        </div>
      ) : (
        <ol className="profile-record-list">
          {entries.map((entry, index) => {
            const key = entry.id || `entry-${index}`;
            const open = expanded.has(key);
            const title = config.title(entry);
            if (editor && editor.index === index) {
              return <li key={key}>{editorForm}</li>;
            }
            return (
              <li key={key} className={`profile-record${entry.featured ? " is-featured" : ""}`}>
                <div className="profile-record-head">
                  <button type="button" className="profile-record-toggle" aria-expanded={open} aria-controls={`${formId}-${key}`} onClick={() => toggle(key)}>
                    <ChevronDown size={16} aria-hidden="true" className="profile-record-chevron" />
                    <span className="profile-record-titles">
                      <span className="profile-record-title">{title}</span>
                      {config.subtitle(entry) && <span className="profile-record-subtitle">{config.subtitle(entry)}</span>}
                    </span>
                  </button>
                  <div className="profile-record-actions">
                    <Button size="sm" variant="ghost" icon={Pencil} onClick={() => openEditor(index, entry)} aria-label={`Edit ${title}`}>Edit</Button>
                    <Button size="sm" variant="ghost" icon={ArrowUp} iconOnly disabled={index === 0 || status.busy || Boolean(editor)} onClick={() => save(moveItem(entries, index, -1), { message: `Moved ${title} up.` })}>
                      {`Move ${title} up`}
                    </Button>
                    <Button size="sm" variant="ghost" icon={ArrowDown} iconOnly disabled={index === entries.length - 1 || status.busy || Boolean(editor)} onClick={() => save(moveItem(entries, index, 1), { message: `Moved ${title} down.` })}>
                      {`Move ${title} down`}
                    </Button>
                    {kind === "projects" && (
                      <Button size="sm" variant="ghost" icon={Copy} iconOnly disabled={limitReached || status.busy || Boolean(editor)} onClick={() => openEditor(null, duplicateEntry(entry), true)}>
                        {`Duplicate ${title}`}
                      </Button>
                    )}
                    <Button size="sm" variant="ghost" icon={Trash2} iconOnly className="profile-danger" disabled={status.busy || Boolean(editor)} onClick={() => setRemoving({ index, title })}>
                      {`Remove ${title}`}
                    </Button>
                  </div>
                </div>
                {(config.meta(entry).length > 0 || entry.featured) && (
                  <ul className="profile-record-meta">
                    {entry.featured && <li className="profile-featured"><Star size={12} aria-hidden="true" /> Featured</li>}
                    {config.meta(entry).map((item) => <li key={item}>{item}</li>)}
                  </ul>
                )}
                <div id={`${formId}-${key}`} hidden={!open}>
                  <EntryDetails kind={kind} entry={entry} />
                </div>
              </li>
            );
          })}
        </ol>
      )}

      <ConfirmDialog
        open={Boolean(removing)}
        title={`Remove ${removing?.title || ""}?`}
        message={`This removes it from your profile. Documents and answers you already saved are not changed.`}
        confirmLabel="Remove"
        tone="danger"
        busy={status.busy}
        onCancel={() => setRemoving(null)}
        onConfirm={async () => {
          const index = removing.index;
          setRemoving(null);
          await save(entries.filter((_, position) => position !== index), { message: "Removed." });
        }}
      />
    </section>
  );
}

function sectionTitle(kind) {
  return { education: "Education", experience: "Experience", projects: "Projects", certifications: "Certifications & achievements" }[kind];
}

export default RecordsSection;

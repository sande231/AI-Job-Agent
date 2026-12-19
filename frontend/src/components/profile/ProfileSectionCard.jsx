import { useEffect, useState } from "react";

import { getErrorMessage } from "../../api";
import CopyButton from "../ui/CopyButton";
import { changedLabels } from "../../profileWorkspace";
import {
  PREFERENCE_MODES,
  SECTIONS,
  STRICT_MODE_NOTE,
  fieldValue,
  modeLabel,
  preferenceModesOf,
  isDirty,
  safeLink,
  isProfileConflict,
  serverFieldErrors,
  sourceBadge,
  toForm,
  toRequestBody,
  validateSection,
} from "../../profile";
import { registerUnsaved } from "../../unsavedChanges";
import Button from "../ui/Button";
import ConflictNotice from "./ConflictNotice";

function Badge({ badge }) {
  return <span className={`profile-source-badge ${badge.tone}`}>{badge.label}</span>;
}

function DisplayValue({ field, value }) {
  if (value == null || value === "" || (Array.isArray(value) && value.length === 0)) {
    return <span className="profile-value-empty">Not provided</span>;
  }

  if (field.kind === "select") {
    return <span className="profile-value-text">{field.options.find((option) => option.value === value)?.label || value}</span>;
  }

  if (field.kind === "url") {
    const href = safeLink(value);
    return href ? (
      <a href={href} target="_blank" rel="noopener noreferrer">{value}</a>
    ) : (
      value
    );
  }

  if (Array.isArray(value)) {
    return field.kind === "choices" ? (
      value.join(", ")
    ) : (
      <ul className="profile-value-list">
        {value.map((item, index) => <li key={index}>{item}</li>)}
      </ul>
    );
  }

  if (field.kind === "month") {
    const [year, month] = value.split("-");
    const date = new Date(Number(year), Number(month) - 1, 1);
    return Number.isNaN(date.getTime())
      ? value
      : date.toLocaleDateString(undefined, { month: "long", year: "numeric" });
  }

  return <span className="profile-value-text">{value}</span>;
}

function FieldInput({ field, id, value, onChange, error }) {
  const describedBy = error ? `${id}-error` : field.help ? `${id}-help` : undefined;
  const common = {
    id,
    "aria-invalid": Boolean(error),
    "aria-describedby": describedBy,
    className: `profile-input${error ? " has-error" : ""}`,
  };

  if (field.kind === "choices") {
    return (
      <div className="profile-choices" role="group" aria-labelledby={`${id}-label`}>
        {field.options.map((option) => (
          <label key={option} className="profile-choice">
            <input
              type="checkbox"
              checked={(value || []).includes(option)}
              onChange={(event) =>
                onChange(
                  event.target.checked
                    ? [...(value || []), option]
                    : (value || []).filter((v) => v !== option)
                )
              }
            />
            {option}
          </label>
        ))}
      </div>
    );
  }

  if (field.kind === "select") {
    return (
      <select {...common} value={value} onChange={(event) => onChange(event.target.value)}>
        <option value="">Not set</option>
        {field.options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    );
  }

  if (field.kind === "textarea" || field.kind === "list") {
    return (
      <textarea
        {...common}
        rows={field.kind === "list" ? 4 : 3}
        value={value}
        placeholder={field.placeholder || ""}
        onChange={(event) => onChange(event.target.value)}
      />
    );
  }

  const type = { email: "email", tel: "tel", month: "month" }[field.kind] || "text";

  return (
    <input
      {...common}
      type={type}
      value={value}
      placeholder={field.placeholder || (field.kind === "month" ? "YYYY-MM" : "")}
      autoComplete="off"
      onChange={(event) => onChange(event.target.value)}
    />
  );
}

// After a 409: the profile was saved somewhere else since editing began.
// Nothing was saved here. Keeping the edits loads the latest version
// underneath them (Save then replaces this section on purpose);
// discarding shows the latest version.
function ProfileSectionCard({ section, profile, onSave, onReload, onDirty, fieldNotes = {}, headerExtra = null }) {
  const config = SECTIONS[section];
  const [editing, setEditing] = useState(false);
  const [form, setForm] = useState(() => toForm(section, profile));
  const [errors, setErrors] = useState({});
  const [saveError, setSaveError] = useState("");
  const [saving, setSaving] = useState(false);
  const [savedMessage, setSavedMessage] = useState("");
  // The profile version this edit started from (sent with Save).
  const [baseVersion, setBaseVersion] = useState(0);
  const [conflict, setConflict] = useState(false);

  const [changedElsewhere, setChangedElsewhere] = useState([]);

  const dirty = editing && isDirty(section, profile, form);

  useEffect(() => registerUnsaved(`profile-${section}`, () => dirty), [section, dirty]);
  useEffect(() => onDirty?.(section, dirty), [onDirty, section, dirty]);

  const startEditing = () => {
    setForm(toForm(section, profile));
    setBaseVersion(profile?.version ?? 0);
    setConflict(false);
    setErrors({});
    setSaveError("");
    setSavedMessage("");
    setEditing(true);
  };

  const cancel = () => {
    if (dirty && !window.confirm(`Discard your unsaved changes to ${config.title}?`)) {
      return;
    }
    setEditing(false);
    setErrors({});
    setSaveError("");
  };

  // After a conflict: drop this tab's edits and show the saved profile.
  const reloadLatest = () => {
    setEditing(false);
    setConflict(false);
    setErrors({});
    setSaveError("");
    setChangedElsewhere([]);
    onReload?.();
  };

  // After a conflict: keep the form, continue from the latest version.
  const keepEdits = async () => {
    const before = toForm(section, profile);
    const latest = await onReload?.({ quiet: true });
    if (!latest) return;
    const after = toForm(section, latest);
    const labels = Object.fromEntries(config.fields.map((field) => [field.key, field.label]));
    // Each changed field with its latest saved value, so it can be reviewed.
    setChangedElsewhere(
      changedLabels(Object.keys(before), before, after, labels).map((label) => {
        const key = Object.keys(labels).find((name) => labels[name] === label);
        const value = Array.isArray(after[key]) ? after[key].join(", ") : String(after[key] ?? "").trim();
        return value ? `${label} (now "${value.length > 60 ? `${value.slice(0, 57)}...` : value}")` : `${label} (now empty)`;
      }),
    );
    setBaseVersion(latest.version ?? 0);
    setConflict(false);
    setSaveError("");
  };

  const update = (key) => (value) => {
    setForm((current) => ({ ...current, [key]: value }));
    setErrors((current) => {
      if (!current[key]) return current;
      const next = { ...current };
      delete next[key];
      return next;
    });
  };

  const save = async (event) => {
    event.preventDefault();

    const found = validateSection(section, form);
    setErrors(found);

    if (Object.keys(found).length > 0) {
      setSaveError("Please fix the highlighted fields.");
      return;
    }

    try {
      setSaving(true);
      setSaveError("");
      const result = await onSave(section, toRequestBody(section, form), baseVersion);
      setEditing(false);
      setChangedElsewhere([]);
      setSavedMessage(result?.changed_fields?.length ? "Saved." : "No changes to save.");
    } catch (error) {
      const fieldErrors = serverFieldErrors(error, section);
      setErrors(fieldErrors);
      setSaveError(getErrorMessage(error));
      setConflict(isProfileConflict(error));
    } finally {
      setSaving(false);
    }
  };

  const sources = profile?.sources || {};
  const hasModes = section === "job_preferences";
  const savedModes = hasModes ? preferenceModesOf(profile) : {};
  // Phase 3G: a note may follow the chosen mode (flexible, strict, warn,
  // exclude) - the saved one in view, the one being edited in the form.
  const noteFor = (key, modes) => (typeof fieldNotes === "function" ? fieldNotes(key, modes || {}) : fieldNotes[key]);
  const updateMode = (key) => (event) =>
    setForm((current) => ({ ...current, preference_modes: { ...current.preference_modes, [key]: event.target.value } }));

  return (
    <section className="profile-section-card" aria-labelledby={`${section}-title`}>
      <header className="profile-section-header">
        <div>
          <h2 id={`${section}-title`} className="profile-section-title" tabIndex={-1}>
            {config.title}
            {dirty && <span className="profile-unsaved">Unsaved changes</span>}
          </h2>
          <p>{config.description}</p>
        </div>

        {!editing && (
          <Button onClick={startEditing}>
            Edit
          </Button>
        )}
      </header>
      {headerExtra}

      {savedMessage && !editing && (
        <p className="profile-inline-success" role="status">{savedMessage}</p>
      )}

      {!editing ? (
        <dl className="profile-field-grid">
          {config.fields.map((field) => {
            const value = fieldValue(profile, field);
            const note = noteFor(field.key, savedModes);
            return (
              <div className={`profile-field${field.wide || field.kind === "list" ? " wide" : ""}`} key={field.key}>
                <dt>
                  {field.label}
                  <Badge badge={sourceBadge(sources[field.key], value)} />
                </dt>
                <dd>
                  <DisplayValue field={field} value={value} />
                  {field.copy && value && <CopyButton text={value} what={field.label} />}
                  {note && <span className={`profile-field-use tone-${note.tone}`}>{note.text}</span>}
                  {hasModes && PREFERENCE_MODES[field.key] && (
                    <span className="profile-field-mode">{modeLabel(field.key, savedModes[field.key])}</span>
                  )}
                </dd>
              </div>
            );
          })}
        </dl>
      ) : (
        <form className="profile-edit-form" onSubmit={save} noValidate>
          {saveError && !conflict && (
            <div className="discovery-error" role="alert">{saveError}</div>
          )}
          {conflict && <ConflictNotice onReload={reloadLatest} onKeep={keepEdits} />}
          {changedElsewhere.length > 0 && !conflict && (
            <p className="detail-notice tone-info" role="status">
              The latest saved version is loaded underneath your edits. Changed elsewhere: {changedElsewhere.join("; ")}. Saving replaces this section with what you see here.
            </p>
          )}

          <div className="profile-field-grid">
            {config.fields.map((field) => {
              const id = `profile-${section}-${field.key}`;
              const error = errors[field.key];

              return (
                <div
                  className={`profile-field${["textarea", "list"].includes(field.kind) || field.wide ? " wide" : ""}`}
                  key={field.key}
                >
                  <label htmlFor={id} id={`${id}-label`}>
                    {field.label}
                    {field.required && <span className="profile-required"> (required)</span>}
                  </label>

                  <FieldInput
                    field={field}
                    id={id}
                    value={form[field.key]}
                    onChange={update(field.key)}
                    error={error}
                  />

                  {error ? (
                    <p className="profile-field-error" id={`${id}-error`}>{error}</p>
                  ) : field.help ? (
                    <p className="profile-field-help" id={`${id}-help`}>{field.help}</p>
                  ) : null}
                  {noteFor(field.key, form.preference_modes) && (
                    <p className={`profile-field-use tone-${noteFor(field.key, form.preference_modes).tone}`} aria-live="polite">
                      {noteFor(field.key, form.preference_modes).text}
                    </p>
                  )}
                  {hasModes && PREFERENCE_MODES[field.key] && form.preference_modes && (
                    <div className="profile-field-mode-edit">
                      <label htmlFor={`${id}-mode`}>How to use it</label>
                      <select id={`${id}-mode`} className="profile-input" value={form.preference_modes[field.key]} onChange={updateMode(field.key)}>
                        {PREFERENCE_MODES[field.key].options.map((option) => (
                          <option key={option.value} value={option.value}>
                            {option.label}
                          </option>
                        ))}
                      </select>
                      {form.preference_modes[field.key] === "only" && <p className="profile-field-help">{STRICT_MODE_NOTE}</p>}
                    </div>
                  )}
                </div>
              );
            })}
          </div>

          <p className="profile-field-help">
            Leave an optional field empty to clear it. A cleared field stays
            empty even if a later resume contains it, unless you accept that
            change.
          </p>

          <div className="profile-edit-actions">
            <Button onClick={cancel} disabled={saving}>
              Cancel
            </Button>
            <Button type="submit" variant="primary" disabled={saving || !dirty}>
              {saving ? "Saving..." : "Save"}
            </Button>
          </div>
        </form>
      )}
    </section>
  );
}

export default ProfileSectionCard;

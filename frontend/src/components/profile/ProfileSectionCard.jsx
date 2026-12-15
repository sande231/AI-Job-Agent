import { useEffect, useState } from "react";

import { getErrorMessage } from "../../api";
import {
  SECTIONS,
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

function Badge({ badge }) {
  return <span className={`profile-source-badge ${badge.tone}`}>{badge.label}</span>;
}

function DisplayValue({ field, value }) {
  if (value == null || value === "" || (Array.isArray(value) && value.length === 0)) {
    return <span className="profile-value-empty">Not provided</span>;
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

export function ConflictNotice({ onReload }) {
  return (
    <div className="profile-conflict" role="alert">
      <button type="button" className="secondary-button" onClick={onReload}>
        Load latest version (discards your edits here)
      </button>
    </div>
  );
}

function ProfileSectionCard({ section, profile, onSave, onReload }) {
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

  const dirty = editing && isDirty(section, profile, form);

  useEffect(() => registerUnsaved(`profile-${section}`, () => dirty), [section, dirty]);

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
    onReload?.();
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

  return (
    <section className="profile-section-card" aria-labelledby={`${section}-title`}>
      <header className="profile-section-header">
        <div>
          <h2 id={`${section}-title`}>{config.title}</h2>
          <p>{config.description}</p>
        </div>

        {!editing && (
          <button type="button" className="secondary-button" onClick={startEditing}>
            Edit
          </button>
        )}
      </header>

      {savedMessage && !editing && (
        <p className="profile-inline-success" role="status">{savedMessage}</p>
      )}

      {!editing ? (
        <dl className="profile-field-grid">
          {config.fields.map((field) => (
            <div className="profile-field" key={field.key}>
              <dt>
                {field.label}
                <Badge badge={sourceBadge(sources[field.key], profile?.[field.key])} />
              </dt>
              <dd>
                <DisplayValue field={field} value={profile?.[field.key]} />
              </dd>
            </div>
          ))}
        </dl>
      ) : (
        <form className="profile-edit-form" onSubmit={save} noValidate>
          {saveError && (
            <div className="discovery-error" role="alert">{saveError}</div>
          )}
          {conflict && <ConflictNotice onReload={reloadLatest} />}

          <div className="profile-field-grid">
            {config.fields.map((field) => {
              const id = `profile-${section}-${field.key}`;
              const error = errors[field.key];

              return (
                <div
                  className={`profile-field${["textarea", "list"].includes(field.kind) ? " wide" : ""}`}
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
            <button type="button" className="secondary-button" onClick={cancel} disabled={saving}>
              Cancel
            </button>
            <button type="submit" className="resume-upload-button" disabled={saving || !dirty}>
              {saving ? "Saving..." : "Save"}
            </button>
          </div>
        </form>
      )}
    </section>
  );
}

export default ProfileSectionCard;

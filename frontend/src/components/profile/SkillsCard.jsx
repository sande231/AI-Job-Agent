import { useEffect, useState } from "react";

import { apiRequest, getErrorMessage } from "../../api";
import {
  addSkill,
  filterSuggestions,
  removeSkill,
  isProfileConflict,
  serverFieldErrors,
  skillBadge,
  skillKey,
} from "../../profile";
import { registerUnsaved } from "../../unsavedChanges";
import { ConflictNotice } from "./ProfileSectionCard";

function SkillsCard({ profile, onSave, onReload, api = apiRequest }) {
  const details = profile?.skill_details || [];
  const [editing, setEditing] = useState(false);
  const [skills, setSkills] = useState([]);
  const [query, setQuery] = useState("");
  const [catalog, setCatalog] = useState([]);
  const [catalogError, setCatalogError] = useState("");
  const [inputError, setInputError] = useState("");
  const [saveError, setSaveError] = useState("");
  const [saving, setSaving] = useState(false);
  const [savedMessage, setSavedMessage] = useState("");
  const [baseVersion, setBaseVersion] = useState(0);
  const [conflict, setConflict] = useState(false);

  const original = details.map((d) => d.name);
  const dirty =
    editing &&
    JSON.stringify(skills.map(skillKey)) !== JSON.stringify(original.map(skillKey));

  useEffect(() => registerUnsaved("profile-skills", () => dirty), [dirty]);

  const startEditing = async () => {
    setSkills(original);
    setBaseVersion(profile?.version ?? 0);
    setConflict(false);
    setQuery("");
    setInputError("");
    setSaveError("");
    setSavedMessage("");
    setEditing(true);

    if (catalog.length === 0) {
      try {
        const data = await api("/skills/catalog");
        setCatalog(Array.isArray(data?.skills) ? data.skills : []);
      } catch (error) {
        setCatalogError(`Suggestions unavailable: ${getErrorMessage(error)}`);
      }
    }
  };

  const add = (name) => {
    const result = addSkill(skills, name, catalog);
    setSkills(result.skills);
    setInputError(result.error || "");
    if (!result.error) {
      setQuery("");
    }
  };

  const cancel = () => {
    if (dirty && !window.confirm("Discard your unsaved skill changes?")) {
      return;
    }
    setEditing(false);
  };

  const save = async () => {
    try {
      setSaving(true);
      setSaveError("");
      const result = await onSave("skills", { skills }, baseVersion);
      setEditing(false);
      setSavedMessage(result?.changed_fields?.length ? "Saved." : "No changes to save.");
    } catch (error) {
      const fieldErrors = serverFieldErrors(error, "skills");
      setSaveError(fieldErrors.skills || getErrorMessage(error));
      setConflict(isProfileConflict(error));
    } finally {
      setSaving(false);
    }
  };

  const suggestions = editing ? filterSuggestions(catalog, query, skills) : [];
  const detailByKey = Object.fromEntries(details.map((d) => [skillKey(d.name), d]));

  return (
    <section className="profile-section-card" aria-labelledby="skills-title">
      <header className="profile-section-header">
        <div>
          <h2 id="skills-title">Technical Skills</h2>
          <p>
            Only list skills you really have. The AI may mention these in
            drafts, so a skill you add here counts as confirmed by you.
          </p>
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
        details.length > 0 ? (
          <ul className="profile-skill-list">
            {details.map((detail) => {
              const badge = skillBadge(detail);
              return (
                <li key={detail.name} className={`profile-skill ${badge.tone}`} title={badge.label}>
                  {detail.name}
                  <span className="profile-skill-source">{badge.label}</span>
                </li>
              );
            })}
          </ul>
        ) : (
          <div className="empty-card">No skills yet. Click Edit to add them.</div>
        )
      ) : (
        <div className="profile-edit-form">
          {saveError && <div className="discovery-error" role="alert">{saveError}</div>}
          {conflict && (
            <ConflictNotice
              onReload={() => {
                setEditing(false);
                setConflict(false);
                setSaveError("");
                onReload?.();
              }}
            />
          )}

          <ul className="profile-skill-list" aria-label="Your skills">
            {skills.map((skill) => {
              const detail = detailByKey[skillKey(skill)];
              const badge = detail ? skillBadge(detail) : { label: "New - added by you", tone: "manual-only" };
              return (
                <li key={skill} className={`profile-skill ${badge.tone}`}>
                  {skill}
                  <span className="profile-skill-source">{badge.label}</span>
                  <button
                    type="button"
                    className="profile-skill-remove"
                    aria-label={`Remove ${skill}`}
                    onClick={() => setSkills(removeSkill(skills, skill))}
                  >
                    ×
                  </button>
                </li>
              );
            })}
            {skills.length === 0 && <li className="profile-value-empty">No skills - add some below.</li>}
          </ul>

          <div className="profile-skill-add">
            <label htmlFor="profile-skill-search">Add a skill</label>
            <div className="profile-skill-add-row">
              <input
                id="profile-skill-search"
                className={`profile-input${inputError ? " has-error" : ""}`}
                value={query}
                placeholder="Search, e.g. Docker or postgres"
                autoComplete="off"
                aria-describedby="profile-skill-help"
                onChange={(event) => {
                  setQuery(event.target.value);
                  setInputError("");
                }}
                onKeyDown={(event) => {
                  if (event.key === "Enter") {
                    event.preventDefault();
                    add(query);
                  }
                }}
              />
              <button type="button" className="secondary-button" onClick={() => add(query)} disabled={!query.trim()}>
                Add
              </button>
            </div>

            {inputError ? (
              <p className="profile-field-error" id="profile-skill-help">{inputError}</p>
            ) : (
              <p className="profile-field-help" id="profile-skill-help">
                Pick a suggestion or press Enter to add your own. Duplicates and
                other spellings (e.g. "postgres") are merged automatically.
              </p>
            )}

            {catalogError && <p className="profile-field-help">{catalogError}</p>}

            {suggestions.length > 0 && (
              <ul className="profile-suggestions" aria-label="Suggestions">
                {suggestions.map((name) => (
                  <li key={name}>
                    <button type="button" onClick={() => add(name)}>
                      + {name}
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>

          <div className="profile-edit-actions">
            <button type="button" className="secondary-button" onClick={cancel} disabled={saving}>
              Cancel
            </button>
            <button type="button" className="resume-upload-button" onClick={save} disabled={saving || !dirty}>
              {saving ? "Saving..." : "Save"}
            </button>
          </div>
        </div>
      )}
    </section>
  );
}

export default SkillsCard;

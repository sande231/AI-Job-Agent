import { useEffect, useState } from "react";
import { Pencil, RotateCcw, UserRound } from "lucide-react";

import { missingPersonal, personalRows } from "../../preparation";
import { registerUnsaved } from "../../unsavedChanges";
import Button from "../ui/Button";
import CopyButton from "../ui/CopyButton";
import PrepSection from "./PrepSection";

const SOURCE_LABELS = {
  profile: { label: "From profile", tone: "neutral" },
  edited: { label: "This application only", tone: "info" },
  missing: { label: "Missing", tone: "warning" },
};

// Contact details from the saved profile, to copy into the employer's
// form. Changes made here apply to this application only and live in this
// tab's memory; the main profile is never changed from here.
function PersonalInfoSection({ applicationId, profile, overrides, onOverridesChange, onEditProfile }) {
  const rows = personalRows(profile, overrides);
  const missing = missingPersonal(rows);
  const [editing, setEditing] = useState(null); // { key, value }

  useEffect(() => registerUnsaved(`prep-personal-${applicationId}`, () => editing !== null), [applicationId, editing]);

  const save = () => {
    onOverridesChange({ ...overrides, [editing.key]: editing.value });
    setEditing(null);
  };

  const reset = (key) => {
    const next = { ...overrides };
    delete next[key];
    onOverridesChange(next);
  };

  return (
    <PrepSection
      id="personal"
      title="Personal information"
      description="Copy these into the employer's application form. Edits here are for this application only and are not saved to your profile."
      actions={
        <Button variant="secondary" size="sm" icon={UserRound} onClick={onEditProfile}>
          Edit main profile
        </Button>
      }
    >
      {!profile && (
        <p className="detail-notice tone-warning" role="status">
          No saved profile yet. Add your details on the Profile page; nothing is filled in by guessing.
        </p>
      )}
      {profile && missing.length > 0 && (
        <p className="detail-notice tone-warning" role="status">
          Missing from your profile: {missing.join(", ")}. Add them on the Profile page or type them for this application.
        </p>
      )}

      <dl className="prep-info-list">
        {rows.map((row) => {
          const source = SOURCE_LABELS[row.source];
          const isEditing = editing?.key === row.key;
          const inputId = `prep-personal-${row.key}`;

          return (
            <div key={row.key} className={`prep-info-row is-${row.source}`}>
              <dt>
                {isEditing ? <label htmlFor={inputId}>{row.label}</label> : row.label}
                <span className={`prep-source tone-${source.tone}`}>{source.label}</span>
              </dt>
              <dd>
                {isEditing ? (
                  <form
                    className="prep-info-edit"
                    onSubmit={(event) => {
                      event.preventDefault();
                      save();
                    }}
                  >
                    <input
                      id={inputId}
                      className="field-input"
                      type={row.type || "text"}
                      value={editing.value}
                      autoComplete="off"
                      onChange={(event) => setEditing({ key: row.key, value: event.target.value })}
                      onKeyDown={(event) => {
                        if (event.key === "Escape") {
                          event.stopPropagation();
                          setEditing(null);
                        }
                      }}
                      autoFocus
                    />
                    <Button type="submit" size="sm" variant="primary">
                      Use for this application
                    </Button>
                    <Button size="sm" variant="ghost" onClick={() => setEditing(null)}>
                      Cancel
                    </Button>
                  </form>
                ) : (
                  <>
                    <span className={`prep-info-value${row.value ? "" : " is-empty"}`}>{row.value || "Not provided"}</span>
                    {row.edited && row.profileValue && <span className="prep-info-was">Profile: {row.profileValue}</span>}
                    <span className="prep-info-actions">
                      <CopyButton text={row.value} what={row.label} />
                      <Button size="sm" variant="ghost" icon={Pencil} aria-label={`Edit ${row.label} for this application`} onClick={() => setEditing({ key: row.key, value: row.value })}>
                        Edit
                      </Button>
                      {row.edited && (
                        <Button size="sm" variant="ghost" icon={RotateCcw} onClick={() => reset(row.key)} aria-label={`Use the profile value for ${row.label}`}>
                          Use profile
                        </Button>
                      )}
                    </span>
                  </>
                )}
              </dd>
            </div>
          );
        })}
      </dl>

      <p className="prep-footnote">
        Changes for this application stay in this browser tab only and are cleared when it is closed or reloaded. They are never sent to the AI.
      </p>
    </PrepSection>
  );
}

export default PersonalInfoSection;

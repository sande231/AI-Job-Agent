import { useState } from "react";

import { getErrorMessage } from "../../api";
import { displayValue, sourceBadge } from "../../profile";
import { EDITABLE_IMPORT_FIELDS, IMPORT_FIELD_LABELS, defaultImportChoices, importDecisionBody, importSummary, reviewFields, wouldClear } from "../../profileWorkspace";
import { countLabel } from "../../text";
import Button from "../ui/Button";
import ConfirmDialog from "../ui/ConfirmDialog";

const RECORD_LABELS = { education: "Education", experience: "Experience", projects: "Projects" };

// Review of a re-uploaded resume. Nothing changes until "Apply": for
// each difference the user keeps the saved value (the default for values
// they entered themselves), takes the new one, or types their own. New
// records are added one by one; current records are never removed.
function ResumeReviewPanel({ review, version, onApply, onDiscard }) {
  // The profile version this review was shown for (sent with Apply).
  const [baseVersion] = useState(version);
  const [choices, setChoices] = useState(() => defaultImportChoices(review));
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [confirming, setConfirming] = useState(false);

  const setField = (field, value) => setChoices((current) => ({ ...current, fields: { ...current.fields, [field]: value } }));
  const setEdit = (field, value) => setChoices((current) => ({ ...current, edits: { ...current.edits, [field]: value } }));
  const toggle = (group, key) => setChoices((current) => ({ ...current, [group]: { ...current[group], [key]: !current[group][key] } }));

  const run = async (kind, action) => {
    try {
      setBusy(kind);
      setError("");
      await action();
    } catch (err) {
      setError(getErrorMessage(err));
      setBusy("");
      setConfirming(false);
    }
  };

  const fields = reviewFields(review);
  const skills = review.skills || [];
  const items = Object.entries(review.items || {}).filter(([, list]) => list.length > 0);
  const kept = review.kept || [];
  const chosen = importDecisionBody(review, choices);
  const summary = importSummary(chosen);
  const chosenCount = chosen.accept_fields.length + chosen.edited_fields.length + chosen.accept_skills.length + chosen.accept_items.length;
  const nothingFound = !fields.length && !skills.length && !items.length;

  return (
    <section className="resume-review-panel" aria-labelledby="resume-review-title">
      <h2 id="resume-review-title">Review your new resume</h2>
      <p>
        {review.filename ? <strong className="profile-break">{review.filename}</strong> : "Your new resume"} differs from your saved profile. Nothing has
        changed yet - choose what to use. Values you entered yourself are kept unless you choose otherwise.
      </p>

      {error && <div className="discovery-error" role="alert">{error}</div>}

      {kept.length > 0 && (
        <p className="detail-notice tone-info">
          Not found in the new resume, so your saved values stay: {kept.map((field) => IMPORT_FIELD_LABELS[field] || field.replace(/_/g, " ")).join(", ")}.
        </p>
      )}
      {nothingFound && <p className="detail-notice tone-info">No differences to review. Applying only replaces the saved resume text.</p>}

      {fields.length > 0 && (
        <fieldset className="resume-review-group">
          <legend>Profile fields</legend>
          {fields.map((change) => {
            const badge = sourceBadge(change.current_source, change.current);
            const choice = choices.fields[change.field];
            const name = `review-field-${change.field}`;
            const editable = EDITABLE_IMPORT_FIELDS.has(change.field);
            return (
              <div className={`resume-review-row${change.current_source === "manual" ? " manual" : ""}`} key={change.field}>
                <div className="resume-review-head">
                  <strong>{change.label}</strong>
                  <span className={`profile-source-badge ${badge.tone}`}>{badge.label}</span>
                </div>
                <div className="resume-review-values">
                  <span className="resume-review-old">Saved: {displayValue(change.current)}</span>
                  <span className="resume-review-new">New resume: {displayValue(change.proposed)}</span>
                </div>
                {change.current_source === "manual" && (
                  <span className="resume-review-note">{change.current ? "You entered the current value yourself." : "You cleared this field on purpose."}</span>
                )}
                {wouldClear(change) && <span className="resume-review-note">Using the new resume would empty this field.</span>}
                <div className="resume-review-choices" role="radiogroup" aria-label={`${change.label}: what to keep`}>
                  <label>
                    <input type="radio" name={name} id={`${name}-keep`} checked={choice === "keep"} onChange={() => setField(change.field, "keep")} />
                    Keep saved
                  </label>
                  <label>
                    <input type="radio" name={name} id={name} checked={choice === "use"} onChange={() => setField(change.field, "use")} />
                    Use new resume
                  </label>
                  {editable && (
                    <label>
                      <input type="radio" name={name} id={`${name}-edit`} checked={choice === "edit"} onChange={() => { setField(change.field, "edit"); if (choices.edits[change.field] === undefined) setEdit(change.field, change.proposed || change.current || ""); }} />
                      Edit manually
                    </label>
                  )}
                </div>
                {choice === "edit" && editable && (
                  <div className="resume-review-edit">
                    <label htmlFor={`${name}-value`}>Your value for {change.label}</label>
                    <input id={`${name}-value`} className="profile-input" value={choices.edits[change.field] ?? ""} onChange={(event) => setEdit(change.field, event.target.value)} />
                    <span className="profile-field-help">Checked when you apply, like an edit in Personal information.</span>
                  </div>
                )}
              </div>
            );
          })}
        </fieldset>
      )}

      {items.map(([kind, list]) => (
        <fieldset className="resume-review-group" key={kind}>
          <legend>New {RECORD_LABELS[kind]?.toLowerCase() || kind} found</legend>
          <p className="profile-field-help">Ticked items are added after your current ones. Your current entries are never removed or changed here.</p>
          {list.map((item) => {
            const id = `review-item-${kind}-${item.key}`;
            return (
              <div className="resume-review-row" key={item.key}>
                <input type="checkbox" id={id} checked={Boolean(choices.items[`${kind}:${item.key}`])} onChange={() => toggle("items", `${kind}:${item.key}`)} />
                <label htmlFor={id}>
                  <span className="profile-break">{item.text}</span>
                  {item.duplicate_of && <span className="resume-review-note">Looks like one you already have: {item.duplicate_of}</span>}
                </label>
              </div>
            );
          })}
        </fieldset>
      ))}

      {skills.length > 0 && (
        <fieldset className="resume-review-group">
          <legend>Skills</legend>
          {skills.map((change) => {
            const key = `${change.action}:${change.skill}`;
            const id = `review-skill-${change.action}-${change.skill}`.replace(/[^\w-]/g, "_");
            return (
              <div className="resume-review-row" key={key}>
                <input type="checkbox" id={id} checked={Boolean(choices.skills[key])} onChange={() => toggle("skills", key)} />
                <label htmlFor={id}>
                  <strong>{change.action === "add" ? `Add ${change.skill}` : `Remove ${change.skill}`}</strong>
                  <span className="resume-review-note">{change.reason}</span>
                </label>
              </div>
            );
          })}
        </fieldset>
      )}

      <div className="profile-edit-actions">
        <Button disabled={Boolean(busy)} onClick={() => run("discard", onDiscard)}>
          {busy === "discard" ? "Discarding..." : "Discard new resume"}
        </Button>
        <Button variant="primary" disabled={Boolean(busy)} onClick={() => setConfirming(true)}>
          {chosenCount ? `Use new resume + ${countLabel(chosenCount, "selected change")}` : "Use new resume, keep my profile values"}
        </Button>
      </div>

      <ConfirmDialog
        open={confirming}
        title="Apply the new resume?"
        message="The saved resume text is replaced by the new one."
        confirmLabel={busy === "apply" ? "Applying..." : "Apply"}
        busy={busy === "apply"}
        error={error}
        onConfirm={() => run("apply", () => onApply(chosen, baseVersion))}
        onCancel={() => setConfirming(false)}
      >
        <ul className="profile-confirm-list">
          {summary.length ? summary.map((line) => <li key={line}>{line}</li>) : <li>No profile values change.</li>}
          <li>Everything else in your profile stays as it is.</li>
        </ul>
      </ConfirmDialog>
    </section>
  );
}

export default ResumeReviewPanel;

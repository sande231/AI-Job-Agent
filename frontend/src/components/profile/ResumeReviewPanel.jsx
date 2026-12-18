import { useEffect, useState } from "react";

import { getErrorMessage } from "../../api";
import { displayValue, sourceBadge } from "../../profile";
import { EDITABLE_IMPORT_FIELDS, IMPORT_FIELD_LABELS, defaultImportChoices, importDecisionBody, importSummary, reviewFields, wouldClear } from "../../profileWorkspace";
import { countLabel } from "../../text";
import { itemDetailText } from "../../evidence";
import Button from "../ui/Button";
import ConfirmDialog from "../ui/ConfirmDialog";
import { registerUnsaved } from "../../unsavedChanges";

const RECORD_LABELS = { education: "Education", experience: "Experience", projects: "Projects", certifications: "Certifications" };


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
  // Choices made here but not applied yet count as unsaved work (memory
  // only); the upload itself stays waiting on the server either way.
  const [initial] = useState(() => JSON.stringify(defaultImportChoices(review)));
  const changedChoices = JSON.stringify(choices) !== initial;
  useEffect(() => registerUnsaved(`resume-review-${review.import_id}`, () => changedChoices && !busy), [review.import_id, changedChoices, busy]);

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
  const groups = Object.entries(review.items || {}).filter(([, list]) => list.length > 0);
  // Records already in the profile word for word: shown, never offered.
  const exact = groups.flatMap(([kind, list]) => list.filter((item) => item.match === "exact").map((item) => ({ kind, item })));
  const items = groups.map(([kind, list]) => [kind, list.filter((item) => item.match !== "exact")]).filter(([, list]) => list.length > 0);
  const kept = review.kept || [];
  const unchanged = review.unchanged || [];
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
      {unchanged.length > 0 && (
        <p className="detail-notice tone-info">
          Already the same in your profile, nothing to do: {unchanged.map((field) => IMPORT_FIELD_LABELS[field] || field.replace(/_/g, " ")).join(", ")}.
        </p>
      )}
      {exact.length > 0 && (
        <details className="resume-review-exact">
          <summary>{countLabel(exact.length, "record")} from the new resume {exact.length === 1 ? "is" : "are"} already in your profile</summary>
          <ul>
            {exact.map(({ kind, item }) => (
              <li key={`${kind}:${item.key}`} className="profile-break">
                {RECORD_LABELS[kind] || kind}: {item.text}
              </li>
            ))}
          </ul>
        </details>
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
          <p className="profile-field-help">Chosen records are added after your current ones. Your current records are never removed, changed or merged here.</p>
          {list.map((item) => {
            const id = `review-item-${kind}-${item.key}`;
            const key = `${kind}:${item.key}`;
            if (item.match === "possible") {
              // Probably the same record: compare, then keep or add (never merged).
              const name = `${id}-choice`;
              return (
                <div className="resume-review-row resume-review-duplicate" key={item.key}>
                  <p className="resume-review-note">Possible duplicate - compare before adding.</p>
                  <div className="resume-review-compare">
                    <div>
                      <span className="resume-review-label">In your profile</span>
                      <strong className="profile-break">{item.existing?.title || item.duplicate_of}</strong>
                      {item.existing?.text && item.existing.text !== item.existing.title && <span className="profile-break profile-muted">{item.existing.text}</span>}
                    </div>
                    <div>
                      <span className="resume-review-label">In the new resume</span>
                      <span className="profile-break">{item.text}</span>
                      {itemDetailText(item.details) && <span className="profile-break profile-muted resume-review-details">{itemDetailText(item.details)}</span>}
                    </div>
                  </div>
                  <div className="resume-review-choices" role="radiogroup" aria-label={`${item.text}: keep or add`}>
                    <label>
                      <input type="radio" name={name} checked={!choices.items[key]} onChange={() => setChoices((current) => ({ ...current, items: { ...current.items, [key]: false } }))} />
                      Keep existing only
                    </label>
                    <label>
                      <input type="radio" name={name} checked={Boolean(choices.items[key])} onChange={() => setChoices((current) => ({ ...current, items: { ...current.items, [key]: true } }))} />
                      Also add as a new record
                    </label>
                  </div>
                </div>
              );
            }
            return (
              <div className="resume-review-row" key={item.key}>
                <input type="checkbox" id={id} checked={Boolean(choices.items[key])} onChange={() => toggle("items", key)} />
                <label htmlFor={id}>
                  <span className="profile-break">{item.text}</span>
                  {itemDetailText(item.details) && <span className="profile-break profile-muted resume-review-details">{itemDetailText(item.details)}</span>}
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

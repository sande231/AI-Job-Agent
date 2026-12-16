import { useState } from "react";
import { countLabel } from "../../text";

import { getErrorMessage } from "../../api";
import { decisionBody, defaultDecisions, displayValue, sourceBadge } from "../../profile";

function ResumeReviewPanel({ review, version, onApply, onDiscard }) {
  // The profile version this review was shown for (sent with Apply).
  const [baseVersion] = useState(version);
  const [decisions, setDecisions] = useState(() => defaultDecisions(review));
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");

  const toggleField = (field) =>
    setDecisions((d) => ({ ...d, fields: { ...d.fields, [field]: !d.fields[field] } }));
  const toggleSkill = (key) =>
    setDecisions((d) => ({ ...d, skills: { ...d.skills, [key]: !d.skills[key] } }));

  const run = async (kind, action) => {
    try {
      setBusy(kind);
      setError("");
      await action();
    } catch (err) {
      setError(getErrorMessage(err));
      setBusy("");
    }
  };

  const fields = review.fields || [];
  const skills = review.skills || [];
  const chosen = decisionBody(review, decisions);
  const chosenCount = chosen.accept_fields.length + chosen.accept_skills.length;

  return (
    <section className="resume-review-panel" aria-labelledby="resume-review-title">
      <h2 id="resume-review-title">Review your new resume</h2>
      <p>
        {review.filename ? <strong>{review.filename}</strong> : "Your new resume"} differs
        from your saved profile. Nothing has changed yet - tick the changes you
        want. Values you entered yourself are not ticked by default.
      </p>

      {error && <div className="discovery-error" role="alert">{error}</div>}

      {fields.length > 0 && (
        <div className="resume-review-group">
          <h3>Profile fields</h3>
          {fields.map((change) => {
            const badge = sourceBadge(change.current_source, change.current);
            const id = `review-field-${change.field}`;
            return (
              <div className={`resume-review-row${change.current_source === "manual" ? " manual" : ""}`} key={change.field}>
                <input
                  type="checkbox"
                  id={id}
                  checked={Boolean(decisions.fields[change.field])}
                  onChange={() => toggleField(change.field)}
                />
                <label htmlFor={id}>
                  <strong>{change.label}</strong>
                  <span className={`profile-source-badge ${badge.tone}`}>{badge.label}</span>
                  <span className="resume-review-values">
                    <span className="resume-review-old">Now: {displayValue(change.current)}</span>
                    <span className="resume-review-new">New resume: {displayValue(change.proposed)}</span>
                  </span>
                  {change.current_source === "manual" && (
                    <span className="resume-review-note">
                      {change.current ? "You entered the current value yourself." : "You cleared this field on purpose."}
                    </span>
                  )}
                </label>
              </div>
            );
          })}
        </div>
      )}

      {skills.length > 0 && (
        <div className="resume-review-group">
          <h3>Skills</h3>
          {skills.map((change) => {
            const key = `${change.action}:${change.skill}`;
            const id = `review-skill-${change.action}-${change.skill}`.replace(/[^\w-]/g, "_");
            return (
              <div className="resume-review-row" key={key}>
                <input type="checkbox" id={id} checked={Boolean(decisions.skills[key])} onChange={() => toggleSkill(key)} />
                <label htmlFor={id}>
                  <strong>{change.action === "add" ? `Add ${change.skill}` : `Remove ${change.skill}`}</strong>
                  <span className="resume-review-note">{change.reason}</span>
                </label>
              </div>
            );
          })}
        </div>
      )}

      <div className="profile-edit-actions">
        <button type="button" className="secondary-button" disabled={Boolean(busy)} onClick={() => run("discard", onDiscard)}>
          {busy === "discard" ? "Discarding..." : "Discard new resume"}
        </button>
        <button
          type="button"
          className="resume-upload-button"
          disabled={Boolean(busy)}
          onClick={() => run("apply", () => onApply(chosen, baseVersion))}
        >
          {busy === "apply"
            ? "Applying..."
            : chosenCount
              ? `Use new resume + ${countLabel(chosenCount, "selected change")}`
              : "Use new resume, keep my profile values"}
        </button>
      </div>
    </section>
  );
}

export default ResumeReviewPanel;

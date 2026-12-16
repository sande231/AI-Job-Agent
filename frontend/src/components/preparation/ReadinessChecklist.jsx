import { AlertCircle, ListChecks } from "lucide-react";

import { checklistProgress } from "../../preparation";
import Button from "../ui/Button";
import { SkeletonBlock } from "../ui/LoadingSkeleton";

// "Preparation progress": how much of the preparation the user has marked
// as done. Never means the application was submitted.
export function PrepProgress({ items, values, compact = false }) {
  const progress = checklistProgress(items, values);

  return (
    <div className={`prep-progress${compact ? " is-compact" : ""}`}>
      <div className="prep-progress-text">
        <span className="prep-progress-label">Preparation progress</span>
        <span className="prep-progress-value">
          {progress.done} of {progress.total} done
        </span>
      </div>
      <div
        className="prep-progress-track"
        role="progressbar"
        aria-label="Preparation progress"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={progress.percent}
        aria-valuetext={`${progress.done} of ${progress.total} preparation tasks done (${progress.percent}%)`}
      >
        <span className="prep-progress-fill" style={{ width: `${progress.percent}%` }} />
      </div>
    </div>
  );
}

// The readiness checklist: the user ticks each item by hand. Optional
// items can be marked "Not applicable" (they then do not count). Only
// these item states are saved, never any answer text.
function ReadinessChecklist({ checklist, applicationId }) {
  const { status, items, values, editable, saving, saveError, error, setItem, reload } = checklist;
  const progress = checklistProgress(items, values);

  if (status === "loading") {
    return (
      <div className="prep-checklist" role="status" aria-busy="true">
        <span className="sr-only">Loading the checklist...</span>
        <SkeletonBlock height={180} radius={10} />
      </div>
    );
  }

  if (status === "error") {
    return (
      <div className="prep-checklist">
        <p className="detail-notice tone-warning" role="alert">
          <AlertCircle size={16} aria-hidden="true" />
          <span>The checklist could not be loaded: {error}</span>
        </p>
        <Button variant="secondary" size="sm" onClick={reload}>
          Try again
        </Button>
      </div>
    );
  }

  return (
    <section className="prep-checklist" aria-labelledby={`prep-checklist-${applicationId}`}>
      <div className="prep-checklist-head">
        <h3 id={`prep-checklist-${applicationId}`}>
          <ListChecks size={16} aria-hidden="true" /> Readiness checklist
        </h3>
        {/* The progress bar is in the page header; one bar is enough. */}
        <span className="prep-checklist-count">
          {progress.done} of {progress.total} done
        </span>
      </div>
      <p className="prep-checklist-note">
        Tick items yourself as you finish them. This is about preparation only: 100% does not mean the application was submitted. Apply on the employer&rsquo;s site, then use Mark as Applied.
      </p>

      {saveError && (
        <p className="detail-notice tone-warning" role="alert">
          <AlertCircle size={16} aria-hidden="true" />
          <span>{saveError}</span>
        </p>
      )}

      <ul className="prep-checklist-list">
        {items.map((item) => {
          const value = values[item.id];
          const id = `check-${applicationId}-${item.id}`;
          const notApplicable = value === "not_applicable";
          return (
            <li key={item.id} className={`prep-check${notApplicable ? " is-na" : ""}${value === "done" ? " is-done" : ""}`}>
              <input
                id={id}
                type="checkbox"
                checked={value === "done"}
                disabled={!editable || notApplicable || saving === item.id}
                onChange={(event) => setItem(item.id, event.target.checked ? "done" : "todo")}
              />
              <div className="prep-check-text">
                <label htmlFor={id}>
                  {item.label}
                  {item.optional && <span className="prep-check-optional"> (if needed)</span>}
                </label>
                {notApplicable && <span className="prep-check-state">Not applicable</span>}
              </div>
              {item.optional && editable && (
                <button
                  type="button"
                  className="link-button prep-check-na"
                  aria-pressed={notApplicable}
                  disabled={saving === item.id}
                  onClick={() => setItem(item.id, notApplicable ? "todo" : "not_applicable")}
                >
                  {notApplicable ? "Needed after all" : "Not applicable"}
                  <span className="sr-only">: {item.label}</span>
                </button>
              )}
            </li>
          );
        })}
      </ul>
      {!editable && <p className="prep-checklist-note">Read-only: the checklist can only be changed while the application is Saved or Preparing.</p>}
      <p className="sr-only" role="status">
        {saving ? "Saving..." : ""}
      </p>
    </section>
  );
}

export default ReadinessChecklist;

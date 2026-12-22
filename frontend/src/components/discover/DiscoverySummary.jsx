import { useId, useState } from "react";
import { AlertCircle, Loader2, Radar, Sparkles, X } from "lucide-react";

import { countLabel } from "../../text";
import Button from "../ui/Button";

// Phase 4B (correction A): the counts of the run, folded away.
function RunCounts({ run }) {
  const [open, setOpen] = useState(false);
  const id = useId();
  if (!run) return null;
  return (
    <div className="run-counts">
      <p className="run-summary-detail">
        {run.headline}.{" "}
        <button type="button" className="link-button" aria-expanded={open} aria-controls={id} onClick={() => setOpen((v) => !v)}>
          {open ? "Hide details" : "Show details"}
        </button>
      </p>
      {open && (
        <dl id={id} className="run-counts-list">
          {run.rows.map(([label, value]) => (
            <div key={label} className="run-counts-row">
              <dt>{label}</dt>
              <dd>{value}</dd>
            </div>
          ))}
        </dl>
      )}
    </div>
  );
}

function RunSummary({ summary, planText, onDismiss }) {
  const details = [
    summary.duplicates && `${summary.duplicates} already discovered`,
    summary.changedDescriptions && `${summary.changedDescriptions} with a changed description`,
    summary.preferences && `${summary.preferences} not fitting your preferences`,
    summary.lowScore && `${summary.lowScore} below the review threshold`,
    summary.noDescription && `${summary.noDescription} without a description`,
    summary.aiFailed && `${summary.aiFailed} where the AI analysis failed`,
  ].filter(Boolean);

  const notes = Array.isArray(summary.providerNotes) ? summary.providerNotes : [];
  // Phase 4B: saved postings can include more sources of jobs already saved;
  // the headline counts new jobs, like the run's counts below it.
  const newJobs = typeof summary.newJobs === "number" ? summary.newJobs : summary.saved;
  const postingsOnly = newJobs !== summary.saved;

  return (
    <div className={`run-summary${summary.incomplete ? " is-incomplete" : ""}`} role="status">
      <div>
        <p className="run-summary-title">
          {summary.incomplete ? "Discovery incomplete" : "Discovery complete"}
          {summary.checked !== null && ` · ${countLabel(summary.checked, "job")} checked`} ·{" "}
          {countLabel(newJobs, "new job")} saved · {summary.skipped} skipped
        </p>
        {summary.saved > 0 && summary.recommended !== null && (
          <p className="run-summary-detail">
            {summary.recommended} of the {postingsOnly ? "saved postings" : "new jobs"} {summary.recommended === 1 ? "is" : "are"} in
            “Recommended”; the rest are in “Other saved”. Compared with your profile on this server - no AI was used.
          </p>
        )}
        {summary.run?.partialMessage && <p className="run-summary-detail run-summary-note">{summary.run.partialMessage}</p>}
        {summary.run?.hiddenSaved > 0 && (
          <p className="run-summary-detail run-summary-note">
            {countLabel(summary.run.hiddenSaved, "saved posting is", "saved postings are")} from a source you hid, so{" "}
            {summary.run.hiddenSaved === 1 ? "it is" : "they are"} not shown. Kept, not deleted.
          </p>
        )}
        <RunCounts run={summary.run} />
        {notes.map((note) => (
          <p key={note} className="run-summary-detail run-summary-note">
            {note}
          </p>
        ))}
        {details.length > 0 && <p className="run-summary-detail">Skipped: {details.join(", ")}.</p>}
        {(summary.notEnoughInformation > 0 || summary.needsReview > 0) && (
          <p className="run-summary-detail">
            In “Other saved”:{" "}
            {[
              summary.notEnoughInformation > 0 &&
                `${countLabel(summary.notEnoughInformation, "posting")} without enough information to compare`,
              summary.needsReview > 0 && `${countLabel(summary.needsReview, "analysis", "analyses")} with claims that could not be verified`,
            ]
              .filter(Boolean)
              .join(", ")}
            .
          </p>
        )}
        {planText && <p className="run-summary-detail">{planText}</p>}
      </div>
      <Button variant="ghost" size="sm" iconOnly icon={X} onClick={onDismiss}>
        Dismiss summary
      </Button>
    </div>
  );
}

// Live search actions (with what each one costs), the search preferences
// in use, and the status of the last run. Nothing here runs by itself.
function DiscoverySummary({
  preferences,
  onEditPreferences,
  onOpenTrends,
  onOpenSources,
  onPreview,
  onDiscover,
  previewing,
  discovering,
  error,
  onRetry,
  lastRun,
  planText,
  onDismissRun,
  notice,
}) {
  const [open, setOpen] = useState(false);
  const listId = useId();
  const busy = previewing || discovering;
  const values = Array.isArray(preferences) ? preferences.flatMap((group) => group.values) : [];

  return (
    <section className="discovery-summary" aria-label="Live job search">
      <div className="ds-row">
        <div className="ds-prefs">
          <span className="ds-label">Search preferences</span>
          {preferences === null ? (
            <span className="detail-muted">Loading...</span>
          ) : preferences === "error" ? (
            <span className="detail-muted">Could not load your preferences.</span>
          ) : values.length === 0 ? (
            <span className="detail-muted">
              None set - the default internship searches are used.{" "}
              <button type="button" className="link-button" onClick={onEditPreferences}>
                Set preferences
              </button>
            </span>
          ) : (
            <>
              {open ? (
                <ul id={listId} className="ds-pref-groups">
                  {preferences.map((group) => (
                    <li key={group.key}>
                      <span className="ds-pref-group-label">{group.label}:</span> {group.values.join(", ")}
                    </li>
                  ))}
                </ul>
              ) : (
                <ul id={listId} className="ds-pref-chips">
                  {values.slice(0, 4).map((value) => (
                    <li key={value} className="ds-pref-chip">
                      {value}
                    </li>
                  ))}
                  {values.length > 4 && <li className="ds-pref-more">+{values.length - 4} more</li>}
                </ul>
              )}
              <button
                type="button"
                className="link-button"
                aria-expanded={open}
                aria-controls={listId}
                onClick={() => setOpen((value) => !value)}
              >
                {open ? "Show less" : "Show details"}
              </button>
              <button type="button" className="link-button" onClick={onEditPreferences}>
                Edit
              </button>
            </>
          )}
        </div>

        <div className="ds-actions">
          <div className="ds-action">
            <Button variant="secondary" icon={Radar} onClick={onPreview} disabled={busy}>
              {previewing ? "Loading live jobs..." : "Preview Live Jobs"}
            </Button>
            <span className="ds-cost">Job search only · no AI</span>
          </div>
          <div className="ds-action">
            <Button variant="primary" icon={Sparkles} onClick={onDiscover} disabled={busy}>
              {discovering ? "Finding jobs..." : "Find & Save Jobs"}
            </Button>
            <span className="ds-cost">Job search · matched on this server · no AI</span>
          </div>
        </div>
      </div>
      {(onOpenTrends || onOpenSources) && (
        <div className="ds-trends">
          {onOpenTrends && (
            <button type="button" className="link-button" onClick={onOpenTrends}>
              What your saved jobs ask for
            </button>
          )}
          {onOpenSources && (
            <button type="button" className="link-button" onClick={onOpenSources} aria-haspopup="dialog">
              Manage sources
            </button>
          )}
          <span className="ds-cost">Counted on this server · no AI</span>
        </div>
      )}

      {busy && (
        <div className="run-progress" role="status">
          <Loader2 className="spin" size={16} aria-hidden="true" />
          {discovering
            ? "Searching the job board, saving new jobs and comparing them with your profile (no AI). The lists below show your earlier results until it finishes."
            : "Loading live listings from the job board. Live Results shows the earlier preview until it finishes."}
        </div>
      )}

      {error && !busy && (
        <div className="run-error" role="alert">
          <AlertCircle size={16} aria-hidden="true" />
          <span>{error}</span>
          {onRetry && (
            <Button variant="secondary" size="sm" onClick={onRetry}>
              Try again
            </Button>
          )}
        </div>
      )}

      {notice && !busy && <p className="run-notice" role="status">{notice}</p>}

      {/* An older run's success summary never sits next to a newer failure. */}
      {lastRun && !busy && !error && <RunSummary summary={lastRun} planText={planText} onDismiss={onDismissRun} />}
    </section>
  );
}

export default DiscoverySummary;

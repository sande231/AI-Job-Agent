import { useState } from "react";
import { AlertTriangle, ArrowRight, CalendarClock, CheckCircle2, Circle, ExternalLink, FileText, Info, MinusCircle, Send } from "lucide-react";

import { formatFullDay } from "../../applications";
import { canPrepare, checklistProgress, finalReviewIssues } from "../../preparation";
import MarkAppliedDialog from "../applications/MarkAppliedDialog";
import Button from "../ui/Button";
import MatchBadge from "../applications/MatchBadge";
import PrepSection from "./PrepSection";

// The last look before applying on the employer's site. Nothing is
// submitted from here. "Mark as Applied" only updates the tracker, after
// the existing confirmation with the date; opening the posting changes
// nothing.
function FinalReviewSection({ application, checklist, materials, missing, answerWarnings, unsaved, unsavedSections = [], analysisJob, onOpenSection, onMarkApplied, now = new Date() }) {
  const [dialog, setDialog] = useState(null);
  const editable = canPrepare(application);
  const documents = materials.status === "ready" ? materials.documents : [];
  const items = checklist.status === "ready" ? checklist.items : [];
  const values = checklist.status === "ready" ? checklist.values : {};
  const progress = checklistProgress(items, values);
  const issues = finalReviewIssues({ application, checklistItems: items, checklistValues: values, documents, missing, answerWarnings, unsaved, unsavedSections, documentsStatus: materials.status, analysisJob, now });

  const confirm = async (date) => {
    setDialog((current) => ({ ...current, busy: true, error: "" }));
    const result = await onMarkApplied(date);
    if (result.ok) setDialog(null);
    else setDialog((current) => ({ ...current, busy: false, error: result.error }));
  };

  return (
    <PrepSection
      id="final"
      title="Final review"
      description={
        editable
          ? "A last check before you apply on the employer's site. Nothing is submitted from this app."
          : `This application is ${application.status}. Here is what was prepared for it.`
      }
    >
      <dl className="prep-final-facts">
        <div>
          <dt>Job</dt>
          <dd>
            {application.title} · {application.company}
          </dd>
        </div>
        <div>
          <dt>Match</dt>
          <dd>
            <MatchBadge application={application} />
          </dd>
        </div>
        <div>
          <dt>Deadline</dt>
          <dd>
            <CalendarClock size={14} aria-hidden="true" /> {application.deadline ? formatFullDay(application.deadline) : "No deadline saved"}
          </dd>
        </div>
        <div>
          <dt>Preparation progress</dt>
          <dd>
            {checklist.status === "ready" ? `${progress.done} of ${progress.total} done (${progress.percent}%)` : checklist.status === "loading" ? "Loading..." : "Checklist not loaded"}
          </dd>
        </div>
      </dl>

      <div className="prep-final-grid">
        <section aria-labelledby="prep-final-tasks">
          <h3 id="prep-final-tasks">Reviewed tasks</h3>
          {checklist.status === "ready" ? (
            <ul className="prep-final-list">
              {items.map((item) => {
                const value = values[item.id];
                const Icon = value === "done" ? CheckCircle2 : value === "not_applicable" ? MinusCircle : Circle;
                return (
                  <li key={item.id} className={`is-${value || "todo"}`}>
                    <Icon size={16} aria-hidden="true" />
                    <span>{item.label}</span>
                    <span className="sr-only">: {value === "done" ? "done" : value === "not_applicable" ? "not applicable" : "not done"}</span>
                  </li>
                );
              })}
            </ul>
          ) : checklist.status === "loading" ? (
            <p className="prep-muted" role="status">
              Loading the checklist...
            </p>
          ) : (
            <div className="prep-final-unavailable">
              <p className="detail-notice tone-warning" role="alert">
                <AlertTriangle size={16} aria-hidden="true" />
                <span>The checklist could not be loaded.</span>
              </p>
              <Button variant="secondary" size="sm" onClick={checklist.reload}>
                Try again
              </Button>
            </div>
          )}
          {editable && checklist.status === "ready" && values.final_review !== "done" && (
            <Button variant="secondary" size="sm" icon={CheckCircle2} disabled={Boolean(checklist.saving)} onClick={() => checklist.setItem("final_review", "done")}>
              Mark final review as done
            </Button>
          )}
        </section>

        <section aria-labelledby="prep-final-docs">
          <h3 id="prep-final-docs">Saved documents</h3>
          {materials.status === "loading" ? (
            <p className="prep-muted" role="status">
              Loading saved documents...
            </p>
          ) : materials.status === "error" ? (
            <div className="prep-final-unavailable">
              <p className="detail-notice tone-warning" role="alert">
                <AlertTriangle size={16} aria-hidden="true" />
                <span>Saved documents could not be loaded{materials.error ? `: ${materials.error}` : "."}</span>
              </p>
              <Button variant="secondary" size="sm" onClick={materials.reload}>
                Try again
              </Button>
            </div>
          ) : documents.length ? (
            <ul className="prep-final-list">
              {documents.map((doc) => (
                <li key={doc.id}>
                  <FileText size={16} aria-hidden="true" />
                  <span>
                    {doc.title} <span className="prep-muted">· v{doc.current_version} · {doc.review_state === "reviewed" ? "reviewed" : "draft"}</span>
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="prep-muted">No documents saved for this application.</p>
          )}
          <Button variant="ghost" size="sm" icon={ArrowRight} onClick={() => onOpenSection("documents")}>
            Open Documents
          </Button>
        </section>
      </div>

      <section aria-labelledby="prep-final-issues" className="prep-final-issues">
        <h3 id="prep-final-issues">{editable ? "Still to check" : "Left open while preparing"}</h3>
        {issues.length === 0 ? (
          <p className="detail-notice tone-success">
            <CheckCircle2 size={16} aria-hidden="true" />
            <span>Nothing outstanding in this workspace. You still decide when your application is ready.</span>
          </p>
        ) : (
          <ul className="prep-final-issue-list">
            {issues.map((issue) => (
              <li key={issue.kind} className={`detail-notice tone-${issue.tone}`}>
                {issue.tone === "warning" ? <AlertTriangle size={16} aria-hidden="true" /> : <Info size={16} aria-hidden="true" />}
                <span>{issue.text}</span>
                {issue.links?.map((link) => (
                  <button key={link.section} type="button" className="link-button" onClick={() => onOpenSection(link.section)}>
                    {link.label}
                  </button>
                ))}
                {issue.section && (
                  <button type="button" className="link-button" onClick={() => onOpenSection(issue.section)}>
                    Review
                  </button>
                )}
              </li>
            ))}
          </ul>
        )}
      </section>

      <div className="prep-final-apply">
        {application.job_url ? (
          <a className="btn btn-secondary btn-md" href={application.job_url} target="_blank" rel="noopener noreferrer">
            <ExternalLink className="btn-icon" size={18} aria-hidden="true" />
            Open the original posting
            <span className="sr-only">(opens the employer's site in a new tab)</span>
          </a>
        ) : (
          <p className="prep-muted">No link to the original posting is saved.</p>
        )}
        {editable && (
          <Button variant="primary" icon={Send} disabled={unsaved} onClick={() => setDialog({ busy: false, error: "" })}>
            Mark as Applied...
          </Button>
        )}
      </div>
      {editable && (
        <p className="prep-muted prep-final-note">
          Apply on the employer&rsquo;s site yourself. Opening the posting does not change the status; only Mark as Applied does, after you confirm the date.
          {unsaved ? " Save or discard your unsaved changes first." : ""} Private answers typed in this tab are cleared when you mark it as applied.
        </p>
      )}
      {!editable && application.date_applied && <p className="prep-muted">Applied on {formatFullDay(application.date_applied)}.</p>}

      {dialog && <MarkAppliedDialog application={application} busy={dialog.busy} error={dialog.error} onConfirm={confirm} onCancel={() => setDialog(null)} />}
    </PrepSection>
  );
}

export default FinalReviewSection;

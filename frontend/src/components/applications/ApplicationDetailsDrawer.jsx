import { useEffect, useId, useRef, useState } from "react";
import {
  AlertTriangle,
  ArrowLeft,
  CalendarClock,
  CheckCircle2,
  ClipboardCheck,
  ClipboardList,
  ExternalLink,
  FileText,
  Info,
  NotebookPen,
  Settings2,
  Sparkles,
  Trash2,
  X,
} from "lucide-react";

import {
  appliedDateError,
  formatDateTime,
  formatFullDay,
  interviewInputValue,
  interviewValue,
  isLegacyStatus,
  isSubmitted,
  moveOptions,
  nextActions,
  parseDateTime,
  todayIso,
} from "../../applications";
import { STATUSES, canMarkAsApplied } from "../../lifecycle";
import { safeLink } from "../../profile";
import { registerUnsaved } from "../../unsavedChanges";
import { useDialogFocus } from "../../useDialogFocus";
import CompanyMark from "../discover/CompanyMark";
import Section from "../discover/DetailSection";
import JobDescription from "../discover/JobDescription";
import Button from "../ui/Button";
import ConfirmDialog from "../ui/ConfirmDialog";
import StatusBadge from "../ui/StatusBadge";
import ApplicationAnalysis from "./ApplicationAnalysis";
import ApplicationNextAction from "./ApplicationNextAction";
import ApplicationNotes from "./ApplicationNotes";
import MatchBadge from "./MatchBadge";

// Where each next action takes you inside the drawer.
const ACTION_TARGETS = {
  prepare: ["preparation", "[data-open-workspace]"],
  notes: ["notes", "[data-notes-input], [data-notes-edit]"],
  interview: ["interview", "[data-interview-input]"],
  "interview-prep": ["interview", "[data-interview-prep]"],
  "applied-date": ["manage", "[data-applied-date]"],
  review: ["manage", "[data-status-select]"],
  overview: ["overview", null],
};

function Fact({ label, children }) {
  return (
    <div className="app-fact">
      <dt>{label}</dt>
      <dd>{children}</dd>
    </div>
  );
}

function InlineStatus({ state }) {
  if (state.error) {
    return (
      <p className="detail-notice tone-error" role="alert">
        <AlertTriangle size={16} aria-hidden="true" />
        {state.error}
      </p>
    );
  }

  if (state.saved) {
    return (
      <p className="inline-status tone-success" role="status">
        <CheckCircle2 size={15} aria-hidden="true" />
        {state.saved}
      </p>
    );
  }

  return null;
}

// The details of one application: a drawer on the right on wide
// screens, a full-screen view with Back on phones. Every change goes
// through the page (which asks for confirmation where the lifecycle
// needs it); this component never changes a status on its own.
function ApplicationDetailsDrawer({
  application,
  now,
  phone,
  busy,
  initialAction = null,
  reviewItem = null,
  materials = null,
  onClose,
  onRequestMove,
  onRequestMarkApplied,
  onRequestDelete,
  onSaveNotes,
  onCorrectDate,
  onScheduleInterview,
  onGenerateMaterials,
  onViewAnalysis,
  onOpenPreparation = null,
  onOpenReview,
  onNavigate,
}) {
  const panelRef = useRef(null);
  const bodyRef = useRef(null);
  const titleId = useId();
  const stored = application.notes || "";

  const [notesDraft, setNotesDraft] = useState(() => (initialAction === "notes" ? stored : null));
  const [notesState, setNotesState] = useState({ saving: false, error: "", saved: false });
  const [discardOpen, setDiscardOpen] = useState(false);
  const [appliedDate, setAppliedDate] = useState("");
  const [dateState, setDateState] = useState({ error: "", saved: "" });
  const [interviewInput, setInterviewInput] = useState(() => interviewInputValue(application.interview_date));
  const [interviewState, setInterviewState] = useState({ error: "", saved: "" });
  const [materialsState, setMaterialsState] = useState({ busy: false, error: "" });
  const [materialsConfirm, setMaterialsConfirm] = useState(false);
  const [focusTarget, setFocusTarget] = useState(() => (initialAction ? { action: initialAction, n: 0 } : null));

  const notesDirty = notesDraft !== null && notesDraft !== stored;
  const dirtyRef = useRef(false);

  useEffect(() => {
    dirtyRef.current = notesDirty;
  });

  // Leaving the page (sidebar, header refresh, closing the tab) asks
  // first while notes are unsaved.
  useEffect(() => registerUnsaved("application-notes", () => dirtyRef.current), []);

  const requestClose = () => {
    if (dirtyRef.current) {
      setDiscardOpen(true);
      return;
    }

    onClose();
  };

  useDialogFocus(true, panelRef, requestClose);

  // Scroll to (and focus) the part a next action points at.
  useEffect(() => {
    if (!focusTarget || !bodyRef.current) {
      return;
    }

    const [section, selector] = ACTION_TARGETS[focusTarget.action] || ACTION_TARGETS.overview;
    const block = bodyRef.current.querySelector(`[data-section="${section}"]`);

    if (block) {
      bodyRef.current.scrollTop = block.offsetTop - 8;
      const control = selector ? block.querySelector(selector) : null;
      (control || block.querySelector("h3"))?.focus?.({ preventScroll: true });
    }
  }, [focusTarget]);

  const jumpTo = (action) => {
    if (action === "mark-applied") {
      onRequestMarkApplied(application);
      return;
    }

    if (action === "prepare" && onOpenPreparation) {
      onOpenPreparation(application);
      return;
    }

    if (action === "notes" && notesDraft === null) {
      setNotesDraft(stored);
    }

    setFocusTarget((current) => ({ action, n: (current?.n || 0) + 1 }));
  };

  const saveNotes = async (notes) => {
    setNotesState({ saving: true, error: "", saved: false });
    const result = await onSaveNotes(application, notes);

    if (result.ok) {
      setNotesDraft(null);
      setNotesState({ saving: false, error: "", saved: true });
    } else {
      setNotesState({ saving: false, error: result.duplicate ? "Another change to this application is still saving. Try again in a moment." : result.error, saved: false });
    }
  };

  const correctDate = async () => {
    const problem = appliedDateError(appliedDate);

    if (problem) {
      setDateState({ error: problem, saved: "" });
      return;
    }

    const result = await onCorrectDate(application, appliedDate);
    setDateState(result.ok ? { error: "", saved: `Applied date changed to ${formatFullDay(appliedDate)}.` } : { error: result.error, saved: "" });

    if (result.ok) {
      setAppliedDate("");
    }
  };

  const scheduleInterview = async () => {
    const value = interviewValue(interviewInput);

    if (!value) {
      setInterviewState({ error: "Pick a date and a time for the interview.", saved: "" });
      return;
    }

    const result = await onScheduleInterview(application, value);
    setInterviewState(result.ok ? { error: "", saved: "Interview saved." } : { error: result.error, saved: "" });
  };

  // Phase 3G: paid, so only after the confirmation dialog (it used to send
  // on the first click).
  const generateMaterials = async () => {
    setMaterialsConfirm(false);
    setMaterialsState({ busy: true, error: "" });
    const result = await onGenerateMaterials(application);
    setMaterialsState({ busy: false, error: result.ok ? "" : result.error || "Another change to this application is still running." });
  };

  const title = application.title || "Untitled position";
  const company = application.company || "Company not provided";
  const link = safeLink(application.job_url);
  const submitted = isSubmitted(application);
  const notApplied = canMarkAsApplied(application);
  const interview = parseDateTime(application.interview_date);
  const options = moveOptions(application);
  const legacy = isLegacyStatus(application.status);

  return (
    <div className="app-drawer-root">
      <div className="app-drawer-backdrop" aria-hidden="true" onClick={requestClose} />
      <div ref={panelRef} className="app-drawer" role="dialog" aria-modal="true" aria-labelledby={titleId} tabIndex={-1}>
        <header className="app-drawer-header">
          {phone ? (
            <button type="button" className="jd-back" onClick={requestClose} data-autofocus>
              <ArrowLeft size={16} aria-hidden="true" />
              Back to applications
            </button>
          ) : (
            <Button variant="ghost" size="sm" iconOnly icon={X} onClick={requestClose} className="app-drawer-close" data-autofocus>
              Close details
            </Button>
          )}
          <div className="app-drawer-heading">
            <CompanyMark company={application.company} size="lg" />
            <div className="app-drawer-titles">
              <h2 id={titleId} className="app-drawer-title">
                {title}
              </h2>
              <p className="app-drawer-company">{company}</p>
              <div className="app-drawer-badges">
                <StatusBadge status={application.status} />
                <MatchBadge application={application} />
                {busy && (
                  <span className="saving-pill" role="status">
                    Saving...
                  </span>
                )}
              </div>
            </div>
          </div>
          {/* Mark as Applied has its own button under Status and dates. */}
          {nextActions(application, now).some((action) => action.kind !== "mark-applied") && (
            <div className="app-drawer-next">
              <span className="app-drawer-next-label">Next</span>
              <ApplicationNextAction application={application} now={now} all onAction={jumpTo} exclude={["mark-applied"]} />
            </div>
          )}
        </header>

        <div className="app-drawer-body" ref={bodyRef}>
          {/* A. Overview */}
          <div data-section="overview">
            <Section title="Overview" icon={Info}>
              <dl className="app-facts">
                <Fact label="Location">{application.location || <span className="cell-muted">Not provided</span>}</Fact>
                <Fact label="Applied">
                  {application.date_applied ? formatFullDay(application.date_applied) || application.date_applied : submitted ? <span className="text-warning">Not recorded</span> : <span className="cell-muted">Not applied yet</span>}
                </Fact>
                <Fact label="Deadline">{application.deadline ? formatFullDay(application.deadline) || application.deadline : <span className="cell-muted">None saved</span>}</Fact>
                <Fact label="Interview">
                  {application.interview_date ? formatDateTime(application.interview_date, now) || application.interview_date : <span className="cell-muted">None scheduled</span>}
                </Fact>
                <Fact label="Posting">
                  {link ? (
                    <a href={link} target="_blank" rel="noreferrer" className="app-link">
                      Open original posting <ExternalLink size={13} aria-hidden="true" />
                      <span className="sr-only"> (opens in a new tab)</span>
                    </a>
                  ) : (
                    <span className="cell-muted">No link saved</span>
                  )}
                </Fact>
                <Fact label="Record">Application #{application.id}</Fact>
              </dl>
              <p className="detail-muted app-history-note">
                Only the current status and the dates above are stored - there is no status history.
              </p>
              <JobDescription text={application.description} jobUrl={application.job_url} />
            </Section>
          </div>

          {/* B. Status and dates */}
          <div data-section="manage">
            <Section title="Status and dates" icon={Settings2}>
              {reviewItem && (
                <div className="detail-notice tone-warning app-review-flags">
                  <AlertTriangle size={16} aria-hidden="true" />
                  <div>
                    <strong>Review statuses flagged this record.</strong> Nothing is changed automatically.
                    <ul>
                      {reviewItem.issues.map((issue) => (
                        <li key={issue.code}>
                          {issue.message} <em>{issue.suggestion}</em>
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>
              )}

              <div className="field">
                <label className="field-label" htmlFor={`${titleId}-status`}>
                  Status
                </label>
                <select
                  id={`${titleId}-status`}
                  className="field-input"
                  value={application.status || ""}
                  disabled={busy}
                  data-status-select
                  onChange={(event) => onRequestMove(application, event.target.value)}
                >
                  {legacy && <option value={application.status || ""}>{application.status || "No status"} (older status)</option>}
                  {STATUSES.map((status) => options.find((option) => option.status === status) || { status, disabled: false }).map((option) => (
                      <option key={option.status} value={option.status} disabled={option.disabled}>
                        {option.status}
                        {option.disabled ? " - mark as applied first" : ""}
                      </option>
                    ))}
                </select>
                <p className="field-hint">
                  {notApplied
                    ? "Not applied yet. Apply on the employer's site, then use Mark as Applied."
                    : "Moving back to Saved or Preparing clears the applied date; you will be asked first."}
                </p>
              </div>

              {notApplied && (
                <Button variant="primary" icon={CheckCircle2} onClick={() => onRequestMarkApplied(application)} disabled={busy}>
                  Mark as Applied
                </Button>
              )}

              {submitted && (
                <div className="field">
                  <label className="field-label" htmlFor={`${titleId}-applied`}>
                    Correct the applied date
                  </label>
                  <div className="field-row">
                    <input
                      id={`${titleId}-applied`}
                      type="date"
                      className="field-input"
                      value={appliedDate}
                      max={todayIso()}
                      min="2000-01-01"
                      data-applied-date
                      onChange={(event) => {
                        setAppliedDate(event.target.value);
                        setDateState({ error: "", saved: "" });
                      }}
                    />
                    <Button variant="secondary" onClick={correctDate} disabled={busy || !appliedDate}>
                      Save date
                    </Button>
                  </div>
                  <p className="field-hint">
                    {application.date_applied ? `Currently ${formatFullDay(application.date_applied) || application.date_applied}.` : "No applied date is recorded."}
                  </p>
                  <InlineStatus state={dateState} />
                </div>
              )}

              {application.status === "Withdrawn" && !application.date_applied && (
                <p className="detail-muted">Withdrawn before it was marked as applied, so it does not count as submitted.</p>
              )}
            </Section>
          </div>

          {/* C. AI analysis */}
          <div data-section="analysis">
            <Section title="Job match" icon={Sparkles} collapsible={phone} defaultOpen={!phone}>
              <ApplicationAnalysis application={application} onViewAnalysis={application.analysis_job_id ? () => onViewAnalysis(application) : null} />
            </Section>
          </div>

          {/* D. Preparation: everything lives in the preparation workspace (Phase 2D) */}
          {notApplied && (
            <div data-section="preparation">
              <Section title="Preparation" icon={ClipboardList}>
                <p className="detail-muted">
                  Personal information, resume review, cover letter, answer drafts, private questions and the readiness checklist are in the preparation workspace. Opening it changes nothing and uses no AI credits.
                </p>
                {onOpenPreparation && (
                  <Button variant="primary" icon={ClipboardList} onClick={() => onOpenPreparation(application)} data-open-workspace>
                    Open preparation workspace
                  </Button>
                )}
              </Section>
            </div>
          )}
          {!notApplied && onOpenPreparation && (
            <div data-section="preparation">
              <Section title="Preparation materials" icon={ClipboardList} collapsible={phone} defaultOpen={!phone}>
                <p className="detail-muted">Cover letters, answers and other documents saved while preparing stay viewable (read-only).</p>
                <Button variant="secondary" icon={FileText} onClick={() => onOpenPreparation(application, { viewOnly: true })} data-view-materials>
                  View saved materials
                </Button>
              </Section>
            </div>
          )}

          {/* E. Interview */}
          <div data-section="interview">
            <Section title="Interview" icon={CalendarClock}>
              <p className="app-interview-current">
                {interview
                  ? `${interview < now ? "Was" : "Scheduled"}: ${formatDateTime(application.interview_date, now)}`
                  : application.interview_date
                    ? `Saved as "${application.interview_date}" (not a date this app can read)`
                    : "No interview scheduled."}
              </p>
              {notApplied ? (
                <p className="detail-muted">Mark the job as applied before scheduling an interview.</p>
              ) : (
                <>
                  <div className="field">
                    <label className="field-label" htmlFor={`${titleId}-interview`}>
                      {application.interview_date ? "Change date and time" : "Date and time"}
                    </label>
                    <div className="field-row">
                      <input
                        id={`${titleId}-interview`}
                        type="datetime-local"
                        className="field-input"
                        value={interviewInput}
                        data-interview-input
                        onChange={(event) => {
                          setInterviewInput(event.target.value);
                          setInterviewState({ error: "", saved: "" });
                        }}
                      />
                      <Button variant="secondary" onClick={scheduleInterview} disabled={busy || !interviewInput}>
                        {application.interview_date ? "Update interview" : "Schedule interview"}
                      </Button>
                    </div>
                    {application.status !== "Interview" && <p className="field-hint">Saving an interview also sets the status to Interview.</p>}
                    <InlineStatus state={interviewState} />
                  </div>
                  <Button variant="ghost" size="sm" icon={Sparkles} onClick={() => onNavigate("interviews")} data-interview-prep>
                    Interview prep on the Interviews page
                  </Button>
                </>
              )}
            </Section>
          </div>

          {/* F. Notes */}
          <div data-section="notes">
            <Section title="Notes" icon={NotebookPen}>
              <ApplicationNotes
                application={application}
                draft={notesDraft}
                onDraftChange={(value) => {
                  setNotesDraft(value);
                  setNotesState((current) => ({ ...current, error: "", saved: false }));
                }}
                onSave={saveNotes}
                saving={notesState.saving}
                error={notesState.error}
                saved={notesState.saved}
              />
            </Section>
          </div>

          {/* G. Materials */}
          <div data-section="materials">
            <Section title="Application materials" icon={FileText} collapsible={phone} defaultOpen={!phone}>
              <div className="reanalyze-row">
                <Button variant="secondary" icon={Sparkles} onClick={() => setMaterialsConfirm(true)} disabled={busy || materialsState.busy}>
                  {materialsState.busy ? "Generating..." : materials ? "Generate again" : "Generate cover letter & tips"}
                </Button>
                <span className="credit-note">
                  <span className="credit-badge">Uses AI credits</span>
                  One AI request each time you press it.
                </span>
              </div>
              {notApplied && onOpenPreparation && (
                <p className="detail-muted">
                  Drafts here are not saved. To keep, edit and version a cover letter, use the{" "}
                  <button type="button" className="link-button" onClick={() => onOpenPreparation(application)}>
                    preparation workspace
                  </button>
                  .
                </p>
              )}
              {materialsState.error && (
                <p className="detail-notice tone-error" role="alert">
                  <AlertTriangle size={16} aria-hidden="true" />
                  {materialsState.error}
                </p>
              )}
              {materials && (
                <div className="app-materials">
                  <p className="detail-notice tone-info">
                    <Info size={16} aria-hidden="true" />
                    Drafts are not saved. They stay until you reload the page - copy what you want to keep.
                  </p>
                  <h4>Cover letter draft</h4>
                  <pre className="app-materials-letter">{materials.cover_letter || "No cover letter returned."}</pre>
                  <h4>Resume suggestions</h4>
                  {materials.resume_suggestions?.length > 0 ? (
                    <ul className="insight-list">
                      {materials.resume_suggestions.map((suggestion, index) => (
                        <li key={index}>{suggestion}</li>
                      ))}
                    </ul>
                  ) : (
                    <p className="detail-muted">No resume suggestions returned.</p>
                  )}
                  <h4>Skills to emphasize</h4>
                  {materials.skills_to_emphasize?.length > 0 ? (
                    <ul className="skill-chips">
                      {materials.skills_to_emphasize.map((skill, index) => (
                        <li key={`${skill}-${index}`} className="skill-chip tone-success">
                          {skill}
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p className="detail-muted">No skills returned.</p>
                  )}
                </div>
              )}
            </Section>
          </div>

          {/* H. More actions */}
          <div data-section="more">
            <Section title="More actions" icon={ClipboardCheck} collapsible={phone} defaultOpen={!phone}>
              <div className="app-more-actions">
                <Button variant="secondary" size="sm" icon={ClipboardCheck} onClick={onOpenReview}>
                  Review statuses
                </Button>
                {link && (
                  <a className="btn btn-secondary btn-sm" href={link} target="_blank" rel="noreferrer">
                    <ExternalLink className="btn-icon" size={16} aria-hidden="true" />
                    Open original posting
                    <span className="sr-only"> (opens in a new tab)</span>
                  </a>
                )}
              </div>
              <div className="danger-zone">
                <div>
                  <p className="danger-zone-title">Delete this application</p>
                  <p className="detail-muted">Removes it, its notes, dates, saved preparation materials and interview records from the tracker. The saved job analysis is kept.</p>
                </div>
                <Button variant="danger" size="sm" icon={Trash2} onClick={() => onRequestDelete(application)} disabled={busy}>
                  Delete...
                </Button>
              </div>
            </Section>
          </div>
        </div>
      </div>

      <ConfirmDialog
        open={materialsConfirm}
        title={materials ? "Generate the cover letter and tips again?" : "Generate a cover letter and tips?"}
        message="Uses AI credits: one request when you press Send. It is not retried automatically, and Cancel sends nothing. Your resume text (without your name, contact details or job preferences) and this job's title, company and description are sent. The result is shown here only and is not saved."
        confirmLabel="Send one request"
        onConfirm={generateMaterials}
        onCancel={() => setMaterialsConfirm(false)}
      />
      <ConfirmDialog
        open={discardOpen}
        tone="danger"
        title="Discard unsaved notes?"
        message="Your changes to the notes have not been saved."
        confirmLabel="Discard notes"
        cancelLabel="Keep editing"
        onConfirm={() => {
          setDiscardOpen(false);
          setNotesDraft(null);
          dirtyRef.current = false;
          onClose();
        }}
        onCancel={() => setDiscardOpen(false)}
      />
    </div>
  );
}

export default ApplicationDetailsDrawer;

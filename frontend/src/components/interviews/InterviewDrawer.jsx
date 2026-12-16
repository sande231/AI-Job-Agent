import { useId, useRef, useState } from "react";
import { AlertTriangle, Ban, BellRing, CalendarClock, ClipboardList, ExternalLink, History, Layers, NotebookPen, Pencil, RotateCcw, Trash2, Trophy, X } from "lucide-react";

import {
  OUTCOMES,
  attentionReasons,
  formatWhen,
  hasPassed,
  itemCompany,
  itemTitle,
  nextAction,
  outcomeLabel,
  parseDayKey,
  formatDayLabel,
  reminderInfo,
  roundMoment,
  roundName,
  safeMeetingLink,
  stateLabel,
  typeLabel,
} from "../../interviews";
import { useDialogFocus } from "../../useDialogFocus";
import CompanyMark from "../discover/CompanyMark";
import DetailSection from "../discover/DetailSection";
import Button from "../ui/Button";
import ConfirmDialog from "../ui/ConfirmDialog";
import CopyButton from "../ui/CopyButton";
import StatusBadge from "../ui/StatusBadge";
import { ItemWhen, PrepMeter, StateBadge } from "./InterviewBits";

function Fact({ label, children }) {
  return (
    <div className="app-fact">
      <dt>{label}</dt>
      <dd>{children}</dd>
    </div>
  );
}

const missing = <span className="detail-muted">Not added</span>;

// Record what happened after the interview. Only for an interview whose
// time has passed; the application status is not changed.
function OutcomeForm({ item, onSave, onCancel }) {
  const id = useId();
  const round = item.round;
  const [values, setValues] = useState({ outcome: round.outcome || "awaiting", follow_up_date: round.follow_up_date || "", next_steps: round.next_steps || "" });
  const [state, setState] = useState({ busy: false, error: "" });
  const set = (key) => (event) => setValues((current) => ({ ...current, [key]: event.target.value }));

  const save = async () => {
    setState({ busy: true, error: "" });
    const result = await onSave({ state: "completed", outcome: values.outcome, follow_up_date: values.follow_up_date || null, next_steps: values.next_steps });
    if (!result.ok) setState({ busy: false, error: result.error });
  };

  return (
    <ConfirmDialog
      open
      title="Record the outcome"
      message="Marks this interview as completed. The application stays at its current status - change it on the Applications page when you are ready. Nothing is sent."
      confirmLabel="Save outcome"
      busy={state.busy}
      error={state.error}
      onConfirm={save}
      onCancel={onCancel}
    >
      <div className="iv-outcome-fields">
        <div className="field">
          <label className="field-label" htmlFor={`${id}-outcome`}>
            What happened?
          </label>
          <select id={`${id}-outcome`} className="field-input" value={values.outcome} onChange={set("outcome")}>
            {OUTCOMES.map((outcome) => (
              <option key={outcome.id} value={outcome.id}>
                {outcome.label}
              </option>
            ))}
          </select>
        </div>
        <div className="field">
          <label className="field-label" htmlFor={`${id}-follow`}>
            Follow up on (optional)
          </label>
          <input id={`${id}-follow`} type="date" className="field-input" value={values.follow_up_date} onChange={set("follow_up_date")} />
        </div>
        <div className="field">
          <label className="field-label" htmlFor={`${id}-next`}>
            Next steps (optional)
          </label>
          <textarea id={`${id}-next`} className="field-input" rows={3} maxLength={2000} value={values.next_steps} onChange={set("next_steps")} />
        </div>
      </div>
    </ConfirmDialog>
  );
}

// Details of one interview: side drawer on wide screens, full screen on
// phones. Every change asks first when it removes or moves something.
function InterviewDrawer({ item, allItems, emailEnabled, now, busy, onClose, onEdit, onAddDetails, onAddRound, onPrepare, onUpdate, onCancelRound, onDeleteRound, onSyncDate, onOpenItem }) {
  const panelRef = useRef(null);
  const [confirm, setConfirm] = useState(null);
  const [error, setError] = useState("");
  const [outcomeOpen, setOutcomeOpen] = useState(false);
  useDialogFocus(true, panelRef, onClose);

  const round = item.round;
  const application = item.application;
  const reasons = attentionReasons(item, now);
  const action = nextAction(item, now);
  const passed = hasPassed(item.moment, now);
  const link = safeMeetingLink(round?.meeting_link);
  const siblings = (allItems || []).filter((other) => other.application.id === application.id && other.key !== item.key);
  const reminder = reminderInfo(item, emailEnabled);
  const history = Array.isArray(round?.schedule_history) ? round.schedule_history : [];
  const followUp = parseDayKey(round?.follow_up_date);
  const practice = item.practice;

  const runConfirmed = async (task) => {
    setError("");
    const result = await task();
    if (result.ok) {
      setConfirm(null);
      if (result.close) onClose();
    } else {
      setError(result.error);
    }
  };

  const primary = () => {
    if (action.kind === "outcome") setOutcomeOpen(true);
    else if (action.kind === "prepare" || action.kind === "notes") onPrepare(item, action.kind === "notes" ? "notes" : "overview");
    else if (action.kind === "edit") onEdit(item);
    else if (action.kind === "add-round") onAddRound(item);
    else onAddDetails(item);
  };

  return (
    <div className="app-drawer-root">
      <div className="app-drawer-backdrop" aria-hidden="true" onClick={onClose} />
      <div ref={panelRef} className="app-drawer iv-drawer" role="dialog" aria-modal="true" aria-labelledby="iv-drawer-title" tabIndex={-1} aria-busy={busy || undefined}>
        <div className="app-drawer-header">
          <Button variant="ghost" size="sm" iconOnly icon={X} onClick={onClose} className="app-drawer-close" data-autofocus>
            Close details
          </Button>
          <div className="app-drawer-heading">
            <CompanyMark company={application.company} size="lg" />
            <div className="app-drawer-titles">
              <h2 id="iv-drawer-title" className="app-drawer-title">
                {itemTitle(item)}
              </h2>
              <p className="app-drawer-company">
                {itemCompany(item)} · {roundName(item)}
              </p>
              <div className="app-drawer-badges">
                <StatusBadge status={application.status} />
                {item.state === "scheduled" && !passed && item.moment && !item.moment.invalid && <span className="status-badge tone-info">Scheduled</span>}
                <StateBadge item={item} now={now} />
              </div>
            </div>
          </div>
          {item.state !== "cancelled" && (
            <div className="app-drawer-next">
              <span className="app-drawer-next-label">Next step</span>
              <Button variant="primary" size="sm" onClick={primary} disabled={busy}>
                {action.label}
              </Button>
              {action.kind !== "prepare" && action.kind !== "notes" && (
                <Button variant="secondary" size="sm" icon={ClipboardList} onClick={() => onPrepare(item, "overview")}>
                  Preparation
                </Button>
              )}
            </div>
          )}
        </div>

        <div className="app-drawer-body">
          {reasons.length > 0 && (
            <div className="detail-notice tone-warning iv-reasons" role="note">
              <AlertTriangle size={16} aria-hidden="true" />
              <ul>
                {reasons.map((reason) => (
                  <li key={reason.code}>{reason.text}</li>
                ))}
              </ul>
            </div>
          )}
          {error && (
            <p className="detail-notice tone-error" role="alert">
              <AlertTriangle size={16} aria-hidden="true" />
              {error}
            </p>
          )}

          <DetailSection title="When and where" icon={CalendarClock}>
            <dl className="app-facts">
              <Fact label="Date and time">
                <ItemWhen item={item} now={now} />
              </Fact>
              <Fact label="Type">{round ? typeLabel(round.interview_type) : missing}</Fact>
              <Fact label="Length">{round?.duration_minutes ? `${round.duration_minutes} minutes` : missing}</Fact>
              <Fact label="Location">{round?.location || missing}</Fact>
              <Fact label="Meeting link">
                {link ? (
                  <span className="iv-link">
                    <a href={link} target="_blank" rel="noopener noreferrer">
                      Open link <ExternalLink size={12} aria-hidden="true" />
                      <span className="sr-only"> (opens in a new tab)</span>
                    </a>
                    <CopyButton text={link} label="Copy link" />
                  </span>
                ) : (
                  missing
                )}
              </Fact>
              <Fact label="Interviewers">{round?.interviewer_details ? <span className="iv-pre">{round.interviewer_details}</span> : missing}</Fact>
            </dl>
            {item.kind === "legacy" && <p className="detail-muted">This date was saved on the application without interview details. Add details to keep notes, rounds and an outcome.</p>}
          </DetailSection>

          {round?.notes && (
            <DetailSection title="Notes" icon={NotebookPen}>
              <p className="iv-pre">{round.notes}</p>
            </DetailSection>
          )}

          {round && (
            <DetailSection title="Outcome and follow-up" icon={Trophy}>
              <dl className="app-facts">
                <Fact label="State">{stateLabel(round.state)}</Fact>
                <Fact label="Outcome">{round.outcome ? outcomeLabel(round.outcome) : passed ? "Not recorded yet" : "After the interview"}</Fact>
                <Fact label="Follow up on">{followUp ? formatDayLabel(followUp, now) : missing}</Fact>
                <Fact label="Next steps">{round.next_steps ? <span className="iv-pre">{round.next_steps}</span> : missing}</Fact>
              </dl>
              {item.state === "scheduled" && !passed && <p className="detail-muted">You can record the outcome once the interview time has passed. It is never marked as completed for you.</p>}
            </DetailSection>
          )}

          <DetailSection title="Preparation" icon={ClipboardList}>
            <PrepMeter item={item} />
            <p className="detail-muted">
              {practice?.total ? `${practice.answered} of ${practice.total} practice questions have an answer; ${practice.practiced} practiced.` : "No practice questions saved yet."}
            </p>
            <Button variant="secondary" size="sm" onClick={() => onPrepare(item, "overview")}>
              Open interview preparation
            </Button>
          </DetailSection>

          <DetailSection title="Reminder" icon={BellRing}>
            <p className={`detail-notice tone-${reminder.tone === "neutral" ? "info" : reminder.tone}`}>{reminder.text}</p>
          </DetailSection>

          {siblings.length > 0 && (
            <DetailSection title="Other interviews for this application" icon={Layers}>
              <ul className="iv-siblings">
                {siblings.map((other) => (
                  <li key={other.key}>
                    <button type="button" className="link-button" onClick={() => onOpenItem(other)}>
                      {roundName(other)}
                    </button>
                    <span className="detail-muted"> · {formatWhen(other.moment, now)} · {other.state === "scheduled" ? (hasPassed(other.moment, now) ? "Outcome not recorded" : "Scheduled") : other.outcome ? outcomeLabel(other.outcome) : stateLabel(other.state)}</span>
                  </li>
                ))}
              </ul>
            </DetailSection>
          )}

          {history.length > 0 && (
            <DetailSection title="Schedule changes" icon={History}>
              <ol className="iv-history">
                {history
                  .slice()
                  .reverse()
                  .map((entry, index) => (
                    <li key={index}>
                      {formatWhen(roundMoment({ scheduled_at: entry.from, time_zone: entry.from_time_zone }), now)} → {formatWhen(roundMoment({ scheduled_at: entry.to, time_zone: entry.time_zone }), now)}
                      <span className="detail-muted"> (changed {String(entry.changed_at || "").slice(0, 16)} UTC)</span>
                    </li>
                  ))}
              </ol>
            </DetailSection>
          )}

          <section className="iv-drawer-actions" aria-label="Interview actions">
            {round && item.state !== "cancelled" && (
              <Button variant="secondary" icon={Pencil} onClick={() => onEdit(item)} disabled={busy}>
                Edit or reschedule
              </Button>
            )}
            {round && item.state === "scheduled" && passed && (
              <Button variant="secondary" icon={Trophy} onClick={() => setOutcomeOpen(true)} disabled={busy}>
                Record outcome
              </Button>
            )}
            {round && item.state === "completed" && (
              <Button variant="secondary" icon={RotateCcw} onClick={() => setConfirm("reopen")} disabled={busy}>
                Mark as not completed
              </Button>
            )}
            {round && item.state === "scheduled" && (
              <Button variant="secondary" icon={Ban} onClick={() => setConfirm("cancel")} disabled={busy}>
                Cancel interview
              </Button>
            )}
            {round && item.state === "cancelled" && (
              <Button variant="secondary" icon={RotateCcw} onClick={() => setConfirm("restore")} disabled={busy}>
                Restore interview
              </Button>
            )}
            {item.kind === "legacy" && (
              <Button variant="secondary" icon={Pencil} onClick={() => onAddDetails(item)} disabled={busy}>
                Add interview details
              </Button>
            )}
            {item.kind === "external" && (
              <>
                <Button variant="secondary" onClick={() => onAddRound(item)} disabled={busy}>
                  Add as a new round
                </Button>
                <Button variant="secondary" onClick={() => setConfirm("sync")} disabled={busy}>
                  Use the rounds&apos; date instead
                </Button>
              </>
            )}
            {round && (
              <Button variant="danger" icon={Trash2} onClick={() => setConfirm("delete")} disabled={busy} className="iv-delete">
                Delete
              </Button>
            )}
          </section>
        </div>
      </div>

      {outcomeOpen && round && (
        <OutcomeForm
          item={item}
          onCancel={() => setOutcomeOpen(false)}
          onSave={async (body) => {
            const result = await onUpdate(round, body, "Outcome saved. The application status was not changed.");
            if (result.ok) setOutcomeOpen(false);
            return result;
          }}
        />
      )}
      <ConfirmDialog
        open={confirm === "cancel"}
        title="Cancel this interview?"
        message={`It stays in your records as cancelled${item.roundCount > 1 ? " and the next scheduled round becomes the application's interview date" : " and the application no longer shows this date"}. The application status stays ${application.status}. Nobody is contacted.`}
        confirmLabel="Cancel interview"
        cancelLabel="Keep it"
        tone="danger"
        busy={busy}
        error={error}
        onConfirm={() => runConfirmed(() => onCancelRound(round))}
        onCancel={() => setConfirm(null)}
      />
      <ConfirmDialog
        open={confirm === "restore"}
        title="Restore this interview?"
        message={`It becomes scheduled again for ${formatWhen(item.moment, now)}.`}
        confirmLabel="Restore"
        busy={busy}
        error={error}
        onConfirm={() => runConfirmed(() => onUpdate(round, { state: "scheduled" }, "Interview restored."))}
        onCancel={() => setConfirm(null)}
      />
      <ConfirmDialog
        open={confirm === "reopen"}
        title="Mark as not completed?"
        message="The recorded outcome is removed. Your notes and follow-up stay."
        confirmLabel="Mark as not completed"
        busy={busy}
        error={error}
        onConfirm={() => runConfirmed(() => onUpdate(round, { state: "scheduled" }, "Outcome removed."))}
        onCancel={() => setConfirm(null)}
      />
      <ConfirmDialog
        open={confirm === "delete"}
        title="Delete this interview?"
        message="Its date, notes, outcome and follow-up are deleted permanently. Preparation for this application (checklist and practice questions) is kept. To keep a record instead, cancel it."
        confirmLabel="Delete permanently"
        tone="danger"
        busy={busy}
        error={error}
        onConfirm={() => runConfirmed(async () => ({ ...(await onDeleteRound(round)), close: true }))}
        onCancel={() => setConfirm(null)}
      />
      <ConfirmDialog
        open={confirm === "sync"}
        title="Remove the date saved on the application?"
        message={`The application shows ${formatWhen(item.moment, now)}, which matches none of its interview rounds. It will show the rounds' next date instead${siblings.some((other) => other.state === "scheduled" && other.moment) ? "" : " (none at the moment)"}. Your rounds are not changed.`}
        confirmLabel="Remove saved date"
        tone="danger"
        busy={busy}
        error={error}
        onConfirm={() => runConfirmed(async () => ({ ...(await onSyncDate(application.id)), close: true }))}
        onCancel={() => setConfirm(null)}
      />
    </div>
  );
}

export default InterviewDrawer;

import { useId, useState } from "react";
import { BookmarkCheck, Bookmark, CheckCircle2, ChevronDown, Circle, Info, Sparkles, Star, Trash2 } from "lucide-react";

import { LIMITS } from "../../interviewPrep";
import Button from "../ui/Button";
import ConfirmDialog from "../ui/ConfirmDialog";
import CopyButton from "../ui/CopyButton";

// A question the candidate asks the interviewer. There is nothing to
// answer: it can be saved for the interview, marked as a priority and as
// asked, and the interviewer's response can be written down afterwards.
// Notes written in an earlier version (stored as an "answer") are kept
// and shown read-only.
function AskQuestionCard({ question, draft, onDraft, expanded, onToggle, editable, onUpdate, onDelete, busy }) {
  const id = useId();
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const response = draft?.interviewer_response ?? question.interviewer_response ?? "";
  const changed = response !== (question.interviewer_response ?? "");
  const earlier = String(question.answer || "").trim();

  const flag = async (name) => {
    setError("");
    const result = await onUpdate({ [name]: !question[name] });
    if (!result.ok) setError(result.error);
  };

  const saveResponse = async () => {
    const result = await onUpdate({ interviewer_response: response });
    if (result.ok) {
      setSaved(true);
      setError("");
      onDraft(null);
    } else {
      setError(`${result.error} Your text is still here.`);
    }
  };

  return (
    <article className={`iq-card iq-ask-card${expanded ? " is-expanded" : ""}${changed ? " is-dirty" : ""}${question.priority ? " is-priority" : ""}`} aria-busy={busy || undefined}>
      <div className="iq-card-head">
        <button type="button" className="iq-toggle" aria-expanded={expanded} aria-controls={`${id}-body`} onClick={onToggle}>
          <ChevronDown size={18} aria-hidden="true" className="iq-chevron" />
          <span className="iq-question">{question.question}</span>
        </button>
        <div className="iq-badges">
          {question.source === "ai" && (
            <span className="status-badge tone-ai">
              <Sparkles size={12} aria-hidden="true" /> AI suggestion
            </span>
          )}
          {question.priority && (
            <span className="status-badge tone-warning">
              <Star size={12} aria-hidden="true" /> Priority
            </span>
          )}
          {question.saved_for_interview ? <span className="status-badge tone-info">Saved for interview</span> : <span className="status-badge tone-neutral">Not saved for interview</span>}
          {question.asked && (
            <span className="status-badge tone-success">
              <CheckCircle2 size={12} aria-hidden="true" /> Asked
            </span>
          )}
          {changed && <span className="status-badge tone-warning">Not saved yet</span>}
        </div>
      </div>

      <div id={`${id}-body`} className="iq-body" hidden={!expanded}>
        {question.hint && (
          <p className="iq-hint">
            <Info size={14} aria-hidden="true" /> {question.hint}
          </p>
        )}
        {question.ai_suggestion && (
          <div className="iq-suggestion">
            <p className="iq-suggestion-title">
              <Sparkles size={14} aria-hidden="true" /> Why it is worth asking (AI)
            </p>
            <p className="iv-pre">{question.ai_suggestion}</p>
          </div>
        )}

        {editable && (
          <div className="iq-ask-flags" role="group" aria-label="Plan for this question">
            <Button variant={question.saved_for_interview ? "primary" : "secondary"} size="sm" icon={question.saved_for_interview ? BookmarkCheck : Bookmark} aria-pressed={question.saved_for_interview} onClick={() => flag("saved_for_interview")} disabled={busy}>
              Save for interview
            </Button>
            <Button variant={question.priority ? "primary" : "secondary"} size="sm" icon={Star} aria-pressed={question.priority} onClick={() => flag("priority")} disabled={busy}>
              Priority
            </Button>
            <Button variant={question.asked ? "primary" : "secondary"} size="sm" icon={question.asked ? CheckCircle2 : Circle} aria-pressed={question.asked} onClick={() => flag("asked")} disabled={busy}>
              Asked
            </Button>
          </div>
        )}

        {earlier && (
          <div className="iq-ask-earlier">
            <p className="field-label">Your earlier notes</p>
            <p className="iv-pre">{earlier}</p>
            <CopyButton text={earlier} label="Copy" what="earlier notes" />
          </div>
        )}

        <div className="field">
          <label className="field-label" htmlFor={`${id}-response`}>
            The interviewer&apos;s response <span className="field-optional">(optional, after you ask)</span>
          </label>
          <textarea
            id={`${id}-response`}
            className="field-input"
            rows={3}
            maxLength={LIMITS.interviewer_response}
            value={response}
            readOnly={!editable}
            onChange={(event) => {
              setSaved(false);
              onDraft({ ...draft, interviewer_response: event.target.value });
            }}
          />
          <span className="field-hint">Saved in this app only; never sent to the AI.</span>
        </div>

        {error && (
          <p className="detail-notice tone-error" role="alert">
            {error}
          </p>
        )}
        {saved && !changed && (
          <p className="detail-notice tone-success" role="status">
            <CheckCircle2 size={14} aria-hidden="true" /> Saved.
          </p>
        )}

        {editable && (
          <div className="iq-actions">
            <Button variant="primary" size="sm" onClick={saveResponse} disabled={!changed || busy}>
              Save response
            </Button>
            <Button variant="ghost" size="sm" onClick={() => onDraft(null)} disabled={!changed}>
              Discard changes
            </Button>
            <Button variant="ghost" size="sm" icon={Trash2} className="iq-delete" onClick={() => setConfirmDelete(true)}>
              Delete question
            </Button>
          </div>
        )}
      </div>

      <ConfirmDialog
        open={confirmDelete}
        title="Delete this question?"
        message="The question and anything written for it are removed from this application."
        confirmLabel="Delete question"
        tone="danger"
        onConfirm={async () => {
          setConfirmDelete(false);
          const result = await onDelete();
          if (!result.ok) setError(result.error);
        }}
        onCancel={() => setConfirmDelete(false)}
      />
    </article>
  );
}

export default AskQuestionCard;

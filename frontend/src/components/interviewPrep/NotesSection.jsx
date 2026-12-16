import { useId, useState } from "react";
import { AlertTriangle, CheckCircle2, Info, Mail, Sparkles } from "lucide-react";

import { OUTCOMES, hasPassed, roundMoment } from "../../interviews";
import { LIMITS, NOTE_FIELDS as FIELDS, answerSaveBlock, notesChanged, notesForm, placeholders } from "../../interviewPrep";
import Button from "../ui/Button";
import ConfirmDialog from "../ui/ConfirmDialog";
import CopyButton from "../ui/CopyButton";
import PrepSection from "../preparation/PrepSection";
import AiConfirmDialog from "./AiConfirmDialog";


function Area({ id, label, hint, value, max, rows = 4, onChange, readOnly }) {
  return (
    <div className="field">
      <label className="field-label" htmlFor={id}>
        {label}
      </label>
      <textarea id={id} className="field-input" rows={rows} maxLength={max} value={value} readOnly={readOnly} aria-describedby={`${id}-hint`} onChange={(event) => onChange(event.target.value)} />
      <p id={`${id}-hint`} className="field-hint">
        {hint ? `${hint} ` : ""}
        {value.length} / {max}
      </p>
    </div>
  );
}

// Notes, what was asked, topics to improve, follow-up and outcome for one
// interview round, plus an optional thank-you draft. All saved only when
// the user presses Save. This app never sends email: drafts are copied by
// the user into their own email.
function NotesSection({ round, form, onFormChange, editable, prep, now }) {
  const id = useId();
  const [state, setState] = useState({ busy: false, error: "", saved: false });
  const [aiOpen, setAiOpen] = useState(false);
  const [aiError, setAiError] = useState("");
  const [draft, setDraft] = useState(null);
  const [replaceAsk, setReplaceAsk] = useState(false);
  const passed = round ? hasPassed(roundMoment(round), now) : false;
  const changed = notesChanged(round, form);

  if (!round) {
    return (
      <PrepSection id="notes" title="Notes & follow-up" description="Notes belong to an interview round.">
        <p className="detail-notice tone-info">
          <Info size={16} aria-hidden="true" /> Add the interview details on the Interviews page first. Your checklist and practice questions do not need them.
        </p>
      </PrepSection>
    );
  }

  const set = (field) => (value) => {
    setState((current) => ({ ...current, saved: false, error: "" }));
    onFormChange({ ...form, [field]: value });
  };

  const save = async () => {
    const block = answerSaveBlock(form.thank_you_draft);
    if (block) {
      setState({ busy: false, saved: false, error: block.replace("Interview practice answers are", "Thank-you notes are").replace("This answer", "The thank-you draft") });
      return;
    }
    const changes = {};
    for (const field of FIELDS) {
      if (String(form[field] ?? "") !== String(round[field] ?? "")) changes[field] = form[field] === "" && (field === "follow_up_date" || field === "outcome") ? null : form[field];
    }
    if ("outcome" in changes) {
      if (changes.outcome) changes.state = "completed";
      else if (round.state === "completed") changes.state = "scheduled";
    }
    setState({ busy: true, error: "", saved: false });
    const result = await prep.updateRound(round, changes);
    if (result.ok) {
      onFormChange(notesForm(result.data));
      setState({ busy: false, error: "", saved: true });
    } else {
      setState({ busy: false, error: `${result.error} Your text is still here.`, saved: false });
    }
  };

  const generate = async () => {
    setAiError("");
    const result = await prep.draftThankYou(round);
    if (result.ok) {
      setAiOpen(false);
      setDraft(result.data);
    } else {
      setAiError(`${result.error} Nothing was changed.`);
    }
  };

  const applyDraft = (mode) => {
    const text = draft.body;
    const current = String(form.thank_you_draft || "").trim();
    onFormChange({ ...form, thank_you_draft: mode === "append" && current ? `${current}\n\n${text}` : text });
    setReplaceAsk(false);
    setDraft(null);
  };

  const holes = placeholders(form.thank_you_draft);
  const readOnly = !editable || round.state === "cancelled";

  return (
    <PrepSection id="notes" title="Notes & follow-up" description={`For round ${round.round_number}${round.round_label ? ` (${round.round_label})` : ""}. Private: saved in this app only and never sent to the AI.`}>
      {round.state === "cancelled" && (
        <p className="detail-notice tone-info">
          <Info size={16} aria-hidden="true" /> This interview was cancelled. Restore it on the Interviews page to edit its notes.
        </p>
      )}
      <Area id={`${id}-notes`} label="Notes" hint="Before or during the interview." value={form.notes} max={LIMITS.notes} rows={5} onChange={set("notes")} readOnly={readOnly} />
      <div className="iq-notes-grid">
        <Area id={`${id}-asked`} label="Questions they asked" value={form.questions_asked} max={LIMITS.questions_asked} onChange={set("questions_asked")} readOnly={readOnly} />
        <Area id={`${id}-improve`} label="Topics to improve" value={form.topics_to_improve} max={LIMITS.topics_to_improve} onChange={set("topics_to_improve")} readOnly={readOnly} />
      </div>

      <fieldset className="iq-outcome">
        <legend className="field-label">Outcome and follow-up</legend>
        <div className="iq-notes-grid">
          <div className="field">
            <label className="field-label" htmlFor={`${id}-outcome`}>
              Outcome
            </label>
            <select id={`${id}-outcome`} className="field-input" value={form.outcome || ""} disabled={readOnly || (!passed && !form.outcome)} aria-describedby={`${id}-outcome-hint`} onChange={(event) => set("outcome")(event.target.value)}>
              <option value="">Not recorded</option>
              {OUTCOMES.map((outcome) => (
                <option key={outcome.id} value={outcome.id}>
                  {outcome.label}
                </option>
              ))}
            </select>
            <p id={`${id}-outcome-hint`} className="field-hint">
              {passed ? "Saving an outcome marks this interview as completed. The application status does not change." : "Available once the interview time has passed."}
            </p>
          </div>
          <div className="field">
            <label className="field-label" htmlFor={`${id}-follow`}>
              Follow up on
            </label>
            <input id={`${id}-follow`} type="date" className="field-input" value={form.follow_up_date || ""} readOnly={readOnly} onChange={(event) => set("follow_up_date")(event.target.value)} />
            <p className="field-hint">A date for you to check in. Nothing is sent automatically.</p>
          </div>
        </div>
        <Area id={`${id}-next`} label="Next steps" value={form.next_steps} max={LIMITS.next_steps} rows={3} onChange={set("next_steps")} readOnly={readOnly} />
      </fieldset>

      <div className="iq-thanks">
        <div className="iq-thanks-head">
          <h3 className="prep-block-title">
            <Mail size={16} aria-hidden="true" /> Thank-you note (optional)
          </h3>
          {!readOnly && (
            <Button variant="secondary" size="sm" icon={Sparkles} onClick={() => setAiOpen(true)} disabled={prep.isPending(`thanks-${round.id}`)} className="is-ai">
              {prep.isPending(`thanks-${round.id}`) ? "Drafting..." : "Draft with AI"}
              <span className="credit-badge">Uses AI credits</span>
            </Button>
          )}
        </div>
        <p className="detail-muted">This app never sends email. Write or paste your note here, then copy it into your own email.</p>
        {draft && (
          <div className="iq-suggestion" aria-live="polite">
            <p className="iq-suggestion-title">
              <Sparkles size={14} aria-hidden="true" /> AI draft - not saved
            </p>
            {draft.subject && <p className="iq-thanks-subject">Subject: {draft.subject}</p>}
            <p className="iv-pre">{draft.body}</p>
            <div className="iq-actions">
              <Button variant="primary" size="sm" onClick={() => (String(form.thank_you_draft || "").trim() ? setReplaceAsk(true) : applyDraft("replace"))}>
                Use this draft
              </Button>
              <CopyButton text={draft.body} label="Copy" />
              <Button variant="ghost" size="sm" onClick={() => setDraft(null)}>
                Dismiss
              </Button>
            </div>
          </div>
        )}
        <Area id={`${id}-thanks`} label="My thank-you note" value={form.thank_you_draft} max={LIMITS.thank_you_draft} rows={6} onChange={set("thank_you_draft")} readOnly={readOnly} />
        {holes.length > 0 && (
          <p className="detail-notice tone-warning">
            <AlertTriangle size={14} aria-hidden="true" /> Fill in before you send it: {holes.join(", ")}
          </p>
        )}
        {form.thank_you_draft && <CopyButton text={form.thank_you_draft} label="Copy note" />}
      </div>

      {state.error && (
        <p className="detail-notice tone-error" role="alert">
          <AlertTriangle size={14} aria-hidden="true" /> {state.error}
        </p>
      )}
      {state.saved && !changed && (
        <p className="detail-notice tone-success" role="status">
          <CheckCircle2 size={14} aria-hidden="true" /> Saved.
        </p>
      )}
      {!readOnly && (
        <div className="iq-actions iq-notes-save">
          <Button variant="primary" onClick={save} disabled={!changed || state.busy}>
            {state.busy ? "Saving..." : "Save notes and follow-up"}
          </Button>
          {changed && <span className="status-badge tone-warning">Not saved yet</span>}
        </div>
      )}

      <AiConfirmDialog
        open={aiOpen}
        title="Draft a thank-you note with AI?"
        purpose="Writes a short, generic thank-you email to adapt. It is shown to you only - not saved and never sent."
        sent={["Job title and company", "The interview type (for example: Video call)"]}
        notSent={["Your name, email and phone (your name is filled in on this computer afterwards)", "Your notes, the questions they asked and your answers", "Interviewer names, links and locations"]}
        result="Placeholders such as [Interviewer name] stay for you to fill in."
        confirmLabel="Draft note"
        busy={prep.isPending(`thanks-${round.id}`)}
        error={aiError}
        onConfirm={generate}
        onCancel={() => {
          setAiOpen(false);
          setAiError("");
        }}
      />
      <ConfirmDialog
        open={replaceAsk}
        title="You already have a thank-you note"
        message="Add the AI draft below your note, or replace your note with it? Nothing is saved until you press Save."
        confirmLabel="Add below my note"
        onConfirm={() => applyDraft("append")}
        onCancel={() => setReplaceAsk(false)}
      >
        <Button variant="danger" size="sm" onClick={() => applyDraft("replace")}>
          Replace my note
        </Button>
      </ConfirmDialog>
    </PrepSection>
  );
}

export default NotesSection;

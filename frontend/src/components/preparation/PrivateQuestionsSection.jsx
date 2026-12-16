import { useId, useState } from "react";
import { CheckCircle2, ListChecks, Lock, ShieldAlert, Trash2 } from "lucide-react";

import { SENSITIVE_FIELDS } from "../../formAssistance";
import { clearPrivateAnswers, readPrepMemory, writePrepMemory } from "../../prepMemory";
import Button from "../ui/Button";
import ConfirmDialog from "../ui/ConfirmDialog";
import CopyButton from "../ui/CopyButton";
import PrepSection from "./PrepSection";

// Private questions: work authorization, visa sponsorship, salary,
// relocation, demographics, legal attestations.
//
// - Never guessed, generated or pre-filled: every field starts empty.
// - Kept only in this tab's memory (prepMemory), per application. This
//   component makes no requests at all: nothing typed here goes to the
//   backend, the AI, browser storage, logs or exports.
// - Attestations are notes only: the app never agrees, signs, certifies
//   or accepts anything for the user.
function PrivateQuestionsSection({ applicationId, editable, checklist }) {
  const baseId = useId();
  const [values, setValues] = useState(() => readPrepMemory(applicationId, "private") || {});
  const [confirmClear, setConfirmClear] = useState(false);
  const typed = Object.values(values).some((value) => String(value ?? "").trim());

  const change = (key, value) => {
    const next = { ...values, [key]: value };
    setValues(next);
    writePrepMemory(applicationId, "private", next);
  };

  const clearAll = () => {
    clearPrivateAnswers(applicationId);
    setValues({});
    setConfirmClear(false);
  };

  const reviewed = checklist?.values?.private_reviewed;

  return (
    <PrepSection
      id="private"
      title="Private questions"
      description="Questions only you can answer. Use this space to think through your answers before typing them into the employer's form."
      actions={
        editable && (
          <Button variant="secondary" size="sm" icon={Trash2} disabled={!typed} onClick={() => setConfirmClear(true)}>
            Clear private answers
          </Button>
        )
      }
    >
      <div className="detail-notice tone-info prep-private-banner">
        <Lock size={16} aria-hidden="true" />
        <div>
          <strong>Stays in this browser tab only.</strong> Never sent to the AI or the server, never saved, never exported. It is gone when you close or reload this tab; the app asks first.
        </div>
      </div>

      {!editable ? (
        <p className="prep-muted">Private answers are never stored, so there is nothing to show for a submitted application.</p>
      ) : (
        <div className="prep-private-list">
          {SENSITIVE_FIELDS.map((field) => {
            const id = `${baseId}-${field.key}`;
            const value = values[field.key] || "";
            return (
              <div key={field.key} className={`prep-private-field${field.notesOnly ? " is-notes" : ""}`} data-private-field={field.key}>
                <label htmlFor={id} className="prep-private-label">
                  {field.label}
                  {field.notesOnly && <span className="prep-muted"> - your notes (optional)</span>}
                </label>
                {!field.notesOnly && (
                  <p className="prep-muted" id={`${id}-help`}>
                    {field.help}
                  </p>
                )}
                {field.notesOnly && (
                  <p className="detail-notice tone-warning" id={`${id}-help`}>
                    <ShieldAlert size={16} aria-hidden="true" />
                    <span>Read every statement on the employer&rsquo;s form yourself. This app never agrees, signs, certifies or accepts anything for you, and there is nothing to tick here.</span>
                  </p>
                )}
                <textarea
                  id={id}
                  className="prep-editor prep-private-input"
                  value={value}
                  rows={field.notesOnly ? 3 : 2}
                  autoComplete="off"
                  spellCheck={false}
                  aria-describedby={`${id}-help`}
                  placeholder="Not answered"
                  onChange={(event) => change(field.key, event.target.value)}
                />
                {!field.notesOnly && value.trim() && <CopyButton text={value} what={field.label} />}
              </div>
            );
          })}
        </div>
      )}

      {editable && checklist?.status === "ready" && (
        <div className="prep-section-footer">
          <ListChecks size={16} aria-hidden="true" />
          <span>
            {reviewed === "done"
              ? "Marked as reviewed in the checklist."
              : reviewed === "not_applicable"
                ? "Marked as not applicable in the checklist."
                : "Answered every private question the employer asks?"}
          </span>
          {!reviewed && (
            <Button variant="secondary" size="sm" icon={CheckCircle2} disabled={Boolean(checklist.saving)} onClick={() => checklist.setItem("private_reviewed", "done")}>
              Tick it in the checklist
            </Button>
          )}
        </div>
      )}
      <p className="prep-muted prep-private-footnote">Only the tick itself is saved in the checklist, never what you typed.</p>

      <ConfirmDialog
        open={confirmClear}
        tone="danger"
        title="Clear private answers?"
        message="Everything typed in this section for this application is removed from this tab. It was never saved anywhere else."
        confirmLabel="Clear private answers"
        onConfirm={clearAll}
        onCancel={() => setConfirmClear(false)}
      />
    </PrepSection>
  );
}

export default PrivateQuestionsSection;

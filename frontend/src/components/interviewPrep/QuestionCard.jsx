import { useId, useState } from "react";
import { AlertTriangle, CheckCircle2, ChevronDown, Circle, Info, Sparkles, Trash2 } from "lucide-react";

import { CATEGORY_LABELS, LIMITS, STAR_PARTS, answerSaveBlock, cleanStar, draftChanged, hasAnswer, placeholders, starFilled, starToText } from "../../interviewPrep";
import { leftOutSkillsText } from "../../materials";
import Button from "../ui/Button";
import ConfirmDialog from "../ui/ConfirmDialog";
import CopyButton from "../ui/CopyButton";

const SOURCE = {
  user: { label: "Your question", tone: "neutral" },
  starter: { label: "Common question", tone: "neutral" },
  ai: { label: "AI suggestion", tone: "ai" },
};

// One practice question. The answer is the user's own text; an AI
// suggestion is shown apart and only copied in when the user asks (added
// below what is there - never replacing it). Edits stay in memory until
// Save; a failed save keeps them.
function QuestionCard({ question, draft, onDraft, expanded, onToggle, editable, onSave, onPracticed, onDelete, busy, showCategory = true }) {
  const id = useId();
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(false);
  const [ask, setAsk] = useState(null);
  const answer = draft?.answer ?? question.answer ?? "";
  const star = draft?.star ?? question.star ?? {};
  const starOpen = draft?.starOpen ?? starFilled(question.star) > 0;
  const changed = draftChanged(question, draft);
  const source = SOURCE[question.source] || SOURCE.user;
  const warnings = Array.isArray(question.ai_warnings) ? question.ai_warnings : [];
  const holes = placeholders(`${answer}\n${starToText(star)}`);
  const preview = String(question.answer || starToText(question.star) || "").trim();

  const set = (patch) => {
    setSaved(false);
    setError("");
    onDraft({ ...draft, answer, star, starOpen, ...patch });
  };

  const save = async () => {
    const block = answerSaveBlock(`${answer}\n${starToText(star)}`);
    if (block) {
      setError(block);
      return;
    }
    const result = await onSave({ answer, star: cleanStar(star) });
    if (result.ok) {
      setSaved(true);
      setError("");
    } else {
      setError(`${result.error} Your text is still here.`);
    }
  };

  const addSuggestion = () => {
    const text = String(question.ai_suggestion || "").trim();
    set({ answer: answer.trim() ? `${answer.trim()}\n\n${text}` : text });
  };

  return (
    <article className={`iq-card${expanded ? " is-expanded" : ""}${changed ? " is-dirty" : ""}`} aria-busy={busy || undefined}>
      <div className="iq-card-head">
        <button type="button" className="iq-toggle" aria-expanded={expanded} aria-controls={`${id}-body`} onClick={onToggle}>
          <ChevronDown size={18} aria-hidden="true" className="iq-chevron" />
          <span className="iq-question">{question.question}</span>
        </button>
        {/* At most three: the category only where a section mixes
            categories, the source only for AI (it needs checking), and one
            state. Common and own questions are named in the expanded card. */}
        <div className="iq-badges">
          {showCategory && <span className="status-badge tone-neutral">{CATEGORY_LABELS[question.category] || question.category}</span>}
          {question.source === "ai" && (
            <span className={`status-badge tone-${source.tone}`}>
              <Sparkles size={12} aria-hidden="true" /> {source.label}
            </span>
          )}
          {changed ? (
            <span className="status-badge tone-warning">Not saved yet</span>
          ) : question.practiced ? (
            <span className="status-badge tone-success">
              <CheckCircle2 size={12} aria-hidden="true" /> {hasAnswer(question) ? "Answered · practiced" : "Practiced"}
            </span>
          ) : hasAnswer(question) ? (
            <span className="status-badge tone-info">Answer saved</span>
          ) : (
            <span className="status-badge tone-neutral">No answer yet</span>
          )}
        </div>
      </div>
      {!expanded && preview && <p className="iq-preview">{preview.length > 140 ? `${preview.slice(0, 137)}...` : preview}</p>}

      <div id={`${id}-body`} className="iq-body" hidden={!expanded}>
        {question.source !== "ai" && <p className="iq-origin">{source.label}</p>}
        {question.hint && (
          <p className="iq-hint">
            <Info size={14} aria-hidden="true" /> {question.hint}
          </p>
        )}

        {question.mentions_left_out_skills?.length > 0 && (
          <p className="detail-notice tone-warning">
            <AlertTriangle size={14} aria-hidden="true" /> {leftOutSkillsText(question.mentions_left_out_skills)}
          </p>
        )}

        {question.ai_suggestion && (
          <div className="iq-suggestion">
            <p className="iq-suggestion-title">
              <Sparkles size={14} aria-hidden="true" /> AI suggestion - an example to adapt, not your answer
            </p>
            <p className="iv-pre">{question.ai_suggestion}</p>
            {warnings.map((warning, index) => (
              <p key={index} className="detail-notice tone-warning">
                <AlertTriangle size={14} aria-hidden="true" /> {warning.message}
              </p>
            ))}
            {editable && (
              <Button variant="secondary" size="sm" onClick={addSuggestion}>
                Add to my answer
              </Button>
            )}
          </div>
        )}

        <div className="field">
          <label className="field-label" htmlFor={`${id}-answer`}>
            My answer
          </label>
          <textarea
            id={`${id}-answer`}
            className="field-input"
            rows={5}
            maxLength={LIMITS.answer}
            value={answer}
            readOnly={!editable}
            aria-describedby={`${id}-count`}
            onChange={(event) => set({ answer: event.target.value })}
          />
          <p id={`${id}-count`} className="field-hint">
            {answer.length} / {LIMITS.answer} characters. Saved to this app only; never sent to the AI.
          </p>
        </div>

        <div className="iq-star">
          <button type="button" className="link-button" aria-expanded={starOpen} aria-controls={`${id}-star`} onClick={() => set({ starOpen: !starOpen })}>
            {starOpen ? "Hide the STAR helper" : "Plan this answer with STAR (Situation, Task, Action, Result)"}
          </button>
          <fieldset id={`${id}-star`} className="iq-star-fields" hidden={!starOpen}>
            <legend className="sr-only">STAR answer</legend>
            {STAR_PARTS.map((part) => (
              <div key={part.id} className="field">
                <label className="field-label" htmlFor={`${id}-${part.id}`}>
                  {part.label}
                </label>
                <textarea
                  id={`${id}-${part.id}`}
                  className="field-input"
                  rows={2}
                  maxLength={LIMITS.star_part}
                  value={star[part.id] || ""}
                  readOnly={!editable}
                  aria-describedby={`${id}-${part.id}-hint`}
                  onChange={(event) => set({ star: { ...star, [part.id]: event.target.value } })}
                />
                <p id={`${id}-${part.id}-hint`} className="field-hint">
                  {part.hint}
                </p>
              </div>
            ))}
            {starFilled(star) > 0 && <CopyButton text={starToText(star)} label="Copy STAR answer" />}
          </fieldset>
        </div>

        {holes.length > 0 && (
          <p className="detail-notice tone-warning">
            <AlertTriangle size={14} aria-hidden="true" /> Fill in before you use it: {holes.join(", ")}
          </p>
        )}
        {error && (
          <p className="detail-notice tone-error" role="alert">
            <AlertTriangle size={14} aria-hidden="true" /> {error}
          </p>
        )}
        {saved && !changed && (
          <p className="detail-notice tone-success" role="status">
            <CheckCircle2 size={14} aria-hidden="true" /> Answer saved.
          </p>
        )}

        {editable && (
          <div className="iq-actions">
            <Button variant="primary" size="sm" onClick={save} disabled={!changed || busy}>
              {busy ? "Saving..." : "Save answer"}
            </Button>
            <Button variant="ghost" size="sm" onClick={() => setAsk("discard")} disabled={!changed || busy}>
              Discard changes
            </Button>
            <Button variant="secondary" size="sm" icon={question.practiced ? Circle : CheckCircle2} onClick={async () => {
              const result = await onPracticed(!question.practiced);
              if (!result.ok) setError(result.error);
            }} disabled={busy}>
              {question.practiced ? "Mark as not practiced" : "Mark as practiced"}
            </Button>
            <Button variant="ghost" size="sm" icon={Trash2} onClick={() => setAsk("delete")} disabled={busy} className="iq-delete">
              Delete question
            </Button>
          </div>
        )}
      </div>

      <ConfirmDialog
        open={ask === "discard"}
        title="Discard your changes?"
        message="Your unsaved text for this question is removed and the saved answer comes back."
        confirmLabel="Discard changes"
        cancelLabel="Keep editing"
        tone="danger"
        onConfirm={() => {
          setAsk(null);
          onDraft(null);
        }}
        onCancel={() => setAsk(null)}
      />
      <ConfirmDialog
        open={ask === "delete"}
        title="Delete this question?"
        message={hasAnswer(question) || changed ? "Your answer to it is deleted too. This cannot be undone." : "This cannot be undone."}
        confirmLabel="Delete question"
        tone="danger"
        busy={busy}
        error={ask === "delete" ? error : ""}
        onConfirm={async () => {
          const result = await onDelete();
          if (result.ok) setAsk(null);
          else setError(result.error);
        }}
        onCancel={() => setAsk(null)}
      />
    </article>
  );
}

export default QuestionCard;

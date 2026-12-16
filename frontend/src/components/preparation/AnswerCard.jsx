import { useId } from "react";
import { AlertCircle, AlertTriangle, CheckCircle2, ChevronDown, RotateCcw, Save, Sparkles } from "lucide-react";

import { cardPreview, cardStatus } from "../../answers";
import { countsText, formatTimestamp } from "../../materials";
import Button from "../ui/Button";
import CopyButton from "../ui/CopyButton";

// One application question: edit, copy, counts, review state, save.
// Nothing is saved until the user presses a save button. The card can be
// collapsed; collapsing only hides it (the text in it is kept).
function AnswerCard({ card, warnings, editable, busy, notice, expanded = true, onToggle = null, onChange, onSave, onMarkReviewed, onReset, onUseSuggestion, onDismissSuggestion }) {
  const fieldId = useId();
  const status = cardStatus(card);
  const disabled = Boolean(busy);
  const hasText = Boolean(card.text.trim());
  const preview = cardPreview(card.text);

  return (
    <article className={`prep-answer${warnings.length ? " has-warning" : ""}${expanded ? " is-expanded" : " is-collapsed"}`} aria-labelledby={`${fieldId}-title`} data-answer={card.key}>
      <header className="prep-answer-head">
        <h3 id={`${fieldId}-title`} className="prep-answer-title">
          {onToggle ? (
            <button type="button" className="prep-answer-toggle" aria-expanded={expanded} aria-controls={`${fieldId}-body`} onClick={onToggle}>
              <ChevronDown size={16} aria-hidden="true" className="prep-answer-chevron" />
              <span>{card.label}</span>
            </button>
          ) : (
            card.label
          )}
        </h3>
        <span className={`status-badge tone-${status.tone}`}>{status.label}</span>
        {card.dirty && <span className="prep-unsaved">Unsaved changes</span>}
        {warnings.length > 0 && !expanded && (
          <span className="status-badge tone-warning">
            <AlertTriangle size={12} aria-hidden="true" /> Needs review
          </span>
        )}
      </header>

      {!expanded && (
        <p className="prep-answer-preview">{preview || <span className="prep-muted">{editable ? "No answer yet." : "Empty."}</span>}</p>
      )}

      <div id={`${fieldId}-body`} className="prep-answer-body" hidden={!expanded}>
        {status.note && (
          <p className="detail-notice tone-info prep-answer-state-note" role="note">
            <AlertCircle size={16} aria-hidden="true" />
            <span>{status.note}</span>
          </p>
        )}

        {warnings.length > 0 && (
          <div className="detail-notice tone-warning prep-answer-warning" role="note">
            <AlertTriangle size={16} aria-hidden="true" />
            <div>
              <strong>Review before using:</strong>
              <ul>
                {warnings.map((warning, index) => (
                  <li key={index}>{warning.message}</li>
                ))}
              </ul>
            </div>
          </div>
        )}

        {card.suggestion && editable && (
          <div className="prep-answer-suggestion">
            <p>
              <Sparkles size={14} aria-hidden="true" /> A new AI draft is available for this question.
            </p>
            <pre>{card.suggestion}</pre>
            <div className="prep-actions">
              <Button variant="secondary" size="sm" disabled={disabled} onClick={onUseSuggestion}>
                Use this draft
              </Button>
              <Button variant="ghost" size="sm" disabled={disabled} onClick={onDismissSuggestion}>
                Keep mine
              </Button>
            </div>
          </div>
        )}

        <label htmlFor={fieldId} className="sr-only">
          {card.label}
        </label>
        <textarea
          id={fieldId}
          className="prep-editor prep-answer-editor"
          value={card.text}
          readOnly={!editable}
          rows={card.kind === "list" ? 4 : 5}
          placeholder={editable ? (card.kind === "list" ? "One item per line" : "Write your answer, or generate drafts above") : ""}
          aria-describedby={`${fieldId}-meta`}
          onChange={(event) => onChange(event.target.value)}
        />
        <p className="prep-answer-meta" id={`${fieldId}-meta`}>
          <span>{countsText(card.text)}</span>
          {card.kind === "list" && <span>One item per line</span>}
          {card.doc && (
            <span>
              Version {card.doc.current_version} · saved {formatTimestamp(card.doc.updated_at)}
            </span>
          )}
        </p>

        {notice && (
          <p className={`app-message tone-${notice.tone}`} role={notice.tone === "error" ? "alert" : "status"}>
            {notice.tone === "error" ? <AlertCircle size={16} aria-hidden="true" /> : <CheckCircle2 size={16} aria-hidden="true" />}
            <span>{notice.text}</span>
          </p>
        )}

        <div className="prep-actions">
          <CopyButton text={card.text} what={card.label} />
          {editable && (
            <>
              <Button variant="secondary" size="sm" icon={Save} disabled={disabled || !hasText || (!card.dirty && Boolean(card.doc))} onClick={() => onSave("draft")}>
                {busy === "draft" ? "Saving..." : "Save draft"}
              </Button>
              {(card.dirty || !card.doc) && (
                <Button variant="primary" size="sm" icon={CheckCircle2} disabled={disabled || !hasText} onClick={() => onSave("reviewed")}>
                  {busy === "reviewed" ? "Saving..." : "Save as reviewed"}
                </Button>
              )}
              {card.doc && !card.dirty && (
                <Button variant="secondary" size="sm" icon={CheckCircle2} disabled={disabled} onClick={onMarkReviewed}>
                  {card.doc.review_state === "reviewed" ? "Mark as draft" : "Mark as reviewed"}
                </Button>
              )}
              {card.dirty && (
                <Button variant="ghost" size="sm" icon={RotateCcw} disabled={disabled} onClick={onReset}>
                  Reset
                </Button>
              )}
            </>
          )}
        </div>
      </div>
    </article>
  );
}

export default AnswerCard;

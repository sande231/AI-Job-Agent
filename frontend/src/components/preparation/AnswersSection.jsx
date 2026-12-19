import { useState } from "react";
import { AlertCircle, AlertTriangle, CheckCircle2, ChevronsDownUp, ChevronsUpDown, ListChecks, Sparkles } from "lucide-react";

import { getErrorMessage } from "../../api";
import { ANSWER_FIELDS, answerCard, defaultExpanded, draftsFromAnswers } from "../../answers";
import { professionalSaveBlock } from "../../sensitiveTopics";
import { UNREADABLE_ANSWERS_MESSAGE, requestAiDrafts } from "../../formAssistance";
import Button from "../ui/Button";
import ConfirmDialog from "../ui/ConfirmDialog";
import AiConfirmDialog from "../interviewPrep/AiConfirmDialog";
import { AI_FEATURES } from "../../aiRequest";
import { SkeletonBlock } from "../ui/LoadingSkeleton";
import AnswerCard from "./AnswerCard";
import PrepSection from "./PrepSection";

// AI answer drafts for the professional questions of an application
// form. Generating is one explicit, confirmed AI request; the private
// questions are never drafted (see the Private questions section).
// AI drafts and edits live in the workspace's memory until saved.
function AnswersSection({ applicationId, materials, answers, onAnswersChange, drafts, onDraftsChange, editable, hasResume, checklist, onEditProfile, api }) {
  const [busy, setBusy] = useState({});
  const [notices, setNotices] = useState({});
  const [generating, setGenerating] = useState(false);
  const [generateError, setGenerateError] = useState("");
  const [dialog, setDialog] = useState(null);
  // Which cards are open. A card that needs attention (unsaved text, a new
  // AI draft or suggestion, a warning) opens by itself and then stays as
  // the user leaves it: saving never collapses a card under the cursor.
  const [expanded, setExpanded] = useState({});

  const cards = ANSWER_FIELDS.map((field) => answerCard(field, { documents: materials.documents, ai: answers.ai, drafts }));
  const warningsFor = (key) => (answers.warnings || []).filter((warning) => warning.field === key);
  const warningCount = cards.filter((card) => warningsFor(card.key).length > 0).length;
  const savedCount = cards.filter((card) => card.doc).length;
  const opening = cards.filter((card) => !(card.key in expanded) && defaultExpanded(card, warningsFor(card.key).length > 0));
  if (opening.length) {
    // Adjusting state while rendering (React's pattern for derived state).
    setExpanded((current) => ({ ...current, ...Object.fromEntries(opening.map((card) => [card.key, true])) }));
  }
  const isOpen = (card) => Boolean(expanded[card.key]);
  const setAll = (open) => setExpanded(Object.fromEntries(cards.map((card) => [card.key, open])));
  const allOpen = cards.every(isOpen);
  const allClosed = cards.every((card) => !isOpen(card));

  const setNotice = (key, notice) => setNotices((current) => ({ ...current, [key]: notice }));
  const setDraft = (key, draft) => {
    const next = { ...drafts };
    if (draft === null) delete next[key];
    else next[key] = draft;
    onDraftsChange(next);
  };
  const dropAi = (key) => {
    const ai = { ...answers.ai };
    delete ai[key];
    onAnswersChange({ ...answers, ai, warnings: (answers.warnings || []).filter((warning) => warning.field !== key) });
  };

  const generate = async (consent) => {
    setDialog(null);
    setGenerating(true);
    setGenerateError("");
    try {
      // POST with no body: nothing typed in this workspace is sent. The
      // consent key is the confirmation dialog's (Phase 3G.1).
      const response = await requestAiDrafts(api, applicationId, consent);
      const result = draftsFromAnswers(response?.answers);
      if (!result) throw new Error(UNREADABLE_ANSWERS_MESSAGE);
      // claimWarnings: sentences the server removed because the profile
      // does not show them (kept in memory with the drafts).
      onAnswersChange({ ai: result.ai, warnings: result.warnings, claimWarnings: Array.isArray(response?.warnings) ? response.warnings : [], generatedAt: new Date().toISOString() });
    } catch (error) {
      // Everything already in the cards stays as it was.
      setGenerateError(getErrorMessage(error));
    } finally {
      setGenerating(false);
    }
  };

  const save = async (card, reviewState) => {
    // Checked here first: an answer about a private topic is stopped in
    // the browser, before any request is sent (the server checks again).
    const blocked = professionalSaveBlock(card.text);
    if (blocked) {
      setNotice(card.key, { tone: "error", text: blocked });
      return;
    }
    setBusy((current) => ({ ...current, [card.key]: reviewState }));
    setNotice(card.key, null);
    try {
      if (!card.doc) {
        await materials.create({ doc_type: "answer", slot: card.key, content: card.text, review_state: reviewState, ai_original: answers.ai?.[card.key] || null });
      } else {
        await materials.update(card.doc.id, {
          expected_revision: drafts[card.key]?.revision ?? card.doc.revision,
          content: card.text,
          review_state: reviewState,
        });
      }
      setDraft(card.key, null);
      if (answers.ai?.[card.key]) dropAi(card.key);
      setNotice(card.key, { tone: "success", text: reviewState === "reviewed" ? "Saved as reviewed." : "Draft saved." });
    } catch (error) {
      const text =
        error?.code === "document_conflict"
          ? "This answer was changed in another tab, so your text was not saved. It is still here: copy it, then reload the page."
          : getErrorMessage(error);
      setNotice(card.key, { tone: "error", text });
    } finally {
      setBusy((current) => ({ ...current, [card.key]: "" }));
    }
  };

  const markReviewed = async (card) => {
    setBusy((current) => ({ ...current, [card.key]: "review" }));
    setNotice(card.key, null);
    try {
      const next = card.doc.review_state === "reviewed" ? "draft" : "reviewed";
      await materials.update(card.doc.id, { expected_revision: card.doc.revision, review_state: next });
      setNotice(card.key, { tone: "success", text: next === "reviewed" ? "Marked as reviewed." : "Marked as a draft again." });
    } catch (error) {
      setNotice(card.key, { tone: "error", text: getErrorMessage(error) });
    } finally {
      setBusy((current) => ({ ...current, [card.key]: "" }));
    }
  };

  if (materials.status === "loading") {
    return (
      <PrepSection id="answers" title="AI application answers">
        <div role="status" aria-busy="true">
          <span className="sr-only">Loading saved answers...</span>
          <SkeletonBlock height={220} radius={10} />
        </div>
      </PrepSection>
    );
  }

  if (materials.status === "error") {
    return (
      <PrepSection id="answers" title="AI application answers">
        <p className="detail-notice tone-warning" role="alert">
          <AlertCircle size={16} aria-hidden="true" />
          <span>Saved answers could not be loaded: {materials.error}</span>
        </p>
        <Button variant="secondary" size="sm" onClick={materials.reload}>
          Try again
        </Button>
      </PrepSection>
    );
  }

  const reviewedInChecklist = checklist?.values?.answers_reviewed === "done";

  return (
    <PrepSection
      id="answers"
      title="AI application answers"
      description={
        editable
          ? "Drafts for common professional questions. Edit them into your own words, then save the ones you want to keep. Private questions are never drafted."
          : "Answers saved for this application (read-only)."
      }
    >
      {editable && (
        <div className="prep-answers-toolbar">
          <div>
            <Button variant={savedCount || Object.keys(answers.ai || {}).length ? "secondary" : "primary"} size="sm" icon={Sparkles} disabled={generating || !hasResume} onClick={() => setDialog("generate")}>
              {generating ? "Generating..." : answers.generatedAt ? "Generate new drafts" : "Generate answer drafts"}
            </Button>
          </div>
          <p className="prep-ai-note">
            <Sparkles size={14} aria-hidden="true" /> Uses AI credits: one request for all {ANSWER_FIELDS.length} questions, only when you press it (it asks first). Your contact details and private answers are never sent.
          </p>
        </div>
      )}
      {editable && !hasResume && (
        <p className="detail-notice tone-info">
          <AlertCircle size={16} aria-hidden="true" />
          <span>
            Generating needs a resume in your profile.{" "}
            <button type="button" className="link-button" onClick={onEditProfile}>
              Add one on the Profile page
            </button>
            , or write your answers yourself.
          </span>
        </p>
      )}
      {(answers.claimWarnings || []).map((warning, index) => (
        <p key={index} className="detail-notice tone-warning">
          <AlertCircle size={16} aria-hidden="true" />
          <span>{warning.message}</span>
        </p>
      ))}
      {generateError && (
        <p className="app-message tone-error" role="alert">
          <AlertCircle size={16} aria-hidden="true" />
          <span>Drafts could not be generated: {generateError} Nothing in the cards was changed.</span>
        </p>
      )}
      {generating && (
        <p className="prep-muted" role="status">
          Generating drafts... this can take a few seconds.
        </p>
      )}
      {warningCount > 0 && (
        <p className="detail-notice tone-warning" role="status">
          <AlertTriangle size={16} aria-hidden="true" />
          <span>
            {warningCount} {warningCount === 1 ? "draft mentions" : "drafts mention"} a private topic. Remove that part before saving: private questions are answered by you on the employer&rsquo;s form.
          </span>
        </p>
      )}

      <div className="prep-answers-expand" role="group" aria-label="Show or hide the answer cards">
        <Button variant="ghost" size="sm" icon={ChevronsUpDown} disabled={allOpen} onClick={() => setAll(true)}>
          Expand all
        </Button>
        <Button variant="ghost" size="sm" icon={ChevronsDownUp} disabled={allClosed} onClick={() => setAll(false)}>
          Collapse all
        </Button>
      </div>

      <div className="prep-answer-list">
        {cards.map((card) =>
          !editable && !card.doc ? null : (
            <AnswerCard
              key={card.key}
              card={card}
              warnings={warningsFor(card.key)}
              editable={editable}
              busy={busy[card.key]}
              notice={notices[card.key]}
              expanded={isOpen(card)}
              onToggle={() => setExpanded((current) => ({ ...current, [card.key]: !isOpen(card) }))}
              onChange={(text) => setDraft(card.key, { text, revision: drafts[card.key]?.revision ?? card.doc?.revision ?? null })}
              onSave={(reviewState) => save(card, reviewState)}
              onMarkReviewed={() => markReviewed(card)}
              onReset={() => setDialog({ type: "reset", card })}
              onUseSuggestion={() => setDraft(card.key, { text: card.suggestion, revision: drafts[card.key]?.revision ?? card.doc?.revision ?? null })}
              onDismissSuggestion={() => dropAi(card.key)}
            />
          ),
        )}
        {!editable && savedCount === 0 && <p className="prep-muted">No answers were saved for this application.</p>}
      </div>

      {editable && checklist?.status === "ready" && (
        <div className="prep-section-footer">
          <ListChecks size={16} aria-hidden="true" />
          <span>{reviewedInChecklist ? "Answers are marked as reviewed in the checklist." : "Reviewed every answer you will use?"}</span>
          {!reviewedInChecklist && (
            <Button variant="secondary" size="sm" icon={CheckCircle2} disabled={Boolean(checklist.saving)} onClick={() => checklist.setItem("answers_reviewed", "done")}>
              Tick it in the checklist
            </Button>
          )}
        </div>
      )}

      <AiConfirmDialog
        open={dialog === "generate"}
        title="Generate answer drafts?"
        purpose={`Drafts the ${ANSWER_FIELDS.length} professional questions from your saved profile and this job - never the private questions.`}
        preview={{ feature: AI_FEATURES.FORM_ANSWERS, application_id: applicationId }}
        result="Saved answers and anything you typed stay as they are; new drafts for those appear as suggestions."
        confirmLabel="Generate drafts"
        busy={generating}
        onConfirm={generate}
        onCancel={() => setDialog(null)}
      />
      <ConfirmDialog
        open={dialog?.type === "reset"}
        tone="danger"
        title={`Reset "${dialog?.card?.label ?? ""}"?`}
        message={
          dialog?.card?.doc
            ? "Your unsaved changes are discarded and the saved answer comes back."
            : dialog?.card?.aiText
              ? "Your changes are discarded and the AI draft comes back."
              : "Your text is cleared."
        }
        confirmLabel="Reset"
        onConfirm={() => {
          setDraft(dialog.card.key, null);
          setNotice(dialog.card.key, null);
          setDialog(null);
        }}
        onCancel={() => setDialog(null)}
      />
    </PrepSection>
  );
}

export default AnswersSection;

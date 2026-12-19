import { useId, useState } from "react";
import { AlertTriangle, ChevronsDownUp, ChevronsUpDown, ListPlus, MessageSquarePlus, Play, Sparkles } from "lucide-react";

import { AI_FEATURES } from "../../aiRequest";
import { CATEGORY_LABELS, LIMITS, askStats, draftChanged, questionStats, questionsFor, sortAskQuestions } from "../../interviewPrep";
import Button from "../ui/Button";
import EmptyState from "../ui/EmptyState";
import PrepSection from "../preparation/PrepSection";
import AiConfirmDialog from "./AiConfirmDialog";
import AskQuestionCard from "./AskQuestionCard";
import QuestionCard from "./QuestionCard";

const PAGE = 30;


// Practice questions for one part of the workspace (behavioral,
// technical, resume or questions to ask). Free ways to add questions come
// first; the AI is optional and asks before it runs. New questions are
// added - existing questions and saved answers never change.
function QuestionsSection({ id, title, description, categories, prep, drafts, onDraft, editable, roundId, onPractice, children }) {
  const formId = useId();
  const questions = questionsFor(prep.data.questions, categories);
  const stats = questionStats(questions);
  // Questions the candidate asks the interviewer: no answers, own counts.
  const asking = categories.length === 1 && categories[0] === "ask";
  const ask = askStats(questions);
  const practicable = asking ? ask.total : stats.total;
  const [filter, setFilter] = useState("");
  const [expanded, setExpanded] = useState(() => new Set());
  const [limit, setLimit] = useState(PAGE);
  const [newText, setNewText] = useState("");
  const [newCategory, setNewCategory] = useState(categories[0]);
  const [message, setMessage] = useState(null);
  const [aiOpen, setAiOpen] = useState(false);
  const [aiError, setAiError] = useState("");

  const shown = asking
    ? sortAskQuestions(filter === "saved" ? questions.filter((question) => question.saved_for_interview) : filter === "open" ? questions.filter((question) => !question.asked) : questions)
    : filter
      ? questions.filter((question) => question.category === filter)
      : questions;
  // Cards with unsaved text always stay open.
  const isOpen = (question) => expanded.has(question.id) || draftChanged(question, drafts[question.id]);
  const toggle = (question) =>
    setExpanded((current) => {
      const next = new Set(current);
      if (next.has(question.id)) next.delete(question.id);
      else next.add(question.id);
      return next;
    });

  const addOwn = async (event) => {
    event.preventDefault();
    const text = newText.trim();
    if (!text) {
      setMessage({ tone: "error", text: "Type the question first." });
      return;
    }
    const result = await prep.addQuestion(newCategory, text);
    if (result.ok) {
      setNewText("");
      setExpanded((current) => new Set(current).add(result.data.id));
      setMessage({ tone: "success", text: "Question added." });
    } else {
      setMessage({ tone: "error", text: result.error });
    }
  };

  const addStarter = async () => {
    const result = await prep.addStarter(categories);
    if (result.ok) {
      const { added, skipped } = result.data;
      setMessage({ tone: "success", text: added ? `Added ${added} common question${added === 1 ? "" : "s"}${skipped ? ` (${skipped} already in your list)` : ""}. No AI was used.` : "All the common questions are already in your list." });
    } else {
      setMessage({ tone: "error", text: result.error });
    }
  };

  const generate = async (consent) => {
    setAiError("");
    const result = await prep.generate(categories, roundId, consent);
    if (result.ok) {
      setAiOpen(false);
      const { added, skipped, dropped } = result.data;
      const parts = [`Added ${added} AI-suggested question${added === 1 ? "" : "s"}`];
      if (skipped) parts.push(`${skipped} already in your list`);
      if (dropped) parts.push(`${dropped} left out (other question types, private topics or unusable)`);
      setMessage({ tone: "success", text: `${parts.join("; ")}. Your saved answers did not change. Review each suggestion before you use it.` });
    } else {
      setAiError(`${result.error} Nothing was added or changed.`);
    }
  };

  const busyAdd = prep.isPending(`add-${newCategory}`);

  return (
    <PrepSection
      id={id}
      title={title}
      description={description}
      actions={
        practicable > 0 ? (
          <Button variant="secondary" size="sm" icon={Play} onClick={() => onPractice(id)}>
            {asking ? "Rehearse asking these" : "Practice these"}
          </Button>
        ) : null
      }
    >
      {children}

      <p className="iq-stats" aria-live="polite">
        {asking
          ? `${ask.total} question${ask.total === 1 ? "" : "s"} · ${ask.saved} saved for the interview · ${ask.priority} priority · ${ask.asked} asked`
          : `${stats.total} question${stats.total === 1 ? "" : "s"} · ${stats.answered} with an answer · ${stats.practiced} practiced`}
      </p>

      {editable && (
        <div className="iq-add">
          <div className="iq-add-buttons">
            <Button variant="secondary" size="sm" icon={ListPlus} onClick={addStarter} disabled={prep.isPending("starter")}>
              {prep.isPending("starter") ? "Adding..." : "Add common questions (free)"}
            </Button>
            <Button variant="secondary" size="sm" icon={Sparkles} onClick={() => setAiOpen(true)} disabled={prep.isPending("generate")} className="is-ai">
              {prep.isPending("generate") ? "Suggesting..." : "Suggest questions with AI"}
              <span className="credit-badge">Uses AI credits</span>
            </Button>
          </div>
          <form className="iq-add-form" onSubmit={addOwn} aria-label="Add your own question">
            <div className="field">
              <label className="field-label" htmlFor={`${formId}-text`}>
                Add your own question
              </label>
              <input id={`${formId}-text`} className="field-input" type="text" maxLength={LIMITS.question} value={newText} onChange={(event) => setNewText(event.target.value)} placeholder="Type a question" aria-describedby={`${formId}-example`} />
              <span id={`${formId}-example`} className="field-hint">
                {asking ? "Example: What does success look like in the first three months?" : "Example: Tell me about a time you disagreed with a teammate."}
              </span>
            </div>
            {categories.length > 1 && (
              <div className="field">
                <label className="field-label" htmlFor={`${formId}-category`}>
                  Type
                </label>
                <select id={`${formId}-category`} className="field-input" value={newCategory} onChange={(event) => setNewCategory(event.target.value)}>
                  {categories.map((category) => (
                    <option key={category} value={category}>
                      {CATEGORY_LABELS[category]}
                    </option>
                  ))}
                </select>
              </div>
            )}
            <Button variant="primary" size="sm" type="submit" icon={MessageSquarePlus} disabled={busyAdd}>
              Add
            </Button>
          </form>
        </div>
      )}

      {message && (
        <p className={`detail-notice tone-${message.tone}`} role={message.tone === "error" ? "alert" : "status"}>
          {message.tone === "error" && <AlertTriangle size={14} aria-hidden="true" />}
          {message.text}
        </p>
      )}

      {questions.length === 0 ? (
        <EmptyState compact icon={MessageSquarePlus} title="No questions here yet" description={editable ? "Add common questions for free, write your own, or ask the AI for suggestions." : "Questions can be added once the application is submitted."} />
      ) : (
        <>
          <div className="iq-toolbar">
            {asking && (
              <div className="iq-filter" role="group" aria-label="Show questions">
                {[
                  { id: "", label: "All", count: questions.length },
                  { id: "saved", label: "Saved for interview", count: ask.saved },
                  { id: "open", label: "Not asked yet", count: ask.total - ask.asked },
                ].map((option) => (
                  <button key={option.id || "all"} type="button" className={`filter-chip is-toggle${filter === option.id ? " is-active" : ""}`} aria-pressed={filter === option.id} onClick={() => setFilter(option.id)}>
                    {option.label}
                    <span className="iq-filter-count">{option.count}</span>
                  </button>
                ))}
              </div>
            )}
            {categories.length > 1 && (
              <div className="iq-filter" role="group" aria-label="Show question type">
                {[{ id: "", label: "All" }, ...categories.map((category) => ({ id: category, label: CATEGORY_LABELS[category] }))].map((option) => (
                  <button key={option.id || "all"} type="button" className={`filter-chip is-toggle${filter === option.id ? " is-active" : ""}`} aria-pressed={filter === option.id} onClick={() => setFilter(option.id)}>
                    {option.label}
                    <span className="iq-filter-count">{option.id ? questions.filter((question) => question.category === option.id).length : questions.length}</span>
                  </button>
                ))}
              </div>
            )}
            <div className="iq-expand">
              <Button variant="ghost" size="sm" icon={ChevronsUpDown} onClick={() => setExpanded(new Set(shown.map((question) => question.id)))}>
                Expand all
              </Button>
              <Button variant="ghost" size="sm" icon={ChevronsDownUp} onClick={() => setExpanded(new Set())}>
                Collapse all
              </Button>
            </div>
          </div>
          <ul className="iq-list">
            {shown.slice(0, limit).map((question) => (
              <li key={question.id}>
                {question.category === "ask" ? (
                  <AskQuestionCard
                    question={question}
                    draft={drafts[question.id]}
                    onDraft={(draft) => onDraft(question.id, draft)}
                    expanded={isOpen(question)}
                    onToggle={() => toggle(question)}
                    editable={editable}
                    busy={prep.isPending(`q-${question.id}`)}
                    onUpdate={(changes) => prep.updateQuestion(question, changes)}
                    onDelete={async () => {
                      const result = await prep.deleteQuestion(question);
                      if (result.ok) onDraft(question.id, null);
                      return result;
                    }}
                  />
                ) : (
                <QuestionCard
                  question={question}
                  showCategory={categories.length > 1}
                  draft={drafts[question.id]}
                  onDraft={(draft) => onDraft(question.id, draft)}
                  expanded={isOpen(question)}
                  onToggle={() => toggle(question)}
                  editable={editable}
                  busy={prep.isPending(`q-${question.id}`)}
                  onSave={async (changes) => {
                    const result = await prep.updateQuestion(question, changes);
                    if (result.ok) onDraft(question.id, null);
                    return result;
                  }}
                  onPracticed={(practiced) => prep.updateQuestion(question, { practiced })}
                  onDelete={async () => {
                    const result = await prep.deleteQuestion(question);
                    if (result.ok) onDraft(question.id, null);
                    return result;
                  }}
                />
                )}
              </li>
            ))}
          </ul>
          {shown.length > limit && (
            <Button variant="ghost" size="sm" onClick={() => setLimit(limit + PAGE)}>
              Show {Math.min(PAGE, shown.length - limit)} more ({shown.length - limit} not shown)
            </Button>
          )}
        </>
      )}

      <AiConfirmDialog
        open={aiOpen}
        title="Suggest practice questions with AI?"
        purpose={`Suggests up to 4 likely ${categories.map((category) => CATEGORY_LABELS[category].toLowerCase()).join(", ")} questions for this job, with hints and example answers to adapt.`}
        preview={{ feature: AI_FEATURES.PRACTICE_QUESTIONS, application_id: prep.data.application?.id, round_id: roundId || null, categories }}
        result="New questions are added to the list. Existing questions and every saved answer stay exactly as they are. If the AI fails, nothing is added."
        confirmLabel="Suggest questions"
        busy={prep.isPending("generate")}
        error={aiError}
        onConfirm={generate}
        onCancel={() => {
          setAiOpen(false);
          setAiError("");
        }}
      />
    </PrepSection>
  );
}

export default QuestionsSection;

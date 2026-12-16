import { useEffect, useId, useRef, useState } from "react";
import { AlertTriangle, ArrowLeft, CheckCircle2, Eye, EyeOff, Flag, Pause, Play, RotateCcw, SkipForward, Timer, X } from "lucide-react";

import {
  CATEGORY_LABELS,
  PRACTICE_SETS,
  TIMER_CHOICES,
  answerAndNext,
  answerSaveBlock,
  clock,
  currentQuestionId,
  finishSession,
  formatDuration,
  pauseSession,
  practiceQuestions,
  previousQuestion,
  questionSeconds,
  resumeSession,
  sessionSummary,
  setPracticeText,
  skipAndNext,
  starToText,
  startSession,
} from "../../interviewPrep";
import Button from "../ui/Button";
import ConfirmDialog from "../ui/ConfirmDialog";
import CopyButton from "../ui/CopyButton";
import EmptyState from "../ui/EmptyState";

const OUTCOME_TEXT = { practiced: "Answered", skipped: "Skipped" };

// Text practice: one question at a time with Previous / Next / Skip /
// Finish, an optional timer that can be paused, and a box for a practice
// answer that is kept while moving between questions (in this page's
// memory only - never stored unless the candidate saves it as the answer
// of a question that has none). Running out of time never clears
// anything. Works from the questions already loaded, so it also works
// offline. The summary is facts only - how many, how long - never a
// score, and this session is kept apart from overall progress.
function PracticeMode({ questions, initialSet = "all", editable, onSavePracticed, onSaveAnswer, onTextChange, onClose }) {
  const id = useId();
  const [set, setSet] = useState(PRACTICE_SETS.some((option) => option.id === initialSet) ? initialSet : "all");
  const [timer, setTimer] = useState(0);
  const [session, setSession] = useState(null);
  const [reveal, setReveal] = useState(false);
  const [tick, setTick] = useState(() => Date.now());
  const [saveState, setSaveState] = useState({ busy: false, done: false, error: "" });
  const [answerState, setAnswerState] = useState({});
  const [closeAsk, setCloseAsk] = useState(false);
  const headingRef = useRef(null);
  const available = practiceQuestions(questions, set);
  const typed = Boolean(session && Object.values(session.entries).some((entry) => entry.text.trim()));

  useEffect(() => {
    onTextChange?.(typed);
  }, [typed, onTextChange]);

  useEffect(() => {
    if (!session || session.finished || session.paused) return undefined;
    const handle = setInterval(() => setTick(Date.now()), 1000);
    return () => clearInterval(handle);
  }, [session]);

  useEffect(() => {
    headingRef.current?.focus();
  }, [session?.index, session?.finished]);

  const begin = (options = {}) => {
    const now = Date.now();
    setSession(startSession(questions, set, timer, now, options));
    setTick(now);
    setReveal(false);
    setSaveState({ busy: false, done: false, error: "" });
    setAnswerState({});
  };

  const act = (step) => {
    const now = Date.now();
    setSession((current) => step(current, now));
    setTick(now);
    setReveal(false);
  };

  const close = (
    <>
      <Button variant="ghost" size="sm" icon={X} onClick={() => (typed ? setCloseAsk(true) : onClose())}>
        Close practice
      </Button>
      <ConfirmDialog
        open={closeAsk}
        title="Close practice?"
        message="Your practice answers are kept only while practicing. Closing clears them. Copy anything you want to keep, or save it as your answer from the summary."
        confirmLabel="Close and clear"
        cancelLabel="Keep practicing"
        tone="danger"
        onConfirm={() => {
          setCloseAsk(false);
          onClose();
        }}
        onCancel={() => setCloseAsk(false)}
      />
    </>
  );

  // --------------------------------------------------------- setup
  if (!session) {
    return (
      <section className="iq-practice" aria-labelledby={`${id}-title`}>
        <div className="iq-practice-head">
          <h2 id={`${id}-title`} ref={headingRef} tabIndex={-1} className="prep-section-title">
            Practice mode
          </h2>
          {close}
        </div>
        <p className="prep-section-description">Read each question and answer out loud, in your head or in the practice box. Nothing is recorded or sent; there is no microphone and no score.</p>
        <div className="iq-practice-setup">
          <div className="field">
            <label className="field-label" htmlFor={`${id}-set`}>
              Questions
            </label>
            <select id={`${id}-set`} className="field-input" value={set} onChange={(event) => setSet(event.target.value)}>
              {PRACTICE_SETS.map((option) => (
                <option key={option.id} value={option.id}>
                  {option.label} ({practiceQuestions(questions, option.id).length})
                </option>
              ))}
            </select>
          </div>
          <div className="field">
            <label className="field-label" htmlFor={`${id}-timer`}>
              Timer (optional)
            </label>
            <select id={`${id}-timer`} className="field-input" value={timer} onChange={(event) => setTimer(Number(event.target.value))}>
              {TIMER_CHOICES.map((option) => (
                <option key={option.id} value={option.id}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>
        </div>
        {available.length === 0 ? (
          <EmptyState compact icon={Play} title="No questions in this set" description="Choose another set, or add questions in the question sections first." />
        ) : (
          <Button variant="primary" icon={Play} onClick={() => begin()}>
            Start practice ({available.length} question{available.length === 1 ? "" : "s"})
          </Button>
        )}
      </section>
    );
  }

  // --------------------------------------------------------- summary
  if (session.finished) {
    const summary = sessionSummary(session);
    const byId = new Map(questions.map((question) => [question.id, question]));
    const toSave = summary.newlyPracticedIds.filter((questionId) => byId.get(questionId) && !byId.get(questionId).practiced);
    const overall = questions.filter((question) => question.category !== "ask");
    const overallPracticed = overall.filter((question) => question.practiced).length;
    const texts = Object.fromEntries(session.order.map((questionId) => [questionId, session.entries[questionId].text]));
    const save = async () => {
      setSaveState({ busy: true, done: false, error: "" });
      const result = await onSavePracticed(toSave);
      setSaveState({ busy: false, done: result.ok, error: result.ok ? "" : result.error });
    };
    const saveAnswer = async (question, text) => {
      const blocked = answerSaveBlock(text);
      if (blocked) {
        setAnswerState((state) => ({ ...state, [question.id]: { error: blocked } }));
        return;
      }
      setAnswerState((state) => ({ ...state, [question.id]: { busy: true } }));
      const result = await onSaveAnswer(question, text);
      setAnswerState((state) => ({ ...state, [question.id]: result.ok ? { done: true } : { error: result.error } }));
    };

    return (
      <section className="iq-practice" aria-labelledby={`${id}-title`}>
        <div className="iq-practice-head">
          <h2 id={`${id}-title`} ref={headingRef} tabIndex={-1} className="prep-section-title">
            Practice summary
          </h2>
          {close}
        </div>
        <h3 className="iq-summary-title">This session</h3>
        <dl className="iq-summary">
          <div>
            <dt>Answered</dt>
            <dd>
              {summary.practiced} of {summary.inSet}
            </dd>
          </div>
          <div>
            <dt>Skipped</dt>
            <dd>{summary.skipped}</dd>
          </div>
          <div>
            <dt>Not reached</dt>
            <dd>{summary.notReached}</dd>
          </div>
          <div>
            <dt>Total time</dt>
            <dd>{formatDuration(summary.totalSeconds)}</dd>
          </div>
          <div>
            <dt>Average per answer</dt>
            <dd>{summary.practiced ? formatDuration(summary.averageSeconds) : "-"}</dd>
          </div>
          <div>
            <dt>{session.timer > 0 ? `Over ${formatDuration(session.timer)}` : "Time limit"}</dt>
            <dd>{session.timer > 0 ? summary.overTime : "None set"}</dd>
          </div>
        </dl>
        <p className="detail-muted">
          Counts and times only. How well you answered is yours to judge - no score is given.
          {summary.practicedBefore > 0 && ` ${summary.practicedBefore} of these question${summary.practicedBefore === 1 ? " was" : "s were"} already marked as practiced before this session; marking ${summary.practicedBefore === 1 ? "it" : "them"} again changes nothing.`}
        </p>
        <p className="iq-overall">
          <strong>Overall progress</strong> (all sessions, saved with this application): {overallPracticed} of {overall.length} questions marked as practiced.
        </p>

        {editable && toSave.length > 0 && !saveState.done && (
          <div className="iq-practice-save">
            <Button variant="primary" icon={CheckCircle2} onClick={save} disabled={saveState.busy}>
              {saveState.busy ? "Saving..." : `Mark ${toSave.length} question${toSave.length === 1 ? "" : "s"} as practiced`}
            </Button>
            <span className="detail-muted">Optional. Only questions you answered in this session that were not practiced before.</span>
          </div>
        )}
        {saveState.done && (
          <p className="detail-notice tone-success" role="status">
            <CheckCircle2 size={14} aria-hidden="true" /> Saved to your overall progress.
          </p>
        )}
        {saveState.error && (
          <p className="detail-notice tone-error" role="alert">
            <AlertTriangle size={14} aria-hidden="true" /> {saveState.error} Your practice summary is still here; try again when you are online.
          </p>
        )}

        <h3 className="iq-summary-title">Questions in this session</h3>
        <ol className="iq-session-list">
          {session.order.map((questionId) => {
            const question = byId.get(questionId);
            const entry = session.entries[questionId];
            const text = entry.text.trim();
            const state = answerState[questionId] || {};
            const canSaveAnswer = editable && question && question.category !== "ask" && text && !String(question.answer || "").trim();
            return (
              <li key={questionId} className="iq-session-item">
                <div className="iq-session-row">
                  <span className="iq-session-question">{question ? question.question : "Deleted question"}</span>
                  <span className={`status-badge tone-${entry.outcome === "practiced" ? "success" : "neutral"}`}>{OUTCOME_TEXT[entry.outcome] || "Not reached"}</span>
                  <span className="detail-muted">{formatDuration(entry.seconds)}</span>
                </div>
                {text && (
                  <details className="iq-session-text">
                    <summary>Your practice answer</summary>
                    <p className="iv-pre">{text}</p>
                    <div className="iq-session-actions">
                      <CopyButton text={text} label="Copy" />
                      {canSaveAnswer && !state.done && (
                        <Button variant="secondary" size="sm" onClick={() => saveAnswer(question, text)} disabled={state.busy}>
                          {state.busy ? "Saving..." : "Save as my answer"}
                        </Button>
                      )}
                      {state.done && <span className="detail-muted">Saved as your answer.</span>}
                      {question && String(question.answer || "").trim() && <span className="detail-muted">This question already has a saved answer; it was not changed.</span>}
                    </div>
                    {state.error && (
                      <p className="detail-notice tone-error" role="alert">
                        {state.error}
                      </p>
                    )}
                  </details>
                )}
              </li>
            );
          })}
        </ol>

        <div className="iq-practice-buttons">
          {summary.skippedIds.length > 0 && (
            <Button variant="primary" icon={RotateCcw} onClick={() => begin({ ids: summary.skippedIds, texts })}>
              Practice the {summary.skippedIds.length} skipped question{summary.skippedIds.length === 1 ? "" : "s"}
            </Button>
          )}
          <Button variant="secondary" icon={Play} onClick={() => begin({ texts })}>
            Practice again
          </Button>
          <Button variant="ghost" onClick={() => setSession(null)}>
            Choose other questions
          </Button>
        </div>
      </section>
    );
  }

  // --------------------------------------------------------- question
  const questionId = currentQuestionId(session);
  const question = questions.find((item) => item.id === questionId);
  const entry = session.entries[questionId];
  const elapsed = questionSeconds(session, tick);
  const over = session.timer > 0 && elapsed > session.timer;
  const own = question ? [String(question.answer || "").trim(), starToText(question.star)].filter(Boolean).join("\n\n") : "";
  const asking = question?.category === "ask";
  const last = session.index === session.order.length - 1;

  return (
    <section className="iq-practice is-running" aria-labelledby={`${id}-title`}>
      <div className="iq-practice-top">
        <h2 className="sr-only">Practice mode</h2>
        {close}
      </div>
      <div className="iq-practice-head">
        <p className="iq-practice-progress">
          Question {session.index + 1} of {session.order.length}
          {entry.outcome && <span className="detail-muted"> · {OUTCOME_TEXT[entry.outcome].toLowerCase()} earlier</span>}
        </p>
        <div className="iq-practice-timer">
          <span className={`iq-timer${over ? " is-over" : ""}${session.paused ? " is-paused" : ""}`} role="timer" aria-live="off">
            <Timer size={16} aria-hidden="true" />
            {session.timer ? `${clock(elapsed)} / ${clock(session.timer)}` : clock(elapsed)}
            {session.paused && <span> paused</span>}
            {over && <span className="sr-only"> - over the time you chose</span>}
          </span>
          <Button variant="ghost" size="sm" iconOnly icon={session.paused ? Play : Pause} onClick={() => act(session.paused ? resumeSession : pauseSession)}>
            {session.paused ? "Resume timer" : "Pause timer"}
          </Button>
        </div>
      </div>
      <div className="iq-practice-bar" aria-hidden="true">
        <span style={{ width: `${Math.round((session.index / session.order.length) * 100)}%` }} />
      </div>
      {question ? (
        <>
          <p className="status-badge tone-neutral">{CATEGORY_LABELS[question.category]}</p>
          <h2 id={`${id}-title`} ref={headingRef} tabIndex={-1} className="iq-practice-question">
            {question.question}
          </h2>
          {question.hint && <p className="iq-hint">{question.hint}</p>}
          {over && <p className="detail-notice tone-warning">Over the time you chose. That is fine - finish your thought; nothing you typed is cleared.</p>}
          {asking ? (
            <p className="detail-muted">You ask this one. Say it out loud in your own words; there is nothing to answer.</p>
          ) : (
            <div className="field">
              <label className="field-label" htmlFor={`${id}-text`}>
                Practice answer <span className="field-optional">(optional, kept only while practicing)</span>
              </label>
              <textarea id={`${id}-text`} className="field-input" rows={5} maxLength={8000} value={entry.text} onChange={(event) => setSession((current) => setPracticeText(current, questionId, event.target.value))} />
            </div>
          )}
          {!asking && (
            <>
              <Button variant="ghost" size="sm" icon={reveal ? EyeOff : Eye} onClick={() => setReveal(!reveal)} aria-expanded={reveal} aria-controls={`${id}-own`}>
                {reveal ? "Hide my saved answer" : "Show my saved answer"}
              </Button>
              <div id={`${id}-own`} hidden={!reveal} className="iq-practice-own">
                {own ? <p className="iv-pre">{own}</p> : <p className="detail-muted">No saved answer for this question yet.</p>}
              </div>
            </>
          )}
        </>
      ) : (
        <p className="detail-muted" id={`${id}-title`}>
          This question was deleted. Skip it.
        </p>
      )}
      <div className="iq-practice-controls">
        <Button variant="ghost" icon={ArrowLeft} onClick={() => act(previousQuestion)} disabled={session.index === 0}>
          Previous
        </Button>
        <Button variant="primary" icon={CheckCircle2} onClick={() => act(answerAndNext)}>
          {last ? "Answered - finish" : asking ? "Done - next" : "Answered - next"}
        </Button>
        <Button variant="secondary" icon={SkipForward} onClick={() => act(skipAndNext)}>
          Skip
        </Button>
        <Button variant="ghost" icon={Flag} onClick={() => act(finishSession)}>
          Finish
        </Button>
      </div>
    </section>
  );
}

export default PracticeMode;

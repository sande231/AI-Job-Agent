import { useEffect, useId, useRef, useState } from "react";
import { AlertTriangle, CheckCircle2, Eye, EyeOff, Flag, Play, SkipForward, Timer, X } from "lucide-react";

import {
  CATEGORY_LABELS,
  PRACTICE_SETS,
  TIMER_CHOICES,
  clock,
  finishSession,
  formatDuration,
  practiceQuestions,
  recordAnswer,
  sessionSummary,
  starToText,
  startSession,
} from "../../interviewPrep";
import Button from "../ui/Button";
import EmptyState from "../ui/EmptyState";

// Text practice: one question at a time, optional timer, the user's own
// saved answer one click away. Works from the questions already loaded
// (no request while practising, so it also works offline). The summary
// is facts only - how many, how long - never a score. Questions are
// marked as practiced only when the user chooses to save that.
function PracticeMode({ questions, initialSet = "all", editable, onSavePracticed, onClose }) {
  const id = useId();
  const [set, setSet] = useState(PRACTICE_SETS.some((option) => option.id === initialSet) ? initialSet : "all");
  const [timer, setTimer] = useState(0);
  const [session, setSession] = useState(null);
  const [reveal, setReveal] = useState(false);
  const [tick, setTick] = useState(() => Date.now());
  const [saveState, setSaveState] = useState({ busy: false, done: false, error: "" });
  const headingRef = useRef(null);
  const available = practiceQuestions(questions, set);

  useEffect(() => {
    if (!session || session.finished) return undefined;
    const handle = setInterval(() => setTick(Date.now()), 1000);
    return () => clearInterval(handle);
  }, [session]);

  useEffect(() => {
    headingRef.current?.focus();
  }, [session?.index, session?.finished]);

  const start = () => {
    const now = Date.now();
    setSession(startSession(questions, set, timer, now));
    setTick(now);
    setReveal(false);
    setSaveState({ busy: false, done: false, error: "" });
  };

  const next = (outcome) => {
    setSession((current) => recordAnswer(current, outcome, Date.now()));
    setReveal(false);
  };

  // --------------------------------------------------------- setup
  if (!session) {
    return (
      <section className="iq-practice" aria-labelledby={`${id}-title`}>
        <div className="iq-practice-head">
          <h2 id={`${id}-title`} ref={headingRef} tabIndex={-1} className="prep-section-title">
            Practice mode
          </h2>
          <Button variant="ghost" size="sm" icon={X} onClick={onClose}>
            Close practice
          </Button>
        </div>
        <p className="prep-section-description">Read each question, answer out loud or in your head, then move on. Nothing is recorded or sent; there is no microphone and no score.</p>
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
          <Button variant="primary" icon={Play} onClick={start}>
            Start practice ({available.length} question{available.length === 1 ? "" : "s"})
          </Button>
        )}
      </section>
    );
  }

  // --------------------------------------------------------- summary
  if (session.finished) {
    const summary = sessionSummary(session);
    const toSave = summary.practicedIds.filter((questionId) => !questions.find((question) => question.id === questionId)?.practiced);
    const save = async () => {
      setSaveState({ busy: true, done: false, error: "" });
      const result = await onSavePracticed(toSave);
      setSaveState({ busy: false, done: result.ok, error: result.ok ? "" : result.error });
    };

    return (
      <section className="iq-practice" aria-labelledby={`${id}-title`}>
        <div className="iq-practice-head">
          <h2 id={`${id}-title`} ref={headingRef} tabIndex={-1} className="prep-section-title">
            Practice summary
          </h2>
          <Button variant="ghost" size="sm" icon={X} onClick={onClose}>
            Close practice
          </Button>
        </div>
        <dl className="iq-summary">
          <div>
            <dt>Questions answered</dt>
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
          {session.timer > 0 && (
            <div>
              <dt>Over {formatDuration(session.timer)}</dt>
              <dd>{summary.overTime}</dd>
            </div>
          )}
        </dl>
        <p className="detail-muted">These are counts and times only. How well you answered is yours to judge - no score is given.</p>
        {editable && toSave.length > 0 && !saveState.done && (
          <div className="iq-practice-save">
            <Button variant="primary" icon={CheckCircle2} onClick={save} disabled={saveState.busy}>
              {saveState.busy ? "Saving..." : `Mark ${toSave.length} question${toSave.length === 1 ? "" : "s"} as practiced`}
            </Button>
            <span className="detail-muted">Optional. Only the questions you answered.</span>
          </div>
        )}
        {saveState.done && (
          <p className="detail-notice tone-success" role="status">
            <CheckCircle2 size={14} aria-hidden="true" /> Saved.
          </p>
        )}
        {saveState.error && (
          <p className="detail-notice tone-error" role="alert">
            <AlertTriangle size={14} aria-hidden="true" /> {saveState.error} Your practice summary is still here; try again when you are online.
          </p>
        )}
        <div className="iq-practice-buttons">
          <Button variant="secondary" icon={Play} onClick={start}>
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
  const question = questions.find((item) => item.id === session.order[session.index]);
  const elapsed = Math.max(0, Math.floor((tick - session.questionStartedAt) / 1000));
  const over = session.timer > 0 && elapsed > session.timer;
  const own = question ? [String(question.answer || "").trim(), starToText(question.star)].filter(Boolean).join("\n\n") : "";

  return (
    <section className="iq-practice is-running" aria-labelledby={`${id}-title`}>
      <div className="iq-practice-head">
        <p className="iq-practice-progress">
          Question {session.index + 1} of {session.order.length}
        </p>
        <span className={`iq-timer${over ? " is-over" : ""}`} role="timer" aria-live="off">
          <Timer size={16} aria-hidden="true" />
          {session.timer ? `${clock(elapsed)} / ${clock(session.timer)}` : clock(elapsed)}
          {over && <span className="sr-only"> - over the time you chose</span>}
        </span>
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
          {over && <p className="detail-notice tone-warning">Over the time you chose. That is fine - finish your thought, then move on.</p>}
          <Button variant="ghost" size="sm" icon={reveal ? EyeOff : Eye} onClick={() => setReveal(!reveal)} aria-expanded={reveal} aria-controls={`${id}-own`}>
            {reveal ? "Hide my saved answer" : "Show my saved answer"}
          </Button>
          <div id={`${id}-own`} hidden={!reveal} className="iq-practice-own">
            {own ? <p className="iv-pre">{own}</p> : <p className="detail-muted">No saved answer for this question yet.</p>}
          </div>
        </>
      ) : (
        <p className="detail-muted" id={`${id}-title`}>
          This question was deleted. Skip it.
        </p>
      )}
      <div className="iq-practice-buttons">
        <Button variant="primary" icon={CheckCircle2} onClick={() => next("practiced")}>
          I answered it - next
        </Button>
        <Button variant="secondary" icon={SkipForward} onClick={() => next("skipped")}>
          Skip
        </Button>
        <Button variant="ghost" icon={Flag} onClick={() => setSession((current) => finishSession(current))}>
          End practice
        </Button>
      </div>
    </section>
  );
}

export default PracticeMode;

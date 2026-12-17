import { useEffect, useRef, useState } from "react";
import { AlertCircle, SearchX } from "lucide-react";

import { askStats, PREP_SECTIONS, SECTION_CATEGORIES, checklistProgress, draftChanged, focusRound, notesChanged, notesForm, questionStats, questionsFor, sanitizeSection } from "../interviewPrep";
import { recall, remember } from "../pageMemory";
import { registerUnsaved } from "../unsavedChanges";
import { useInterviewPrep } from "../useInterviewPrep";
import { usePreparation } from "../usePreparation";
import NotesSection from "../components/interviewPrep/NotesSection";
import PracticeMode from "../components/interviewPrep/PracticeMode";
import { InterviewChecklist, InterviewPrepHeader, OverviewSection, ResearchSection, SkillsInJob } from "../components/interviewPrep/PrepSections";
import QuestionsSection from "../components/interviewPrep/QuestionsSection";
import PreparationNav from "../components/preparation/PreparationNav";
import { PrepProgress } from "../components/preparation/ReadinessChecklist";
import ResumeReviewSection from "../components/preparation/ResumeReviewSection";
import Button from "../components/ui/Button";
import ConfirmDialog from "../components/ui/ConfirmDialog";
import EmptyState from "../components/ui/EmptyState";
import { SkeletonBlock } from "../components/ui/LoadingSkeleton";
import { apiRequest } from "../api";

function WorkspaceSkeleton() {
  return (
    <div className="prep-page" role="status" aria-busy="true">
      <span className="sr-only">Loading interview preparation...</span>
      <SkeletonBlock height={120} radius={12} />
      <div className="prep-layout">
        <SkeletonBlock height={280} radius={12} />
        <SkeletonBlock height={420} radius={12} />
      </div>
    </div>
  );
}

const QUESTION_SECTIONS = {
  behavioral: { title: "Behavioral questions", description: "Introduction, behavioral and situational questions. Answer in your own words; use STAR to plan stories from real experience." },
  technical: { title: "Technical & role-specific questions", description: "Technical topics, questions about this role and about your projects. Only claim what you have really done." },
  ask: { title: "Questions to ask", description: "Questions for the interviewer at the end. Pick two or three that you really want answered." },
};

// The interview preparation workspace of one application. Opening it
// only reads data (no AI, no changes). Unsaved answers and notes live in
// this page's memory (never browser storage); leaving asks first.
function InterviewPrepPage({ applicationId, roundId = null, onBack, onViewAnalysis, api = apiRequest }) {
  const prep = useInterviewPrep(applicationId, api);
  const info = usePreparation(applicationId, api);
  const [now] = useState(() => new Date());
  const [section, setSectionState] = useState(() => sanitizeSection(recall(`interview-prep:${applicationId}:section`, "overview")));
  const [chosenRound, setChosenRound] = useState(roundId);
  const [drafts, setDrafts] = useState({});
  const [notes, setNotes] = useState(null);
  const [practice, setPractice] = useState(null);
  const [checkError, setCheckError] = useState("");
  const [leaveAsk, setLeaveAsk] = useState(false);
  const contentRef = useRef(null);
  const moved = useRef(false);

  const data = prep.data;
  const round = data ? focusRound(data.rounds, chosenRound) : null;
  const notesFormValue = notes && notes.roundId === round?.id ? notes.form : notesForm(round);
  const draftsChanged = data ? data.questions.some((question) => draftChanged(question, drafts[question.id])) : false;
  // Text typed in practice mode counts as unsaved too (kept in memory only).
  const [practiceText, setPracticeText] = useState(false);
  const unsaved = draftsChanged || notesChanged(round, notesFormValue) || (Boolean(practice) && practiceText);
  useEffect(() => registerUnsaved(`interview-prep-${applicationId}`, () => unsaved), [applicationId, unsaved]);

  const openSection = (id) => {
    // Practice text is kept only while practicing: ask before it goes.
    if (practice && practiceText && !window.confirm("Close practice? Your practice answers are cleared (saved answers are not affected).")) return;
    setPractice(null);
    setPracticeText(false);
    setSectionState(remember(`interview-prep:${applicationId}:section`, sanitizeSection(id)));
    moved.current = true;
  };

  useEffect(() => {
    if (!moved.current) return;
    moved.current = false;
    contentRef.current?.querySelector(".prep-section-title")?.focus({ preventScroll: true });
    contentRef.current?.scrollIntoView({ block: "start", behavior: "auto" });
  }, [section, practice]);

  const back = () => (unsaved ? setLeaveAsk(true) : onBack());
  const leave = () => {
    setLeaveAsk(false);
    onBack({ force: true });
  };

  if (prep.status === "loading") return <WorkspaceSkeleton />;

  if (prep.status === "missing") {
    return (
      <div className="prep-page">
        <EmptyState icon={SearchX} title="This application no longer exists" description="It may have been deleted in another tab." action={<Button variant="primary" onClick={onBack}>Back to Interviews</Button>} />
      </div>
    );
  }

  if (prep.status === "error" || !data) {
    return (
      <div className="prep-page">
        <EmptyState
          tone="error"
          icon={AlertCircle}
          title="Could not open interview preparation"
          description={`${prep.error} Nothing was changed.`}
          action={
            <div className="empty-actions">
              <Button variant="primary" onClick={() => prep.reload()}>
                Try again
              </Button>
              <Button variant="secondary" onClick={onBack}>
                Back to Interviews
              </Button>
            </div>
          }
        />
      </div>
    );
  }

  const application = data.application;
  const editable = Boolean(data.editable);
  const setDraft = (id, draft) => setDrafts((current) => ({ ...current, [id]: draft }));
  const setNotesForm = (form) => setNotes({ roundId: round?.id, form });
  const progress = checklistProgress(data.checklist.items, data.checklist.checklist);

  const marks = {};
  for (const id of Object.keys(QUESTION_SECTIONS)) {
    const list = questionsFor(data.questions, SECTION_CATEGORIES[id]);
    const stats = questionStats(list);
    if (list.some((question) => draftChanged(question, drafts[question.id]))) marks[id] = { tone: "warning", label: "Unsaved" };
    else if (id === "ask") {
      const ask = askStats(list);
      if (ask.total) marks[id] = { tone: ask.saved ? "success" : "neutral", label: `${ask.saved} saved` };
    } else if (stats.total) marks[id] = { tone: stats.answered === stats.total ? "success" : "neutral", label: `${stats.answered}/${stats.total}` };
  }
  marks.checklist = { tone: progress.done === progress.total && progress.total ? "success" : "neutral", label: `${progress.done}/${progress.total}` };
  if (notesChanged(round, notesFormValue)) marks.notes = { tone: "warning", label: "Unsaved" };

  const setCheck = async (id, value) => {
    setCheckError("");
    const result = await prep.setChecklistItem(id, value);
    if (!result.ok) setCheckError(result.error);
  };

  const savePracticed = async (ids) => {
    for (const id of ids) {
      const question = prep.data.questions.find((item) => item.id === id);
      if (!question || question.practiced) continue;
      const result = await prep.updateQuestion(question, { practiced: true });
      if (!result.ok) return result;
    }
    return { ok: true };
  };

  const questionProps = { prep, drafts, onDraft: setDraft, editable, roundId: round?.id, onPractice: (set) => setPractice({ set }) };

  let body;
  if (practice) {
    body = (
      <PracticeMode
        questions={data.questions}
        initialSet={practice.set}
        editable={editable}
        onSavePracticed={savePracticed}
        onSaveAnswer={(question, text) => {
          const latest = prep.data.questions.find((item) => item.id === question.id);
          return latest ? prep.updateQuestion(latest, { answer: text }) : Promise.resolve({ ok: false, error: "This question was deleted." });
        }}
        onTextChange={setPracticeText}
        onClose={() => {
          setPractice(null);
          setPracticeText(false);
        }}
      />
    );
  } else if (section === "overview") {
    body = <OverviewSection data={data} round={round} now={now} onOpen={openSection} onPractice={(set) => setPractice({ set })} />;
  } else if (section === "research") {
    body = (
      <ResearchSection application={application} onViewAnalysis={onViewAnalysis && application.analysis_job_id ? () => onViewAnalysis(application) : null}>
        <SkillsInJob profile={info.profile} description={application.description} />
      </ResearchSection>
    );
  } else if (section === "resume") {
    body = (
      <>
        {info.status === "ready" ? (
          <ResumeReviewSection application={{ ...application, ...(info.application || {}) }} profile={info.profile} analysis={info.analysis} onViewAnalysis={null} />
        ) : info.status === "loading" ? (
          <SkeletonBlock height={200} radius={12} />
        ) : (
          <p className="detail-notice tone-warning" role="alert">
            <AlertCircle size={16} aria-hidden="true" /> Your profile could not be loaded: {info.error}
            <Button variant="ghost" size="sm" onClick={info.retry}>
              Try again
            </Button>
          </p>
        )}
        <QuestionsSection id="resume-questions" title="Questions about your resume" description="Practice explaining the items on your resume. Only mention what is really there." categories={SECTION_CATEGORIES.resume} {...questionProps} />
      </>
    );
  } else if (QUESTION_SECTIONS[section]) {
    body = <QuestionsSection key={section} id={section} title={QUESTION_SECTIONS[section].title} description={QUESTION_SECTIONS[section].description} categories={SECTION_CATEGORIES[section]} {...questionProps} />;
  } else if (section === "checklist") {
    body = <InterviewChecklist checklist={data.checklist} editable={editable} error={checkError} onSet={setCheck} onOpen={openSection} />;
  } else {
    body = <NotesSection key={round?.id || "none"} round={round} form={notesFormValue} onFormChange={setNotesForm} editable={editable} prep={prep} now={now} />;
  }

  // Practising: a focused view without the workspace header and menu.
  if (practice) {
    return (
      <div className="prep-page iq-page is-practicing">
        <p className="iq-practice-context">
          Practicing for <strong>{application.title || "Untitled position"}</strong>
          {application.company ? ` at ${application.company}` : ""}
        </p>
        {prep.error && (
          <p className="detail-notice tone-warning" role="alert">
            <AlertCircle size={16} aria-hidden="true" /> {prep.error}
          </p>
        )}
        <div className="prep-content iq-practice-content" ref={contentRef}>
          {body}
        </div>
        <ConfirmDialog
          open={leaveAsk}
          title="Leave without saving?"
          message="You have unsaved answers, notes or practice text. They are kept only on this page and will be lost."
          confirmLabel="Leave and discard"
          cancelLabel="Stay"
          tone="danger"
          onConfirm={leave}
          onCancel={() => setLeaveAsk(false)}
        />
      </div>
    );
  }

  return (
    <div className="prep-page iq-page">
      <InterviewPrepHeader
        application={application}
        round={round}
        rounds={data.rounds}
        onRound={(id) => {
          // Notes belong to one round: unsaved ones would be hidden by the switch.
          if (notesChanged(round, notesFormValue) && !window.confirm("Discard your unsaved notes for this round?")) return;
          setNotes(null);
          setChosenRound(id);
        }}
        now={now}
        onBack={back}
        progress={<PrepProgress items={data.checklist.items} values={data.checklist.checklist} compact />}
      />
      {!editable && (
        <p className="detail-notice tone-info">
          <AlertCircle size={16} aria-hidden="true" /> This application is not submitted, so interview preparation is read-only. Mark it as applied on the Applications page first.
        </p>
      )}
      {prep.error && (
        <p className="detail-notice tone-warning" role="alert">
          <AlertCircle size={16} aria-hidden="true" /> {prep.error}
        </p>
      )}
      <div className="prep-layout">
        <PreparationNav sections={PREP_SECTIONS} current={practice ? "" : section} onSelect={openSection} marks={marks} />
        <div className="prep-content" ref={contentRef}>
          {body}
        </div>
      </div>
      <ConfirmDialog
        open={leaveAsk}
        title="Leave without saving?"
        message="You have unsaved answers, notes or practice text. They are kept only on this page and will be lost."
        confirmLabel="Leave and discard"
        cancelLabel="Stay"
        tone="danger"
        onConfirm={leave}
        onCancel={() => setLeaveAsk(false)}
      />
    </div>
  );
}

export default InterviewPrepPage;

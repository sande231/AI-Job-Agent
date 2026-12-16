import { useEffect, useRef, useState } from "react";
import { AlertCircle, CheckCircle2, ClipboardList, SearchX } from "lucide-react";

import { apiRequest, getErrorMessage } from "../api";
import { canPrepare, missingPersonal, personalRows, sectionIndex, sectionMarks, sectionsFor } from "../preparation";
import { clearPrivateAnswers, installPrivateUnloadWarning, readPrepMemory, writePrepMemory } from "../prepMemory";
import { hasUnsavedAnswers } from "../answers";
import { findDocument, isDirty } from "../materials";
import { LEAVE_MESSAGE, registerUnsaved } from "../unsavedChanges";
import { useChecklist } from "../useChecklist";
import { useMaterials } from "../useMaterials";
import { usePreparation } from "../usePreparation";
import AnswersSection from "../components/preparation/AnswersSection";
import CoverLetterSection from "../components/preparation/CoverLetterSection";
import DocumentsSection from "../components/preparation/DocumentsSection";
import FinalReviewSection from "../components/preparation/FinalReviewSection";
import LetterExportButtons from "../components/preparation/LetterExportButtons";
import { documentFileName } from "../documentExport";
import OverviewSection, { NextSectionButton } from "../components/preparation/OverviewSection";
import PersonalInfoSection from "../components/preparation/PersonalInfoSection";
import PreparationHeader from "../components/preparation/PreparationHeader";
import PreparationNav from "../components/preparation/PreparationNav";
import PrivateQuestionsSection from "../components/preparation/PrivateQuestionsSection";
import ReadinessChecklist, { PrepProgress } from "../components/preparation/ReadinessChecklist";
import ResumeReviewSection from "../components/preparation/ResumeReviewSection";
import Button from "../components/ui/Button";
import EmptyState from "../components/ui/EmptyState";
import { SkeletonBlock } from "../components/ui/LoadingSkeleton";

function WorkspaceSkeleton() {
  return (
    <div className="prep-page" role="status" aria-busy="true">
      <span className="sr-only">Loading the preparation workspace...</span>
      <SkeletonBlock height={120} radius={12} />
      <div className="prep-layout">
        <SkeletonBlock height={280} radius={12} />
        <SkeletonBlock height={420} radius={12} />
      </div>
    </div>
  );
}

// The Application Preparation workspace for one application. Opening it
// only reads data (no status change, no AI). The user applies on the
// employer's site; nothing is submitted from here.
function PreparationPage({ applicationId, onBack, onNavigate = () => {}, onViewAnalysis, api = apiRequest }) {
  const data = usePreparation(applicationId, api);
  const checklist = useChecklist(applicationId, api);
  const materials = useMaterials(applicationId, api);
  // Unsaved editor text, in this page's memory only (lost when the
  // workspace is closed - leaving asks first).
  const [letterDraft, setLetterDraft] = useState(null);
  const [answers, setAnswers] = useState({ ai: {}, warnings: [], generatedAt: null });
  const [answerDrafts, setAnswerDrafts] = useState({});
  const [now] = useState(() => new Date());
  const [section, setSectionState] = useState(() => readPrepMemory(applicationId, "section"));
  const [overrides, setOverridesState] = useState(() => readPrepMemory(applicationId, "personal"));
  const [statusBusy, setStatusBusy] = useState(false);
  const [message, setMessage] = useState(null);
  const contentRef = useRef(null);
  const moved = useRef(false);

  const application = data.application;
  const sections = application ? sectionsFor(application) : [];
  const current = sections[sectionIndex(sections, section)]?.id || "overview";

  // Edits open in the Documents section are lost when it closes: ask.
  const documentEdits = useRef(new Set());
  const openSection = (id) => {
    if (current === "documents" && id !== "documents" && documentEdits.current.size > 0 && !globalThis.window?.confirm?.(LEAVE_MESSAGE)) {
      return;
    }
    setSectionState(writePrepMemory(applicationId, "section", id));
    moved.current = true;
  };

  // After choosing a section, focus its heading (keyboard and screen
  // reader users land on the new content) and bring it into view.
  useEffect(() => {
    if (!moved.current) return;
    moved.current = false;
    const heading = contentRef.current?.querySelector(".prep-section-title");
    heading?.focus({ preventScroll: true });
    contentRef.current?.scrollIntoView({ block: "start", behavior: "auto" });
  }, [current]);

  const letterSaved = findDocument(materials.documents, "cover_letter")?.current?.content ?? "";
  const letterDirty = isDirty(letterDraft, letterSaved);
  const answersUnsaved = hasUnsavedAnswers(materials.documents, answers.ai, answerDrafts);
  const unsaved = letterDirty || answersUnsaved;
  const unsavedSections = [
    letterDirty && { id: "cover-letter", label: "Cover letter" },
    answersUnsaved && { id: "answers", label: "AI application answers" },
  ].filter(Boolean);
  useEffect(() => registerUnsaved(`preparation-${applicationId}`, () => unsaved), [applicationId, unsaved]);
  useEffect(() => {
    installPrivateUnloadWarning();
  }, []);

  const setOverrides = (next) => setOverridesState(writePrepMemory(applicationId, "personal", next));

  // An explicit choice only: opening the workspace never changes the status.
  const markPreparing = async () => {
    setStatusBusy(true);
    setMessage(null);
    try {
      await api(`/applications/${applicationId}/status`, { method: "PUT", body: { status: "Preparing" } });
      data.replaceApplication({ status: "Preparing" });
      setMessage({ tone: "success", text: "Marked as Preparing." });
    } catch (error) {
      setMessage({ tone: "error", text: getErrorMessage(error) });
    } finally {
      setStatusBusy(false);
    }
  };

  // Cover letter exports (Word, print / PDF): the sender block uses the
  // personal information shown in this workspace. Never private answers.
  const renderLetterExport = (doc, disabledReason = "") => {
    if (doc?.doc_type !== "cover_letter") return null;
    const contact = Object.fromEntries(personalRows(data.profile, overrides).map((row) => [row.key, row.value]));
    return (
      <LetterExportButtons
        content={doc.current?.content}
        contact={contact}
        company={data.application?.company}
        fileName={documentFileName(doc, data.application, "docx")}
        disabledReason={disabledReason}
      />
    );
  };

  // Only after the user confirmed the date in the existing dialog.
  const markApplied = async (date) => {
    try {
      await api(`/applications/${applicationId}/mark-applied`, { method: "POST", body: { date_applied: date } });
      data.replaceApplication({ status: "Applied", date_applied: date });
      // Not needed any more, and never stored: cleared from this tab.
      clearPrivateAnswers(applicationId);
      materials.reload();
      checklist.reload();
      setMessage({ tone: "success", text: `Marked as applied on ${date}. Saved documents stay viewable here.` });
      return { ok: true };
    } catch (error) {
      return { ok: false, error: getErrorMessage(error) };
    }
  };

  if (data.status === "loading") {
    return <WorkspaceSkeleton />;
  }

  if (data.status === "error") {
    return (
      <div className="prep-page">
        <EmptyState
          icon={AlertCircle}
          title="Could not open the preparation workspace"
          description={data.error}
          action={
            <div className="empty-actions">
              <Button variant="primary" onClick={data.retry}>
                Try again
              </Button>
              <Button variant="secondary" onClick={onBack}>
                Back to Applications
              </Button>
            </div>
          }
        />
      </div>
    );
  }

  if (data.status === "missing") {
    return (
      <div className="prep-page">
        <EmptyState
          icon={SearchX}
          title="This application no longer exists"
          description="It may have been deleted in another tab."
          action={
            <Button variant="primary" onClick={onBack}>
              Back to Applications
            </Button>
          }
        />
      </div>
    );
  }

  const shared = { application, sections };

  return (
    <div className="prep-page">
      <PreparationHeader
        application={application}
        now={now}
        onBack={onBack}
        progress={checklist.status === "ready" ? <PrepProgress items={checklist.items} values={checklist.values} compact /> : null}
      >
        {application.status === "Saved" && (
          <Button variant="secondary" size="sm" icon={ClipboardList} onClick={markPreparing} disabled={statusBusy}>
            {statusBusy ? "Saving..." : "Mark as Preparing"}
          </Button>
        )}
      </PreparationHeader>

      {message && (
        <p className={`app-message tone-${message.tone}`} role={message.tone === "error" ? "alert" : "status"}>
          {message.tone === "error" ? <AlertCircle size={16} aria-hidden="true" /> : <CheckCircle2 size={16} aria-hidden="true" />}
          <span>{message.text}</span>
        </p>
      )}

      <div className="prep-layout">
        <PreparationNav sections={sections} current={current} onSelect={openSection} marks={checklist.status === "ready" ? sectionMarks(checklist.items, checklist.values, sections) : {}} />

        <div className="prep-content" ref={contentRef}>
          {current === "overview" && <OverviewSection {...shared} onOpen={openSection} checklist={<ReadinessChecklist checklist={checklist} applicationId={applicationId} />} />}
          {current === "personal" && canPrepare(application) && (
            <PersonalInfoSection
              applicationId={applicationId}
              profile={data.profile}
              overrides={overrides}
              onOverridesChange={setOverrides}
              onEditProfile={() => onNavigate("profile")}
            />
          )}
          {current === "resume" && (
            <ResumeReviewSection application={application} profile={data.profile} analysis={data.analysis} onViewAnalysis={onViewAnalysis ? () => onViewAnalysis(application) : null} />
          )}
          {current === "cover-letter" && (
            <CoverLetterSection
              materials={materials}
              draft={letterDraft}
              onDraftChange={setLetterDraft}
              editable={canPrepare(application) && materials.editable}
              hasResume={Boolean(data.profile?.has_resume)}
              onEditProfile={() => onNavigate("profile")}
              renderExport={renderLetterExport}
            />
          )}
          {current === "answers" && (
            <AnswersSection
              applicationId={applicationId}
              materials={materials}
              answers={answers}
              onAnswersChange={setAnswers}
              drafts={answerDrafts}
              onDraftsChange={setAnswerDrafts}
              editable={canPrepare(application) && materials.editable}
              hasResume={Boolean(data.profile?.has_resume)}
              checklist={checklist}
              onEditProfile={() => onNavigate("profile")}
              api={api}
            />
          )}
          {current === "private" && canPrepare(application) && <PrivateQuestionsSection applicationId={applicationId} editable checklist={checklist} />}
          {current === "documents" && (
            <DocumentsSection
              application={application}
              materials={materials}
              editable={canPrepare(application) && materials.editable}
              onOpenSection={openSection}
              editsRef={documentEdits}
              renderExport={(doc) => renderLetterExport(doc)}
            />
          )}
          {current === "final" && (
            <FinalReviewSection
              application={application}
              checklist={checklist}
              materials={materials}
              missing={missingPersonal(personalRows(data.profile, overrides))}
              answerWarnings={new Set((answers.warnings || []).map((warning) => warning.field)).size}
              unsaved={unsaved}
              unsavedSections={unsavedSections}
              analysisJob={data.analysis?.job}
              onOpenSection={openSection}
              onMarkApplied={markApplied}
              now={now}
            />
          )}
          <NextSectionButton sections={sections} current={current} onOpen={openSection} />
        </div>
      </div>
    </div>
  );
}

export default PreparationPage;

import { useId, useState } from "react";
import { AlertCircle, AlertTriangle, CheckCircle2, FilePlus2, PenLine, Save, Sparkles } from "lucide-react";

import { getErrorMessage } from "../../api";
import { countsText, findDocument, formatTimestamp, isDirty, leftOutSkillsText, materialStates, outdatedText, versionSourceLabel } from "../../materials";
import Button from "../ui/Button";
import ConfirmDialog from "../ui/ConfirmDialog";
import AiConfirmDialog from "../interviewPrep/AiConfirmDialog";
import { AI_FEATURES } from "../../aiRequest";
import CopyButton from "../ui/CopyButton";
import { SkeletonBlock } from "../ui/LoadingSkeleton";
import MaterialStates from "./MaterialStates";
import PrepSection from "./PrepSection";
import VersionHistory from "./VersionHistory";

const AI_NOTE = "Uses AI credits";

// The cover letter editor. Opening it shows the saved letter (no AI
// request, never regenerated automatically). Generating is an explicit,
// confirmed action; if it fails, the text in the editor stays as it was.
// The editor's unsaved text lives in the workspace's memory (`draft`),
// never in browser storage.
function CoverLetterSection({ materials, draft, onDraftChange, editable, hasResume, onEditProfile, renderExport = () => null }) {
  const editorId = useId();
  const countsId = useId();
  const [busy, setBusy] = useState("");
  const [notice, setNotice] = useState(null);
  const [dialog, setDialog] = useState(null);
  const [writing, setWriting] = useState(false);

  const letter = findDocument(materials.documents, "cover_letter");
  const savedText = letter?.current?.content ?? "";
  const dirty = isDirty(draft, savedText);
  const text = draft ? draft.text : savedText;
  const showEditor = Boolean(letter) || writing || Boolean(draft);
  const outdated = outdatedText(letter?.current?.outdated_reasons);
  const leftOut = leftOutSkillsText(letter?.current?.mentions_left_out_skills);

  const fail = (error) => {
    const conflict = error?.code === "document_conflict";
    setNotice({
      tone: "error",
      conflict,
      text: conflict
        ? "This letter was changed in another tab or window, so your text was not saved. It is still in the editor: copy it, then load the latest saved version."
        : getErrorMessage(error),
    });
  };

  const run = async (kind, action, success) => {
    setBusy(kind);
    setNotice(null);
    try {
      await action();
      if (success) setNotice({ tone: "success", text: success });
      return true;
    } catch (error) {
      fail(error);
      return false;
    } finally {
      setBusy("");
    }
  };

  // The revision the user's edit started from (catches another tab).
  const baseRevision = () => draft?.revision ?? letter?.revision;

  const save = (newVersion) =>
    run(
      newVersion ? "new-version" : "save",
      async () => {
        if (!letter) {
          await materials.create({ doc_type: "cover_letter", content: text });
        } else {
          await materials.update(letter.id, { expected_revision: baseRevision(), content: text, new_version: newVersion });
        }
        onDraftChange(null);
        setWriting(false);
      },
      newVersion ? "Saved as a new version." : "Draft saved.",
    );

  const generate = async (consent) => {
    setDialog(null);
    let warnings = [];
    const ok = await run(
      "generate",
      async () => {
        let revision = letter?.revision;
        // Unsaved edits are saved as their own version first, so nothing is lost.
        if (letter && dirty) {
          const saved = await materials.update(letter.id, { expected_revision: baseRevision(), content: text, new_version: true });
          revision = saved.revision;
        }
        const data = await materials.generateCoverLetter(revision, consent);
        warnings = Array.isArray(data?.warnings) ? data.warnings : [];
        onDraftChange(null);
        setWriting(false);
      },
      "New AI draft ready. Review and edit it before using it; earlier versions are in the history.",
    );
    // Sentences the server removed (claims your profile does not show).
    if (ok && warnings.length) {
      setNotice({ tone: "warning", text: `New AI draft ready. ${warnings.map((warning) => warning.message).join(" ")} Review and edit it before using it.` });
    }
  };

  const setReview = (state) =>
    run("review", () => materials.update(letter.id, { expected_revision: letter.revision, review_state: state }), state === "reviewed" ? "Marked as reviewed." : "Marked as a draft again.");

  const restore = async (version) => {
    setDialog(null);
    await run("restore", () => materials.restore(letter.id, version.version, letter.revision), `Version ${version.version} restored as a new version.`);
  };

  const loadLatest = () => {
    setDialog(null);
    onDraftChange(null);
    setNotice(null);
    materials.reload();
  };

  const discard = () => {
    setDialog(null);
    onDraftChange(null);
    setWriting(false);
    setNotice(null);
  };

  if (materials.status === "loading") {
    return (
      <PrepSection id="cover-letter" title="Cover letter">
        <div role="status" aria-busy="true">
          <span className="sr-only">Loading the saved cover letter...</span>
          <SkeletonBlock height={260} radius={10} />
        </div>
      </PrepSection>
    );
  }

  if (materials.status === "error") {
    return (
      <PrepSection id="cover-letter" title="Cover letter">
        <p className="detail-notice tone-warning" role="alert">
          <AlertCircle size={16} aria-hidden="true" />
          <span>Saved documents could not be loaded: {materials.error}</span>
        </p>
        <Button variant="secondary" size="sm" onClick={materials.reload}>
          Try again
        </Button>
      </PrepSection>
    );
  }

  const generateButton = (label) => (
    <Button
      variant={letter ? "secondary" : "primary"}
      size="sm"
      icon={Sparkles}
      disabled={Boolean(busy) || !hasResume}
      onClick={() => setDialog({ type: "generate" })}
      aria-describedby={`${editorId}-ai`}
    >
      {busy === "generate" ? "Generating..." : label}
    </Button>
  );

  return (
    <PrepSection
      id="cover-letter"
      title="Cover letter"
      description={
        editable
          ? "Write or generate a draft, edit it, and save versions. Opening this section never calls the AI."
          : "The cover letter saved for this application (read-only)."
      }
      actions={letter && <CopyButton text={text} what="cover letter" variant="secondary" />}
    >
      {!showEditor && (
        <div className="prep-empty">
          <p className="prep-empty-title">{editable ? "No cover letter saved yet." : "No cover letter was saved for this application."}</p>
          {editable && (
            <>
              <p className="prep-muted">
                Generate a first draft from your saved profile, resume and this job description, or write your own. Generated drafts never invent skills; still review every line.
              </p>
              <div className="prep-actions">
                {generateButton("Generate draft")}
                <Button variant="secondary" size="sm" icon={PenLine} onClick={() => setWriting(true)}>
                  Write my own
                </Button>
              </div>
              <p className="prep-ai-note" id={`${editorId}-ai`}>
                <Sparkles size={14} aria-hidden="true" /> {AI_NOTE}: generating sends one request to the AI. Your name and contact details are not sent; they are filled in on this computer.
              </p>
              {!hasResume && (
                <p className="detail-notice tone-info">
                  <AlertCircle size={16} aria-hidden="true" />
                  <span>
                    Generating needs a resume in your profile.{" "}
                    <button type="button" className="link-button" onClick={onEditProfile}>
                      Add one on the Profile page
                    </button>
                    , or write your own letter.
                  </span>
                </p>
              )}
            </>
          )}
        </div>
      )}

      {showEditor && (
        <>
          <div className="prep-doc-status">
            {letter ? (
              <>
                <span className={`status-badge tone-${letter.review_state === "reviewed" ? "success" : "warning"}`}>
                  {letter.review_state === "reviewed" ? (dirty ? "Reviewed version saved" : "Reviewed") : "Draft - needs your review"}
                </span>
                <span className="prep-muted">
                  Version {letter.current_version} · {versionSourceLabel(letter.current)} · Last saved {formatTimestamp(letter.updated_at)}
                </span>
              </>
            ) : (
              <span className="prep-muted">Not saved yet</span>
            )}
            {dirty && (
              <span className="prep-unsaved" role="status">
                <PenLine size={14} aria-hidden="true" /> Unsaved changes
              </span>
            )}
          </div>

          <MaterialStates
            states={materialStates({
              saved: Boolean(letter),
              dirty,
              version: letter?.current_version,
              outdatedReasons: letter?.current?.outdated_reasons,
              leftOutSkills: letter?.current?.mentions_left_out_skills,
            })}
          />

          {letter?.review_state === "reviewed" && dirty && (
            <p className="detail-notice tone-info" role="note">
              <PenLine size={16} aria-hidden="true" />
              <span>Your edits are not saved and have not been reviewed. Saving them makes the letter a draft again until you mark it as reviewed; the reviewed version stays in the history.</span>
            </p>
          )}

          {letter?.current?.source === "ai" && !dirty && (
            <p className="detail-notice tone-ai">
              <Sparkles size={16} aria-hidden="true" />
              <span>AI draft: check every sentence and change anything that is not accurate or not in your voice before you use it.</span>
            </p>
          )}

          {outdated && (
            <p className="detail-notice tone-warning">
              <AlertTriangle size={16} aria-hidden="true" />
              <span>{outdated}</span>
            </p>
          )}
          {leftOut && (
            <p className="detail-notice tone-warning">
              <AlertTriangle size={16} aria-hidden="true" />
              <span>{leftOut}</span>
            </p>
          )}

          <label htmlFor={editorId} className="prep-editor-label">
            Cover letter text
          </label>
          <textarea
            id={editorId}
            className="prep-editor"
            value={text}
            readOnly={!editable}
            aria-describedby={countsId}
            rows={16}
            spellCheck
            onChange={(event) => onDraftChange({ text: event.target.value, revision: draft?.revision ?? letter?.revision ?? null })}
          />
          <p className="prep-editor-counts" id={countsId}>
            {countsText(text)}
          </p>

          {notice && (
            <div className={`app-message tone-${notice.tone}`} role={notice.tone === "error" ? "alert" : "status"}>
              {notice.tone === "success" ? <CheckCircle2 size={16} aria-hidden="true" /> : <AlertCircle size={16} aria-hidden="true" />}
              <span>{notice.text}</span>
              {notice.conflict && (
                <Button variant="secondary" size="sm" onClick={() => setDialog({ type: "load-latest" })}>
                  Load latest saved version
                </Button>
              )}
            </div>
          )}

          {editable && (
            <div className="prep-actions prep-editor-actions">
              <Button variant="primary" size="sm" icon={Save} disabled={Boolean(busy) || (!dirty && Boolean(letter)) || !text.trim()} onClick={() => save(false)}>
                {busy === "save" ? "Saving..." : "Save draft"}
              </Button>
              {letter && (
                <Button variant="secondary" size="sm" icon={FilePlus2} disabled={Boolean(busy) || !dirty || !text.trim()} onClick={() => save(true)}>
                  {busy === "new-version" ? "Saving..." : "Save as new version"}
                </Button>
              )}
              {letter && !dirty && (
                <Button variant="secondary" size="sm" icon={CheckCircle2} disabled={Boolean(busy)} onClick={() => setReview(letter.review_state === "reviewed" ? "draft" : "reviewed")}>
                  {letter.review_state === "reviewed" ? "Mark as draft" : "Mark as reviewed"}
                </Button>
              )}
              {(dirty || (writing && !letter)) && (
                <Button variant="ghost" size="sm" disabled={Boolean(busy)} onClick={() => (dirty ? setDialog({ type: "discard" }) : discard())}>
                  {letter ? "Discard changes" : "Cancel"}
                </Button>
              )}
              {!letter && <CopyButton text={text} what="cover letter" />}
              {letter && renderExport(letter, dirty ? "Save your changes first: exports use the saved version." : "")}
              <span className="prep-actions-spacer" />
              {generateButton(letter ? "Regenerate" : "Generate draft")}
            </div>
          )}
          {!editable && letter && <div className="prep-actions">{renderExport(letter, "")}</div>}
          {editable && (
            <p className="prep-ai-note" id={`${editorId}-ai`}>
              <Sparkles size={14} aria-hidden="true" /> {letter ? "Regenerate" : "Generate"} uses AI credits and asks first. Saving, copying and editing are free. Your name and contact details are filled in on this computer, not by the AI.
            </p>
          )}

          <VersionHistory
            document={letter}
            getDocument={materials.getDocument}
            editable={editable}
            restoreBlocked={dirty ? "Save or discard your changes before restoring an older version." : ""}
            onRestore={(version) => setDialog({ type: "restore", version })}
          />
        </>
      )}

      <AiConfirmDialog
        open={dialog?.type === "generate"}
        title={letter ? "Regenerate the cover letter?" : "Generate a cover letter draft?"}
        purpose={
          letter
            ? `The new draft becomes the current version; ${dirty ? "your unsaved changes are first saved as their own version, and " : ""}every earlier version stays in the history.`
            : "Writes a first draft from your saved profile and resume and this job description."
        }
        preview={{ feature: AI_FEATURES.COVER_LETTER, application_id: materials.applicationId }}
        confirmLabel={letter ? "Regenerate" : "Generate draft"}
        onConfirm={generate}
        onCancel={() => setDialog(null)}
      />
      <ConfirmDialog
        open={dialog?.type === "restore"}
        title={`Restore version ${dialog?.version?.version ?? ""}?`}
        message="Its text becomes a new current version. Nothing in the history is deleted."
        confirmLabel="Restore"
        onConfirm={() => restore(dialog.version)}
        onCancel={() => setDialog(null)}
      />
      <ConfirmDialog
        open={dialog?.type === "discard"}
        tone="danger"
        title="Discard your changes?"
        message="The editor goes back to the last saved version. Your unsaved text will be lost."
        confirmLabel="Discard changes"
        onConfirm={discard}
        onCancel={() => setDialog(null)}
      />
      <ConfirmDialog
        open={dialog?.type === "load-latest"}
        tone="danger"
        title="Load the latest saved version?"
        message="The text in the editor will be replaced. Copy it first if you want to keep it."
        confirmLabel="Load latest version"
        onConfirm={loadLatest}
        onCancel={() => setDialog(null)}
      />
    </PrepSection>
  );
}

export default CoverLetterSection;

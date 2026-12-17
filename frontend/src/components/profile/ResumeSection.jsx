import { useEffect, useRef, useState } from "react";
import { ChevronDown, FileText, RefreshCw, Trash2, UploadCloud } from "lucide-react";

import { apiRequest, getErrorMessage, isHttpStatus } from "../../api";
import { isProfileConflict, keptFieldsMessage, withVersion } from "../../profile";
import { checkResumeFile, formatBytes, formatUpdated, resumeStatus } from "../../profileWorkspace";
import Button from "../ui/Button";
import ConfirmDialog from "../ui/ConfirmDialog";
import CopyButton from "../ui/CopyButton";

const UPLOAD_STATUS = { pending: "Waiting for your review", applied: "Applied", discarded: "Discarded", replaced: "Replaced by a later upload" };

function formatDate(value) {
  if (!value) return "";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "" : date.toLocaleString(undefined, { month: "short", day: "numeric", year: "numeric", hour: "numeric", minute: "2-digit" });
}

// The resume on file and uploading a new one. Only the text extracted
// from the PDF is kept - never the file itself. A new upload never
// changes the profile until the differences are reviewed.
function ResumeSection({ profile, active, reviewPending, showText = false, onShowText, onUploaded, onChanged, onActivity, api = apiRequest }) {
  const resume = profile?.resume || { has_text: false };
  const [file, setFile] = useState(null);
  const [fileError, setFileError] = useState("");
  const [dragging, setDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [details, setDetails] = useState(null);
  const [detailsError, setDetailsError] = useState("");
  const setShowText = (value) => onShowText?.(typeof value === "function" ? value(showText) : value);
  const [removeAsk, setRemoveAsk] = useState(false);
  const [removing, setRemoving] = useState(false);
  const [removeError, setRemoveError] = useState("");
  const inputRef = useRef(null);
  const version = profile?.version;
  const uploadedAt = resume.uploaded_at;

  // Read-only: the extracted text and earlier uploads, when the section is opened.
  useEffect(() => {
    if (!active || !profile) return undefined;
    let live = true;
    api("/profile/resume")
      .then((data) => live && (setDetails(data), setDetailsError("")))
      .catch((err) => live && !isHttpStatus(err, 404) && setDetailsError(getErrorMessage(err)));
    return () => {
      live = false;
    };
  }, [active, api, profile, version, uploadedAt]);

  // A new action starts: earlier results (here and on the page) go, so a
  // stale "saved" message never sits beside a newer step or failure.
  const startAction = () => {
    setMessage("");
    setError("");
    onActivity?.();
  };

  const choose = (picked) => {
    startAction();
    if (!picked) return;
    const problem = checkResumeFile(picked);
    setFileError(problem || "");
    setFile(problem ? null : picked);
  };

  const upload = async () => {
    if (!file) return;
    try {
      setUploading(true);
      startAction();
      const formData = new FormData();
      formData.append("file", file);
      const result = await api("/upload-resume", { method: "POST", formData });
      // When a review follows, the review panel explains the next step;
      // a message here would go stale once the review is decided.
      if (!result.review_required) {
        setMessage([result.message, keptFieldsMessage(result.kept_from_previous_profile)].filter(Boolean).join(" "));
      }
      setFile(null);
      if (inputRef.current) inputRef.current.value = "";
      await onUploaded?.(result);
    } catch (err) {
      setError(`${getErrorMessage(err)} Your saved profile was not changed.`);
    } finally {
      setUploading(false);
    }
  };

  const remove = async () => {
    try {
      setRemoving(true);
      setRemoveError("");
      startAction();
      const result = await api(`${withVersion("/profile/resume/remove", version)}&confirm=true`, { method: "POST" });
      setRemoveAsk(false);
      setShowText(false);
      setMessage(result.message);
      onChanged?.(result.profile);
    } catch (err) {
      setRemoveError(isProfileConflict(err) ? `${getErrorMessage(err)} Nothing was removed - close this and try again.` : getErrorMessage(err));
      if (isProfileConflict(err)) onChanged?.();
    } finally {
      setRemoving(false);
    }
  };

  const status = resumeStatus(resume);
  const text = details?.text || "";

  return (
    <section className="profile-section-card" aria-labelledby="resume-title">
      <header className="profile-section-header">
        <div>
          <h2 id="resume-title" className="profile-section-title" tabIndex={-1}>
            Resume
          </h2>
          <p>The text of your resume is used (without contact details) for matching, drafts and interview preparation.</p>
        </div>
      </header>

      {message && <p className="profile-success" role="status">{message}</p>}
      {error && <div className="discovery-error" role="alert">{error}</div>}

      <div className="profile-resume-grid">
        <div className="profile-resume-current">
          <h3 className="profile-block-title">
            <FileText size={16} aria-hidden="true" /> Active resume
          </h3>
          {resume.has_text ? (
            <>
              <dl className="app-facts profile-resume-facts">
                <div className="app-fact">
                  <dt>File</dt>
                  <dd className="profile-break">{resume.filename || <span className="profile-muted">Name not recorded (uploaded before this was tracked)</span>}</dd>
                </div>
                <div className="app-fact">
                  <dt>Uploaded</dt>
                  <dd>{formatDate(resume.uploaded_at) || <span className="profile-muted">Not recorded</span>}</dd>
                </div>
                <div className="app-fact">
                  <dt>Size</dt>
                  <dd>{formatBytes(resume.file_size) || <span className="profile-muted">Not recorded</span>}</dd>
                </div>
                <div className="app-fact">
                  <dt>Text found</dt>
                  <dd>
                    <span className={`profile-status tone-${status.tone}`}>{status.label}</span> {resume.words} words
                  </dd>
                </div>
                <div className="app-fact">
                  <dt>Profile updated</dt>
                  <dd>{formatUpdated(profile?.updated_at) || "—"}</dd>
                </div>
              </dl>
              {status.tone === "warning" && (
                <p className="detail-notice tone-warning">Very little text was found. A scanned or image-only PDF cannot be read - export a text PDF from your editor and upload it again.</p>
              )}
              <div className="profile-edit-actions profile-resume-actions">
                <Button icon={ChevronDown} aria-expanded={showText} aria-controls="profile-resume-text" onClick={() => setShowText((open) => !open)}>
                  {showText ? "Hide extracted text" : "Preview extracted text"}
                </Button>
                <Button icon={RefreshCw} onClick={() => inputRef.current?.click()} disabled={reviewPending}>Replace</Button>
                <Button icon={Trash2} variant="ghost" className="profile-danger" onClick={() => setRemoveAsk(true)}>Remove</Button>
              </div>
              <div id="profile-resume-text" hidden={!showText} className="profile-resume-text">
                <p className="profile-field-help">
                  This is the text read from your PDF, not the original document - formatting, columns and images are not kept.
                </p>
                {detailsError ? (
                  <p className="discovery-error" role="alert">{detailsError}</p>
                ) : details ? (
                  <>
                    <CopyButton text={text} label="Copy text" what="resume text" />
                    <pre className="profile-pre" tabIndex={0} aria-label="Extracted resume text">{text}</pre>
                  </>
                ) : (
                  <p className="profile-muted">Loading the text...</p>
                )}
              </div>
            </>
          ) : (
            <p className="profile-muted">No resume text on file. Upload a PDF to fill in your profile, or fill in the sections yourself.</p>
          )}
        </div>

        <div className="profile-resume-upload">
          <h3 className="profile-block-title">
            <UploadCloud size={16} aria-hidden="true" /> {resume.has_text ? "Upload a new version" : "Upload your resume"}
          </h3>
          <div
            className={`profile-dropzone${dragging ? " is-dragging" : ""}${reviewPending ? " is-disabled" : ""}`}
            onDragOver={(event) => {
              event.preventDefault();
              if (!reviewPending) setDragging(true);
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={(event) => {
              event.preventDefault();
              setDragging(false);
              if (!reviewPending) choose(event.dataTransfer?.files?.[0]);
            }}
          >
            <UploadCloud size={28} aria-hidden="true" />
            <p>Drag a PDF here, or</p>
            <label htmlFor="resume-file" className={`btn btn-secondary btn-md${reviewPending ? " is-disabled" : ""}`}>
              Browse files
            </label>
            <input
              ref={inputRef}
              id="resume-file"
              type="file"
              accept=".pdf,application/pdf"
              className="resume-file-input"
              disabled={reviewPending}
              aria-describedby="resume-file-help"
              onChange={(event) => choose(event.target.files?.[0] || null)}
            />
            <p id="resume-file-help" className="profile-field-help">PDF only, up to 5 MB. Scanned images cannot be read.</p>
          </div>
          {fileError && <p className="profile-field-error" role="alert">{fileError}</p>}
          {file && (
            <div className="selected-resume">
              <span>Selected file</span>
              <strong className="profile-break">{file.name}</strong>
              <span className="profile-muted">{formatBytes(file.size)}</span>
            </div>
          )}
          <Button variant="primary" onClick={upload} disabled={uploading || !file || reviewPending}>
            {uploading ? "Reading resume..." : "Upload resume"}
          </Button>
          <p className="profile-field-help">
            {reviewPending
              ? "A new upload is waiting for your review - finish that first."
              : resume.has_text
                ? "Your profile does not change until you review the differences."
                : "The text fills in your profile; you can edit everything afterwards."}
          </p>
        </div>
      </div>

      <div className="profile-layers">
        <h3 className="profile-block-title">What is kept</h3>
        <dl className="profile-layer-list">
          <div>
            <dt>Original PDF</dt>
            <dd>Not stored. Keep your own copy - the app cannot give the file back.</dd>
          </div>
          <div>
            <dt>Extracted text</dt>
            <dd>The active resume's text, stored in the app's database on this computer. Shown above, used for matching and drafts with contact details removed.</dd>
          </div>
          <div>
            <dt>Profile sections</dt>
            <dd>Filled in from the text once, then yours to edit. Editing them never changes the resume text.</dd>
          </div>
          <div>
            <dt>Generated documents</dt>
            <dd>Cover letters, answers and resume reviews are saved separately per application and never rewritten automatically. After profile changes they may be marked as possibly outdated.</dd>
          </div>
        </dl>
      </div>

      {details?.uploads?.length > 0 && (
        <div className="profile-history">
          <h3 className="profile-block-title">Previous uploads</h3>
          <ul className="profile-history-list">
            {details.uploads.map((item) => (
              <li key={item.id}>
                <span className="profile-break">{item.filename || "Unnamed file"}</span>
                <span className="profile-muted">{formatDate(item.created_at)}</span>
                {item.file_size ? <span className="profile-muted">{formatBytes(item.file_size)}</span> : null}
                <span className={`profile-status tone-${item.status === "pending" ? "warning" : item.status === "applied" ? "ok" : "missing"}`}>{UPLOAD_STATUS[item.status] || item.status}</span>
              </li>
            ))}
          </ul>
          <p className="profile-field-help">Only the file name, size, date and decision are kept. The text of an upload is deleted once you apply or discard it (uploads decided before this was introduced keep it until you remove your resume).</p>
        </div>
      )}

      <ConfirmDialog
        open={removeAsk}
        title="Remove the resume text?"
        message="The extracted resume text is deleted, and so is any text kept from earlier uploads. Your profile sections, applications and saved documents stay exactly as they are. Saved analyses may be marked as possibly outdated, and AI features that need a resume (job matching, drafts, interview questions) are unavailable until you upload one again."
        confirmLabel={removing ? "Removing..." : "Remove resume text"}
        tone="danger"
        busy={removing}
        error={removeError}
        onConfirm={remove}
        onCancel={() => {
          setRemoveAsk(false);
          setRemoveError("");
        }}
      />
    </section>
  );
}

export default ResumeSection;

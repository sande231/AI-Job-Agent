import { useEffect, useState } from "react";
import { Sparkles } from "lucide-react";

import { apiRequest, getErrorMessage } from "../../api";
import { isProfileConflict } from "../../profile";
import { SUMMARY_MAX, summaryCounts } from "../../profileWorkspace";
import { registerUnsaved } from "../../unsavedChanges";
import AiConfirmDialog from "../interviewPrep/AiConfirmDialog";
import Button from "../ui/Button";
import ConflictNotice from "./ConflictNotice";
import CopyButton from "../ui/CopyButton";

// The professional summary: a plain editor (kept in memory until saved)
// and an optional AI suggestion that runs only after confirmation. The
// suggestion is shown next to the current text; nothing changes until
// the user takes it and saves.
function SummarySection({ profile, onSave, onReload, onDirty, api = apiRequest }) {
  const saved = profile?.career_goal || "";
  const [editing, setEditing] = useState(false);
  const [text, setText] = useState(saved);
  const [baseVersion, setBaseVersion] = useState(0);
  const [status, setStatus] = useState({ busy: false, error: "", message: "", conflict: false });
  const [asking, setAsking] = useState(false);
  const [ai, setAi] = useState({ busy: false, error: "", suggestion: null, warnings: [], original: "" });

  const dirty = editing && text.trim() !== saved.trim();
  const counts = summaryCounts(text);
  const tooLong = counts.characters > SUMMARY_MAX;

  useEffect(() => registerUnsaved("profile-summary", () => dirty), [dirty]);
  useEffect(() => onDirty?.("summary", dirty), [onDirty, dirty]);

  const start = () => {
    setText(saved);
    setBaseVersion(profile?.version ?? 0);
    setEditing(true);
    setStatus({ busy: false, error: "", message: "", conflict: false });
  };

  const cancel = () => {
    if (dirty && !window.confirm("Discard your unsaved changes to the professional summary?")) return;
    setEditing(false);
    setAi((current) => ({ ...current, suggestion: null, error: "" }));
  };

  const save = async () => {
    if (tooLong) return;
    setStatus({ busy: true, error: "", message: "", conflict: false });
    try {
      const result = await onSave("summary", { career_goal: text.trim() || null }, baseVersion);
      setEditing(false);
      setAi((current) => ({ ...current, suggestion: null }));
      setStatus({ busy: false, error: "", message: result?.changed_fields?.length ? "Saved." : "No changes to save.", conflict: false });
    } catch (error) {
      setStatus({ busy: false, error: getErrorMessage(error), message: "", conflict: isProfileConflict(error) });
    }
  };

  const keepEdits = async () => {
    const latest = await onReload?.({ quiet: true });
    if (!latest) return;
    setBaseVersion(latest.version ?? 0);
    const changed = (latest.career_goal || "") !== saved;
    setStatus({
      busy: false,
      error: "",
      conflict: false,
      message: changed ? "The summary was also changed elsewhere. Your text is kept here - Save to replace it." : "The latest version is loaded. Your text is kept - Save again.",
      // Shown so the newer saved text can be reviewed before replacing it.
      latest: changed ? latest.career_goal || "" : null,
    });
  };

  // Uses AI credits - only after the dialog is confirmed. The current
  // (maybe unsaved) text is sent with the profile facts, without the
  // name, contact details, location or links (the server removes them).
  const suggest = async () => {
    const original = editing ? text : saved;
    setAi({ busy: true, error: "", suggestion: null, warnings: [], original });
    try {
      const result = await api("/profile/summary/suggest", { method: "POST", body: { confirm: true, text: original || null } });
      setAi({ busy: false, error: "", suggestion: result.suggestion || "", warnings: result.warnings || [], original });
      setAsking(false);
      if (!editing) {
        setText(saved);
        setBaseVersion(profile?.version ?? 0);
        setEditing(true);
      }
    } catch (error) {
      setAi({ busy: false, error: `${getErrorMessage(error)} Your summary was not changed.`, suggestion: null, warnings: [], original });
    }
  };

  const accept = () => {
    setText(ai.suggestion);
    setAi((current) => ({ ...current, suggestion: null }));
  };

  return (
    <section className="profile-section-card" aria-labelledby="summary-title">
      <header className="profile-section-header">
        <div>
          <h2 id="summary-title" className="profile-section-title" tabIndex={-1}>
            Professional summary
            {dirty && <span className="profile-unsaved">Unsaved changes</span>}
          </h2>
          <p>A few sentences about what you study, build and want to do next. Used (without your contact details) for matching, drafts and interview preparation.</p>
        </div>
        {!editing && (
          <div className="profile-header-actions">
            <CopyButton text={saved} what="summary" />
            <Button onClick={start}>Edit</Button>
          </div>
        )}
      </header>

      {status.message && <p className="profile-inline-success" role="status">{status.message}</p>}
      {status.latest !== undefined && status.latest !== null && editing && (
        <details className="profile-latest-saved">
          <summary>Show the latest saved summary</summary>
          <p className="profile-pre-wrap">{status.latest || "(empty)"}</p>
        </details>
      )}
      {status.error && !status.conflict && (
        <div className="discovery-error" role="alert">
          {status.error}
        </div>
      )}
      {status.conflict && (
        <ConflictNotice
          what="edits"
          onKeep={keepEdits}
          onReload={() => {
            setEditing(false);
            setStatus({ busy: false, error: "", message: "", conflict: false });
            onReload?.();
          }}
        />
      )}

      {!editing ? (
        saved ? (
          <p className="profile-summary-text">{saved}</p>
        ) : (
          <div className="profile-empty">
            <p>No summary yet.</p>
            <Button variant="primary" onClick={start}>Write a summary</Button>
          </div>
        )
      ) : (
        <div className="profile-edit-form">
          <label htmlFor="profile-summary-text" className="profile-editor-label">Your summary</label>
          <textarea
            id="profile-summary-text"
            className={`profile-input profile-summary-input${tooLong ? " has-error" : ""}`}
            rows={6}
            value={text}
            aria-describedby="profile-summary-help profile-summary-counts"
            aria-invalid={tooLong}
            onChange={(event) => setText(event.target.value)}
          />
          <div className="profile-editor-meta">
            <p id="profile-summary-help" className="profile-field-help">
              2-4 sentences work well: what you study or do, what you build, what you are looking for. Only include what is true.
            </p>
            <p id="profile-summary-counts" className={`profile-counts${tooLong ? " tone-text-error" : ""}`} aria-live="polite">
              {counts.words} words · {counts.characters} / {SUMMARY_MAX} characters
            </p>
          </div>

          {ai.suggestion !== null && (
            <div className="profile-ai-compare" aria-label="AI suggestion">
              <div className="profile-ai-column">
                <h3>Your text</h3>
                <p className="profile-summary-text">{ai.original || <span className="profile-muted">(empty)</span>}</p>
              </div>
              <div className="profile-ai-column is-suggestion">
                <h3>
                  <Sparkles size={14} aria-hidden="true" /> AI suggestion
                </h3>
                <p className="profile-summary-text">{ai.suggestion}</p>
                {ai.warnings.map((warning) => (
                  <p key={warning.kind} className="detail-notice tone-warning">{warning.message}</p>
                ))}
                <p className="profile-field-help">Check every word. Sentences claiming things your resume and profile do not show are removed (listed above), but this check cannot catch everything - only keep what is true.</p>
                <div className="profile-edit-actions">
                  <Button size="sm" onClick={() => setAi((current) => ({ ...current, suggestion: null }))}>Dismiss</Button>
                  <Button size="sm" onClick={() => { setText(ai.suggestion); setAi((current) => ({ ...current, suggestion: null })); }}>Edit it first</Button>
                  <Button size="sm" variant="primary" onClick={accept}>Use this text</Button>
                </div>
                <p className="profile-field-help">Using or editing it only changes the box above. Your summary is saved when you press Save.</p>
              </div>
            </div>
          )}

          <div className="profile-edit-actions">
            <Button variant="ghost" icon={Sparkles} className="profile-ai-button" onClick={() => setAsking(true)} disabled={ai.busy || status.busy}>
              Suggest with AI
            </Button>
            <CopyButton text={text} what="summary" />
            <span className="prep-actions-spacer" />
            <Button onClick={cancel} disabled={status.busy}>Cancel</Button>
            <Button variant="primary" onClick={save} disabled={status.busy || !dirty || tooLong}>
              {status.busy ? "Saving..." : "Save"}
            </Button>
          </div>
        </div>
      )}

      {!editing && (
        <p className="profile-field-help">
          <Button variant="ghost" size="sm" icon={Sparkles} className="profile-ai-button" onClick={() => setAsking(true)} disabled={ai.busy}>
            Suggest with AI
          </Button>{" "}
          Optional - asks first, uses AI credits.
        </p>
      )}

      <AiConfirmDialog
        open={asking}
        title="Suggest a professional summary?"
        purpose="The AI writes a suggestion from your own profile. Your summary is not changed - you decide whether to use it."
        sent={["Your current summary text (also if not saved yet)", "Headline, education, skills, experience, projects, certifications and languages", "Your resume text with contact details removed"]}
        notSent={["Name, email, phone, location and links", "Job preferences", "Answers to private questions (visa, salary, demographics)"]}
        result="The suggestion only uses facts from your profile. Claims it cannot support are replaced with placeholders."
        confirmLabel={ai.busy ? "Asking the AI..." : "Suggest summary"}
        busy={ai.busy}
        error={ai.error}
        onConfirm={suggest}
        onCancel={() => setAsking(false)}
      />
    </section>
  );
}

export default SummarySection;

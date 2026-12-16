import { useEffect, useRef, useState } from "react";
import { countLabel } from "../text";

import { apiRequest, getErrorMessage } from "../api";
import {
  DRAFT_FIELDS,
  PERSONAL_FIELDS,
  SENSITIVE_FIELDS,
  UNREADABLE_ANSWERS_MESSAGE,
  applyAiAnswers,
  charCount,
  clearDraftState,
  copyText,
  createPanelState,
  editField,
  fieldStatus,
  hasDrafts,
  hasUnsavedWork,
  installUnloadWarning,
  isReadableAnswers,
  loadDraftState,
  loadProfileForPanel,
  needsConfirmBeforeGenerate,
  requestAiDrafts,
  revertField,
  saveDraftState,
  sensitiveStatus,
  summarize,
  warningsFor,
  withProfile,
} from "../formAssistance";

installUnloadWarning();

const DRAFT_LABELS = Object.fromEntries(
  DRAFT_FIELDS.map(({ key, label }) => [key, label])
);

function Badge({ status }) {
  return (
    <span className={`fa-badge ${status.tone}`}>
      {status.label}
    </span>
  );
}

function CopyButton({ text, disabled }) {
  const [feedback, setFeedback] = useState("");
  const timer = useRef(null);

  useEffect(() => () => clearTimeout(timer.current), []);

  const handleCopy = async () => {
    const result = await copyText(text);

    setFeedback(result.message);
    clearTimeout(timer.current);
    timer.current = setTimeout(() => setFeedback(""), 2000);
  };

  return (
    <button
      type="button"
      className="fa-copy-button"
      onClick={handleCopy}
      disabled={disabled || !String(text ?? "").trim()}
      aria-live="polite"
    >
      {feedback || "Copy"}
    </button>
  );
}

function FormAssistancePanel({
  application,
  onClose,
  onMarkPreparing,
  markingPreparing = false,
  // Injected in tests; the real app uses apiRequest.
  api = apiRequest,
}) {
  const applicationId = application.id;

  const [state, setState] = useState(
    () => loadDraftState(applicationId) || createPanelState(null)
  );
  const [profileStatus, setProfileStatus] = useState("loading");
  const [profileError, setProfileError] = useState("");
  const [generating, setGenerating] = useState(false);
  const [generateError, setGenerateError] = useState("");

  // Keep the work when the panel closes or another application opens.
  useEffect(() => {
    saveDraftState(applicationId, state);
  }, [applicationId, state]);

  // Opening the panel only reads the saved profile (free, no AI call).
  // Values the user typed are never overwritten.
  useEffect(() => {
    let cancelled = false;

    loadProfileForPanel(api)
      .then((profile) => {
        if (cancelled) {
          return;
        }

        setState((current) => withProfile(current, profile));
        setProfileStatus(profile ? "loaded" : "missing");
      })
      .catch((error) => {
        if (!cancelled) {
          setProfileError(getErrorMessage(error));
          setProfileStatus("error");
        }
      });

    return () => {
      cancelled = true;
    };
  }, [api]);

  // If the panel closes while drafts are generating, the (paid)
  // result is still kept for this application.
  const mounted = useRef(true);

  useEffect(() => {
    mounted.current = true;

    return () => {
      mounted.current = false;
    };
  }, []);

  const handleGenerate = async () => {
    if (
      needsConfirmBeforeGenerate(state) &&
      !window.confirm(
        "Replace the current AI drafts, including your edits to " +
          "them? Your personal details and your own answers to the " +
          "sensitive questions are kept."
      )
    ) {
      return;
    }

    try {
      setGenerating(true);
      setGenerateError("");

      const result = await requestAiDrafts(api, applicationId);
      const answers = result?.answers;

      if (!isReadableAnswers(answers)) {
        throw new Error(UNREADABLE_ANSWERS_MESSAGE);
      }

      if (mounted.current) {
        setState((current) => applyAiAnswers(current, answers));
      } else {
        const saved = loadDraftState(applicationId);

        if (saved) {
          saveDraftState(applicationId, applyAiAnswers(saved, answers));
        }
      }
    } catch (error) {
      if (mounted.current) {
        setGenerateError(
          error?.message === UNREADABLE_ANSWERS_MESSAGE
            ? UNREADABLE_ANSWERS_MESSAGE
            : getErrorMessage(error)
        );
      }
    } finally {
      if (mounted.current) {
        setGenerating(false);
      }
    }
  };

  const handleClearAll = () => {
    if (
      hasUnsavedWork(state) &&
      !window.confirm(
        "Clear all drafts, edits and your own answers for this " +
          "application? This cannot be undone."
      )
    ) {
      return;
    }

    clearDraftState(applicationId);
    setState((current) => {
      const fresh = createPanelState(null);
      const profile = {};

      for (const { key } of PERSONAL_FIELDS) {
        profile[key] = current.personal[key].original;
      }

      return withProfile(fresh, profile);
    });
  };

  const update = (section, key) => (event) =>
    setState((current) =>
      editField(current, section, key, event.target.value)
    );

  const revert = (section, key) => () =>
    setState((current) => revertField(current, section, key));

  const counts = summarize(state);

  return (
    <section
      className="form-assistance-panel"
      aria-label={`Prepare application for ${application.title}`}
    >
      <header className="fa-header">
        <div>
          <h3>Prepare Application</h3>
          <p>
            {application.title} · {application.company}
          </p>
        </div>

        <button
          type="button"
          className="secondary-button"
          onClick={onClose}
        >
          Close
        </button>
      </header>

      <div className="fa-safety-note" role="note">
        <strong>Nothing is submitted from here.</strong> Review every
        answer, then copy it into the employer&apos;s form yourself.
        Your work stays in this browser tab while it is open.
      </div>

      <div className="fa-toolbar">
        <div className="fa-legend" aria-label="What the labels mean">
          <Badge status={{ tone: "resume", label: "From your profile" }} />
          <Badge status={{ tone: "ai", label: "AI draft - review" }} />
          <Badge status={{ tone: "user", label: "Edited / your answer" }} />
          <Badge status={{ tone: "required", label: "Your input required" }} />
          <Badge status={{ tone: "missing", label: "Missing" }} />
        </div>

        {application.status === "Saved" && onMarkPreparing && (
          <button
            type="button"
            className="secondary-button"
            onClick={onMarkPreparing}
            disabled={markingPreparing}
          >
            {markingPreparing ? "Updating..." : "Set status to Preparing"}
          </button>
        )}
      </div>

      <p className="fa-summary">
        {countLabel(counts.personalMissing, "personal detail")} missing ·{" "}
        {countLabel(counts.draftsToReview, "AI draft")} to review ·{" "}
        {countLabel(counts.sensitiveOpen, "question")} only you can answer
      </p>

      {state.warnings.length > 0 && (
        <div className="fa-warnings" role="alert">
          <strong>
            Check these drafts - they mention a sensitive topic:
          </strong>

          <ul>
            {state.warnings.map((warning, index) => (
              <li key={`${warning.field}-${index}`}>
                <em>{DRAFT_LABELS[warning.field] || warning.field}:</em>{" "}
                {warning.message}
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* A. Personal information (from the saved profile) */}
      <div className="fa-section">
        <div className="fa-section-header">
          <h4>A. Personal Information</h4>
          <p>From your profile. Edit here if a form needs something different, or change it for good on the Profile page.</p>
        </div>

        {profileStatus === "loading" && (
          <p className="fa-empty">Loading your profile...</p>
        )}

        {profileStatus === "missing" && (
          <p className="fa-empty">
            No resume uploaded yet - add one on the Profile page, or type
            the details below.
          </p>
        )}

        {profileStatus === "error" && (
          <div className="discovery-error">
            Could not load your profile: {profileError}
          </div>
        )}

        <div className="fa-personal-grid">
          {PERSONAL_FIELDS.map(({ key, label }) => {
            const field = state.personal[key];
            const id = `fa-${applicationId}-personal-${key}`;

            return (
              <div className="fa-field" key={key}>
                <div className="fa-field-header">
                  <label htmlFor={id}>{label}</label>
                  <Badge status={fieldStatus(field)} />
                </div>

                <input
                  id={id}
                  className="fa-input"
                  value={field.value}
                  onChange={update("personal", key)}
                  placeholder="Not in your profile - type it if needed"
                />

                <div className="fa-field-actions">
                  {field.value !== field.original && (
                    <button
                      type="button"
                      className="fa-link-button"
                      onClick={revert("personal", key)}
                    >
                      Undo edit
                    </button>
                  )}
                  <CopyButton text={field.value} />
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* B. AI-assisted answers (only after an explicit click) */}
      <div className="fa-section">
        <div className="fa-section-header">
          <h4>B. AI-Assisted Answers</h4>
          <p>
            Drafts based only on your resume, confirmed profile and this job. They never
            include sensitive answers. Edit them before use.
          </p>
        </div>

        <div className="fa-generate">
          <button
            type="button"
            className="generate-materials-button"
            onClick={handleGenerate}
            disabled={generating}
          >
            {generating
              ? "Generating drafts..."
              : hasDrafts(state)
                ? "Regenerate AI Drafts"
                : "Generate AI Drafts"}
          </button>

          <span className="fa-cost-note">
            Uses one OpenAI request. Only runs when you click.
          </span>
        </div>

        {generateError && (
          <div className="discovery-error" role="alert">
            {generateError}
          </div>
        )}

        {!hasDrafts(state) && !generating ? (
          <p className="fa-empty">
            No drafts yet. Click &quot;Generate AI Drafts&quot; when you are
            ready.
          </p>
        ) : (
          <div className="fa-draft-list">
            {DRAFT_FIELDS.map(({ key, label, kind }) => {
              const field = state.drafts[key];
              const fieldWarnings = warningsFor(state, key);
              const id = `fa-${applicationId}-draft-${key}`;

              return (
                <div
                  className={`fa-field${fieldWarnings.length ? " has-warning" : ""}`}
                  key={key}
                >
                  <div className="fa-field-header">
                    <label htmlFor={id}>{label}</label>
                    <Badge status={fieldStatus(field, fieldWarnings)} />
                  </div>

                  {fieldWarnings.map((warning, index) => (
                    <p className="fa-inline-warning" key={index}>
                      {warning.message}
                    </p>
                  ))}

                  <textarea
                    id={id}
                    className="fa-textarea"
                    rows={kind === "list" ? 4 : 5}
                    value={field.value}
                    onChange={update("drafts", key)}
                    readOnly={generating}
                    aria-busy={generating}
                    placeholder={
                      field.original
                        ? ""
                        : "The AI left this empty - write your own or leave it out."
                    }
                  />

                  <div className="fa-field-actions">
                    <span className="fa-char-count">
                      {charCount(field.value)} characters
                      {kind === "list" ? " · one item per line" : ""}
                    </span>

                    {field.value !== field.original && (
                      <button
                        type="button"
                        className="fa-link-button"
                        onClick={revert("drafts", key)}
                      >
                        Undo edits
                      </button>
                    )}

                    <CopyButton text={field.value} />
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* C. Questions only the user can answer */}
      <div className="fa-section fa-sensitive">
        <div className="fa-section-header">
          <h4>C. Your Answers Required</h4>
          <p>
            The app never answers these or guesses them from your resume,
            name, education or profile. What you type stays in this
            browser tab - it is not saved on the server and never sent to
            the AI.
          </p>
        </div>

        <div className="fa-draft-list">
          {SENSITIVE_FIELDS.map(({ key, label, help, notesOnly }) => {
            const value = state.sensitive[key];
            const id = `fa-${applicationId}-sensitive-${key}`;

            return (
              <div className="fa-field" key={key}>
                <div className="fa-field-header">
                  <label htmlFor={id}>
                    {label}
                    {notesOnly ? " (your notes)" : ""}
                  </label>
                  <Badge status={sensitiveStatus(value)} />
                </div>

                <p className="fa-help">{help}</p>

                <textarea
                  id={id}
                  className="fa-textarea"
                  rows={2}
                  value={value}
                  onChange={update("sensitive", key)}
                  placeholder={
                    notesOnly
                      ? "Optional private notes - not an answer or agreement"
                      : "Type your own answer"
                  }
                  autoComplete="off"
                />

                <div className="fa-field-actions">
                  <span className="fa-char-count">
                    {charCount(value)} characters
                  </span>

                  {!notesOnly && <CopyButton text={value} />}
                </div>
              </div>
            );
          })}
        </div>
      </div>

      <footer className="fa-footer">
        <button
          type="button"
          className="fa-link-button danger"
          onClick={handleClearAll}
        >
          Clear all
        </button>

        <button
          type="button"
          className="secondary-button"
          onClick={onClose}
        >
          Close (keeps your work)
        </button>
      </footer>
    </section>
  );
}

export default FormAssistancePanel;

import { useId, useState } from "react";
import { ExternalLink, Layers, Undo2 } from "lucide-react";

import { apiRequest, getErrorMessage } from "../../api";
import { DONE_TEXT, SOURCE_TYPE_NOTE, confirmation, safeLink, sourceFacts, sourcesText } from "../../duplicates";
import { countLabel } from "../../text";
import { freshnessOf, sourceFreshnessLine } from "../../freshness";
import { payText } from "../../requirements";
import { SALARY_CONFLICT_TEXT } from "../../salary";
import Button from "../ui/Button";
import ConfirmDialog from "../ui/ConfirmDialog";

// Phase 4B: the sources of one saved job and the postings that may be
// the same job. Every decision asks first, says what happened and can be
// undone. Links are opened by the person only (never fetched by the app).
// shownBadge: false for a possible duplicate - it belongs to another job, so
// "Shown for this job" would mislead.
function SourceItem({ entry, children, shownBadge = true, freshness = null, pay = [] }) {
  const link = safeLink(entry.job_url);
  // Phase 4C: this source's own dates and availability, and the salary it states.
  const dates = sourceFreshnessLine(freshnessOf({ freshness }));
  return (
    <li className="dup-source">
      <div className="dup-source-head">
        <span className="dup-source-name">{entry.source || "Unknown source"}</span>
        {shownBadge && entry.representative && <span className="dup-badge">Shown for this job</span>}
        {entry.application && <span className="dup-badge is-application">In Applications ({entry.application.status})</span>}
      </div>
      {entry.title && <p className="dup-source-title">{entry.title}</p>}
      <p className="dup-source-facts">{sourceFacts(entry, { posted: !dates }).join(" · ")}</p>
      {dates && <p className="dup-source-dates">{dates}</p>}
      {pay.length > 0 && (
        <p className="dup-source-pay">
          <span className="sr-only">Salary stated by this source: </span>
          {pay.join("; ")}
        </p>
      )}
      {SOURCE_TYPE_NOTE[entry.source_type] && entry.source_type === "Sample data" && (
        <p className="dup-source-why">{SOURCE_TYPE_NOTE[entry.source_type]}</p>
      )}
      {Array.isArray(entry.why) && entry.why.length > 0 && (
        <p className="dup-source-why">
          <span className="sr-only">Why: </span>
          {entry.why.join(" ")}
        </p>
      )}
      <div className="dup-source-actions">
        {link && (
          <a className="link-button" href={link} target="_blank" rel="noopener noreferrer">
            Open posting <ExternalLink size={13} aria-hidden="true" />
            <span className="sr-only"> (opens the source's site in a new tab)</span>
          </a>
        )}
        {children}
      </div>
    </li>
  );
}

// "done" (the last decision's message and its undoable action) comes from
// the page when it is given: the details are reloaded after a decision, and
// the message with its Undo grouping must survive that reload.
function DuplicateSources({ jobId, duplicates, onChanged, done: doneFromPage, sourceFreshness = null, salary = null }) {
  const [open, setOpen] = useState(false);
  const [pending, setPending] = useState(null); // { kind, body, title }
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [ownDone, setOwnDone] = useState(null); // { text, actionId }
  const done = doneFromPage === undefined ? ownDone : doneFromPage;
  const listId = useId();

  const finish = (opportunityId, value) => {
    if (doneFromPage === undefined) setOwnDone(value);
    onChanged?.(opportunityId, value);
  };

  if (!duplicates || typeof duplicates !== "object") {
    return null;
  }

  const sources = Array.isArray(duplicates.sources_detail) ? duplicates.sources_detail : [];
  const possible = Array.isArray(duplicates.possible) ? duplicates.possible : [];
  const representative = sources.find((entry) => entry.representative);
  const inApplications = duplicates.application_in_opportunity;

  if (sources.length < 2 && possible.length === 0 && !done) {
    return null;
  }

  const ask = (kind, body, title = "") => {
    setError("");
    setPending({ kind, body, title });
  };

  const run = async () => {
    if (!pending) return;
    setBusy(true);
    setError("");
    try {
      const result = await apiRequest(`/duplicates/${pending.kind}`, { method: "POST", body: pending.body });
      setPending(null);
      finish(result?.duplicates?.opportunity_id ?? jobId, { text: DONE_TEXT[pending.kind], actionId: result?.action_id ?? null });
    } catch (failure) {
      setError(getErrorMessage(failure));
    } finally {
      setBusy(false);
    }
  };

  const undo = async () => {
    if (!done?.actionId) return;
    setBusy(true);
    try {
      const result = await apiRequest(`/duplicates/actions/${done.actionId}/undo`, { method: "POST" });
      finish(result?.duplicates?.opportunity_id ?? jobId, { text: "Undone.", actionId: null });
    } catch (failure) {
      finish(jobId, { text: getErrorMessage(failure), actionId: done.actionId });
    } finally {
      setBusy(false);
    }
  };

  const ask_text = pending ? confirmation(pending.kind, { sources: sources.length, title: pending.title }) : null;
  // Phase 4C: each source's salary as it states it; a difference is named, never resolved.
  const statements = Array.isArray(salary?.opportunity?.statements) ? salary.opportunity.statements : [];
  const payOf = (id) =>
    statements
      .filter((statement) => statement?.job_id === id)
      .map((statement) => `${payText(statement)}${statement.origin === "description" ? " (in the posting text)" : ""}`)
      .filter(Boolean);
  const conflictText = sources.length > 1 ? SALARY_CONFLICT_TEXT[salary?.opportunity?.conflict] || "" : "";
  const freshnessFor = (id) => (sourceFreshness && typeof sourceFreshness === "object" ? sourceFreshness[String(id)] : null);

  return (
    <div className="dup-sources">
      {sources.length > 1 && (
        <>
          <p className="dup-summary">
            <Layers size={16} aria-hidden="true" />
            <span>
              {sourcesText(sources.length)}.
              {representative && ` Details and match shown from ${representative.source || "one source"}.`}
              {duplicates.grouped_by_you && " You grouped these postings."}
            </span>
            <button type="button" className="link-button" aria-expanded={open} aria-controls={listId} onClick={() => setOpen((v) => !v)}>
              {open ? "Hide sources" : "View all sources"}
            </button>
          </p>
          {conflictText && <p className="dup-note dup-salary-note">{conflictText}</p>}
          {inApplications && (
            <p className="dup-note">
              This job is in Applications (application #{inApplications.id}, {inApplications.status}) - one application for all of its
              sources.
            </p>
          )}
          {open && (
            <ul id={listId} className="dup-source-list" aria-label="Sources of this job">
              {sources.map((entry) => (
                <SourceItem key={entry.id} entry={entry} freshness={freshnessFor(entry.id)} pay={payOf(entry.id)}>
                  {!entry.representative && (
                    <Button size="sm" variant="ghost" onClick={() => ask("representative", { job_id: entry.id })} disabled={busy}>
                      Show this posting
                    </Button>
                  )}
                  <Button size="sm" variant="ghost" onClick={() => ask("separate", { job_id: entry.id })} disabled={busy}>
                    Separate posting
                  </Button>
                </SourceItem>
              ))}
            </ul>
          )}
        </>
      )}

      {possible.length > 0 && (
        <div className="dup-possible">
          <p className="dup-possible-title">Possible duplicates: {countLabel(possible.length, "saved posting")} may be the same job.</p>
          <ul className="dup-source-list" aria-label="Possible duplicates">
            {possible.map((entry) => (
              <SourceItem key={entry.id} entry={entry} shownBadge={false}>
                <Button size="sm" variant="secondary" onClick={() => ask("group", { job_ids: [jobId, entry.id] }, entry.title)} disabled={busy}>
                  Group as one job
                </Button>
                <Button size="sm" variant="ghost" onClick={() => ask("different", { job_ids: [jobId, entry.id] })} disabled={busy}>
                  These are different jobs
                </Button>
              </SourceItem>
            ))}
          </ul>
        </div>
      )}

      {done && (
        <p className="detail-notice tone-success dup-done" role="status">
          {done.text}
          {done.actionId && (
            <Button size="sm" variant="ghost" icon={Undo2} onClick={undo} disabled={busy}>
              Undo grouping
            </Button>
          )}
        </p>
      )}

      <ConfirmDialog
        open={Boolean(pending)}
        title={ask_text?.title}
        message={ask_text?.message}
        confirmLabel={ask_text?.confirm}
        busy={busy}
        error={error}
        onConfirm={run}
        onCancel={() => {
          setPending(null);
          setError("");
        }}
      />
    </div>
  );
}

export { SourceItem }; // for tests
export default DuplicateSources;

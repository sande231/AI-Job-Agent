import { useEffect, useRef, useState } from "react";
import { Undo2, X } from "lucide-react";

import { apiRequest, getErrorMessage } from "../../api";
import { DONE_TEXT, confirmation, safeLink, sourceFacts } from "../../duplicates";
import { useDialogFocus } from "../../useDialogFocus";
import { SLOW_TEXT, useSlow } from "../../useSlow";
import Button from "../ui/Button";
import ConfirmDialog from "../ui/ConfirmDialog";

// Phase 4B: postings that may be the same job, decided by the person.
// Read with GET /duplicates/review; nothing is grouped until confirmed.
function ReviewItem({ item, index, busy, onAsk }) {
  const ids = item.jobs.map((job) => job.id);
  const [chosen, setChosen] = useState(ids);
  const toggle = (id) => setChosen((current) => (current.includes(id) ? current.filter((x) => x !== id) : [...current, id]));

  return (
    <li className="dup-review-item">
      <fieldset>
        <legend className="dup-review-legend">Possible duplicate {index + 1}</legend>
        <ul className="dup-review-jobs">
          {item.jobs.map((job, position) => {
            const link = safeLink(job.job_url);
            const id = `dup-review-${index}-${job.id}`;
            return (
              <li key={job.id} className="dup-review-job">
                <input id={id} type="checkbox" checked={chosen.includes(job.id)} onChange={() => toggle(job.id)} />
                <label htmlFor={id}>
                  <span className="dup-source-title">{job.title || "Untitled position"}</span>
                  <span className="dup-source-facts">
                    {[job.company, job.source, ...sourceFacts(job)].filter(Boolean).join(" · ")}
                    {item.sources[position] > 1 ? ` · ${item.sources[position]} sources` : ""}
                  </span>
                </label>
                {link && (
                  <a className="link-button" href={link} target="_blank" rel="noopener noreferrer">
                    Open<span className="sr-only"> {job.title || "posting"} on the source's site (new tab)</span>
                  </a>
                )}
              </li>
            );
          })}
        </ul>
        {item.why?.length > 0 && <p className="dup-source-why">Why: {item.why.join(" ")}</p>}
        <div className="dup-source-actions">
          <Button size="sm" variant="secondary" disabled={busy || chosen.length < 2} onClick={() => onAsk("group", chosen)}>
            Group selected jobs
          </Button>
          <Button size="sm" variant="ghost" disabled={busy || chosen.length < 2} onClick={() => onAsk("different", chosen)}>
            These are different jobs
          </Button>
        </div>
      </fieldset>
    </li>
  );
}

function DuplicateReviewDrawer({ open, onClose, onChanged }) {
  const panelRef = useRef(null);
  useDialogFocus(open, panelRef, onClose);
  const [state, setState] = useState({ status: "loading", items: [], total: 0, error: "" });
  const [pending, setPending] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [done, setDone] = useState(null);
  const [version, setVersion] = useState(0);

  useEffect(() => {
    if (!open) return undefined;
    let active = true;
    apiRequest("/duplicates/review")
      .then((result) => {
        if (active) {
          const review = result?.review || {};
          setState({ status: "ready", items: Array.isArray(review.items) ? review.items : [], total: review.total || 0, error: "" });
        }
      })
      .catch((failure) => {
        if (active) setState({ status: "error", items: [], total: 0, error: getErrorMessage(failure) });
      });
    return () => {
      active = false;
    };
  }, [open, version]);

  const slow = useSlow(state.status === "loading");
  // Phase 4D.1: reading the list again after a failed load. It only reads;
  // a grouping or "different jobs" decision is never sent again.
  const retry = () => {
    setState({ status: "loading", items: [], total: 0, error: "" });
    setVersion((v) => v + 1);
  };

  if (!open) return null;

  const run = async () => {
    setBusy(true);
    setError("");
    try {
      const result = await apiRequest(`/duplicates/${pending.kind}`, { method: "POST", body: { job_ids: pending.ids } });
      setDone({ text: DONE_TEXT[pending.kind], actionId: result?.action_id ?? null });
      setPending(null);
      setVersion((v) => v + 1);
      onChanged?.();
    } catch (failure) {
      setError(getErrorMessage(failure));
    } finally {
      setBusy(false);
    }
  };

  const undo = async () => {
    setBusy(true);
    try {
      await apiRequest(`/duplicates/actions/${done.actionId}/undo`, { method: "POST" });
      setDone({ text: "Undone.", actionId: null });
      setVersion((v) => v + 1);
      onChanged?.();
    } catch (failure) {
      setDone({ text: getErrorMessage(failure), actionId: null });
    } finally {
      setBusy(false);
    }
  };

  const ask = pending ? confirmation(pending.kind) : null;

  return (
    <div className="filter-drawer-root">
      <div className="filter-drawer-backdrop" onClick={busy ? undefined : onClose} aria-hidden="true" />
      <div
        ref={panelRef}
        className="filter-drawer dup-review-drawer"
        role="dialog"
        aria-modal="true"
        aria-labelledby="dup-review-title"
        tabIndex={-1}
      >
        <div className="filter-drawer-header">
          <h2 id="dup-review-title">Review possible duplicates</h2>
          <Button variant="ghost" size="sm" iconOnly icon={X} onClick={onClose} data-autofocus>
            Close review
          </Button>
        </div>
        <div className="filter-drawer-body">
          <p className="detail-muted">
            These saved postings have some details in common, but not enough to be sure they are one job. You decide: grouping
            shows them as one job with all sources; nothing is deleted, and every decision can be undone. Decided on this server -
            no AI.
          </p>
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
          {state.status === "loading" && <p className="detail-muted" role="status">Loading...</p>}
          {state.status === "loading" && slow && <p className="detail-muted drawer-slow">{SLOW_TEXT}</p>}
          {state.status === "error" && (
            <div className="detail-notice tone-error" role="alert">
              <p>Could not load the postings to review: {state.error}</p>
              <Button size="sm" variant="secondary" onClick={retry}>
                Try again
              </Button>
            </div>
          )}
          {state.status === "ready" && state.items.length === 0 && <p className="detail-muted">Nothing to review.</p>}
          {state.status === "ready" && state.items.length > 0 && (
            <ul className="dup-review-list" aria-label="Possible duplicates">
              {state.items.map((item, index) => (
                <ReviewItem
                  key={item.jobs.map((job) => job.id).join("-")}
                  item={item}
                  index={index}
                  busy={busy}
                  onAsk={(kind, ids) => {
                    setError("");
                    setPending({ kind, ids });
                  }}
                />
              ))}
            </ul>
          )}
          {state.total > state.items.length && (
            <p className="detail-muted">Showing the first {state.items.length} of {state.total}.</p>
          )}
        </div>
      </div>
      <ConfirmDialog
        open={Boolean(pending)}
        title={ask?.title}
        message={ask?.message}
        confirmLabel={ask?.confirm}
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

export default DuplicateReviewDrawer;

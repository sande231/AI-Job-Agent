import { useEffect, useRef, useState } from "react";
import { Eye, EyeOff, X } from "lucide-react";

import { apiRequest, getErrorMessage } from "../../api";
import {
  NOT_RECORDED,
  SEARCH_ROWS,
  SECTIONS,
  amount,
  factAt,
  failureText,
  hideEffectText,
  sourceSummary,
  sourceTypeText,
  when,
} from "../../sources";
import { useDialogFocus } from "../../useDialogFocus";
import { SLOW_TEXT, useSlow } from "../../useSlow";
import Button from "../ui/Button";
import ConfirmDialog from "../ui/ConfirmDialog";
import Disclosure from "../ui/Disclosure";

// Phase 4D: the postings behind one count, read when asked for (titles,
// companies and what was found - links are described, never offered).
function Evidence({ sourceKey, fact }) {
  const [state, setState] = useState({ status: "idle", items: [], total: 0, error: "" });

  const load = () => {
    setState({ status: "loading", items: [], total: 0, error: "" });
    apiRequest(`/sources/${encodeURIComponent(sourceKey)}/evidence?fact=${encodeURIComponent(fact)}`)
      .then((result) =>
        setState({ status: "ready", items: Array.isArray(result?.items) ? result.items : [], total: result?.total || 0, error: "" }),
      )
      .catch((failure) => setState({ status: "error", items: [], total: 0, error: getErrorMessage(failure) }));
  };

  if (state.status === "idle") {
    return (
      <button type="button" className="link-button source-evidence-toggle" onClick={load}>
        Show postings
      </button>
    );
  }
  if (state.status === "loading") return <p className="detail-muted" role="status">Loading...</p>;
  if (state.status === "error") {
    return (
      <p className="detail-notice tone-error" role="alert">
        {state.error}{" "}
        <button type="button" className="link-button" onClick={load}>
          Try again
        </button>
      </p>
    );
  }
  return (
    <div className="source-evidence">
      <ul className="source-evidence-list">
        {state.items.map((item) => (
          <li key={item.job_id}>
            <span className="source-evidence-title">{item.title || "Untitled position"}</span>
            {item.company && <span className="source-evidence-company"> · {item.company}</span>}
            {item.detail && <span className="source-evidence-detail">{item.detail}</span>}
          </li>
        ))}
      </ul>
      {state.total > state.items.length && (
        <p className="detail-muted">
          Showing {state.items.length} of {state.total}.
        </p>
      )}
      <button type="button" className="link-button" onClick={() => setState({ status: "idle", items: [], total: 0, error: "" })}>
        Hide postings
      </button>
    </div>
  );
}

function FactRows({ source, rows, withEvidence = true, availability = null, availabilityNote = "" }) {
  return (
    <dl className="source-facts">
      {/* Phase 4D.1: links are never visited, so their availability is "Not checked" (never "none broken"). */}
      {availability && (
        <div className="source-fact source-fact-availability">
          <dt>Link availability</dt>
          <dd>
            <span className="source-fact-value">{availability}</span>
            {availabilityNote && <span className="source-fact-why">{availabilityNote}</span>}
          </dd>
        </div>
      )}
      {rows.map(([label, path, unit, evidence, explanation]) => {
        const value = factAt(source, path);
        return (
          <div key={path} className="source-fact">
            <dt>{label}</dt>
            <dd>
              <span className="source-fact-value">{amount(value, unit[0], unit[1])}</span>
              {explanation && <span className="source-fact-why">{explanation}</span>}
              {withEvidence && evidence && value > 0 && <Evidence sourceKey={source.key} fact={evidence} />}
            </dd>
          </div>
        );
      })}
    </dl>
  );
}

function SearchFacts({ source }) {
  if (source.sample) {
    return <p className="detail-muted">Sample data is never searched: it is built into this app for trying it out.</p>;
  }
  const searches = source.searches;
  if (!searches) return <p className="detail-muted">{NOT_RECORDED}</p>;
  const rows = SEARCH_ROWS.map(([label, path, unit, explanation]) => [label, path, unit, null, explanation]);
  return (
    <>
      <dl className="source-facts">
        <div className="source-fact">
          <dt>Last successful search</dt>
          <dd>
            <span className="source-fact-value">{when(searches.last_successful_search)}</span>
          </dd>
        </div>
        <div className="source-fact">
          <dt>Last failed or partly completed run</dt>
          <dd>
            <span className="source-fact-value">{failureText(searches.last_failure)}</span>
          </dd>
        </div>
        <div className="source-fact">
          <dt>Last time a posting was seen in a search</dt>
          <dd>
            <span className="source-fact-value">{when(searches.last_observed_posting)}</span>
          </dd>
        </div>
      </dl>
      <FactRows source={source} rows={rows} withEvidence={false} />
    </>
  );
}

function SourceCard({ source, busy, onAsk }) {
  const headingId = `source-${source.key}-name`;
  return (
    <li className={`source-card${source.hidden ? " is-hidden" : ""}`} aria-labelledby={headingId}>
      <div className="source-card-head">
        <div className="source-card-title">
          <h3 id={headingId}>{source.name}</h3>
          <p className="source-card-type">
            {sourceTypeText(source)}
            {source.hidden && <span className="source-hidden-pill">Hidden</span>}
          </p>
          <p className="source-card-summary">{sourceSummary(source)}</p>
        </div>
        <Button
          size="sm"
          variant={source.hidden ? "secondary" : "ghost"}
          icon={source.hidden ? Eye : EyeOff}
          disabled={busy}
          onClick={() => onAsk(source)}
        >
          {source.hidden ? "Show again" : "Hide from my lists"}
          <span className="sr-only"> ({source.name})</span>
        </Button>
      </div>
      {SECTIONS.map((section) => (
        <Disclosure key={section.id} title={section.title} headingLevel={4} className="source-section">
          <FactRows source={source} rows={section.rows} availability={section.availability}
            availabilityNote={section.availability ? section.note : ""} />
          {section.note && !section.availability && <p className="detail-muted source-section-note">{section.note}</p>}
        </Disclosure>
      ))}
      <Disclosure title="Searches" headingLevel={4} className="source-section">
        <SearchFacts source={source} />
      </Disclosure>
    </li>
  );
}

// Phase 4D: Manage sources. Reads GET /sources (local records only -
// opening it never contacts a job source, visits a link or calls the AI).
// Hiding a source changes only what Discover Jobs, the Dashboard and trends
// show; nothing is deleted, Applications are not affected, and Find & Save
// still searches it.
function ManageSourcesDrawer({ open, onClose, onChanged }) {
  const panelRef = useRef(null);
  useDialogFocus(open, panelRef, onClose);
  const [state, setState] = useState({ status: "loading", data: null, error: "" });
  const [version, setVersion] = useState(0);
  const [pending, setPending] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [done, setDone] = useState("");
  const slow = useSlow(state.status === "loading");

  useEffect(() => {
    if (!open) return undefined;
    let active = true;
    apiRequest("/sources")
      .then((data) => {
        if (active) setState({ status: "ready", data, error: "" });
      })
      .catch((failure) => {
        if (active) setState({ status: "error", data: null, error: getErrorMessage(failure) });
      });
    return () => {
      active = false;
    };
  }, [open, version]);

  if (!open) return null;

  const change = async (path, message) => {
    setBusy(true);
    setError("");
    try {
      await apiRequest(path, { method: "POST" });
      setPending(null);
      setDone(message);
      setVersion((v) => v + 1);
      onChanged?.();
    } catch (failure) {
      setError(getErrorMessage(failure));
    } finally {
      setBusy(false);
    }
  };

  const confirmChange = () => {
    const key = encodeURIComponent(pending.key);
    if (pending.hidden) change(`/sources/${key}/restore`, `${pending.name} is shown again.`);
    else change(`/sources/${key}/hide`, `${pending.name} is hidden. Nothing was deleted.`);
  };

  const sources = state.data?.sources || [];
  const hiddenCount = sources.filter((source) => source.hidden).length;

  return (
    <div className="filter-drawer-root">
      <div className="filter-drawer-backdrop" onClick={busy ? undefined : onClose} aria-hidden="true" />
      <div
        ref={panelRef}
        className="filter-drawer sources-drawer"
        role="dialog"
        aria-modal="true"
        aria-labelledby="sources-title"
        tabIndex={-1}
      >
        <div className="filter-drawer-header">
          <h2 id="sources-title">Manage sources</h2>
          <Button variant="ghost" size="sm" iconOnly icon={X} onClick={onClose} data-autofocus>
            Close sources
          </Button>
        </div>
        <div className="filter-drawer-body">
          <p className="detail-muted">
            Facts about where your saved jobs come from, counted from what this app saved and recorded. Counts, not scores:
            nothing here rates a source or an employer. Read on this server - no job source is contacted and no link is visited.
          </p>
          {done && (
            <p className="detail-notice tone-success" role="status">
              {done}
            </p>
          )}
          {state.status === "loading" && (
            <p className="detail-muted" role="status">
              Loading sources...
            </p>
          )}
          {state.status === "loading" && slow && <p className="detail-muted drawer-slow">{SLOW_TEXT}</p>}
          {state.status === "error" && (
            <div className="detail-notice tone-error" role="alert">
              <p>Could not load your sources: {state.error}</p>
              <Button
                size="sm"
                variant="secondary"
                onClick={() => {
                  // Phase 4D.1: reads again only; a hide or restore is never sent again.
                  setState({ status: "loading", data: null, error: "" });
                  setVersion((v) => v + 1);
                }}
              >
                Try again
              </Button>
            </div>
          )}
          {state.status === "ready" && sources.length === 0 && (
            <p className="detail-muted">
              No sources yet. A source appears here once Find &amp; Save saves a job from it, or once you add a job yourself.
            </p>
          )}
          {state.status === "ready" && state.data?.all_hidden && (
            <div className="detail-notice tone-info sources-all-hidden" role="note">
              <p>Every source is hidden, so Discover Jobs shows no saved jobs. Your jobs and applications are all kept.</p>
              <Button size="sm" variant="secondary" icon={Eye} disabled={busy} onClick={() => change("/sources/restore-all", "Every source is shown again.")}>
                Show all sources
              </Button>
            </div>
          )}
          {state.status === "ready" && sources.length > 0 && (
            <>
              {hiddenCount > 0 && !state.data.all_hidden && (
                <p className="detail-muted">
                  {amount(hiddenCount, "source is", "sources are")} hidden.{" "}
                  <button type="button" className="link-button" disabled={busy} onClick={() => change("/sources/restore-all", "Every source is shown again.")}>
                    Show all sources
                  </button>
                </p>
              )}
              <ul className="source-list" aria-label="Job sources">
                {sources.map((source) => (
                  <SourceCard
                    key={source.key}
                    source={source}
                    busy={busy}
                    onAsk={(chosen) => {
                      setError("");
                      setDone("");
                      setPending(chosen);
                    }}
                  />
                ))}
              </ul>
            </>
          )}
        </div>
      </div>
      <ConfirmDialog
        open={Boolean(pending)}
        title={pending ? (pending.hidden ? `Show ${pending.name} again?` : `Hide ${pending.name}?`) : ""}
        message={
          pending
            ? pending.hidden
              ? `Its saved postings will be shown again in Discover Jobs, on the Dashboard and in job trends.`
              : hideEffectText(pending)
            : ""
        }
        confirmLabel={pending?.hidden ? "Show again" : "Hide source"}
        busy={busy}
        error={error}
        onConfirm={confirmChange}
        onCancel={() => {
          setPending(null);
          setError("");
        }}
      />
    </div>
  );
}

export default ManageSourcesDrawer;

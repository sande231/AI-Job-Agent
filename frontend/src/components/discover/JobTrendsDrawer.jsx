import { useEffect, useRef, useState } from "react";
import { AlertTriangle, BarChart3, X } from "lucide-react";

import { apiRequest, getErrorMessage } from "../../api";
import { useDialogFocus } from "../../useDialogFocus";
import { SLOW_TEXT, useSlow } from "../../useSlow";
import Button from "../ui/Button";

// Phase 3F local trends: what a chosen set of saved postings asks for,
// counted on this server (POST /job-trends - read-only, no AI, no cost).
// A drawer from the Discover summary, not a new page.
//
// The counts describe these postings only - never "the job market" - and
// a small set says so before any number. Phase 3G: each skill says how
// many postings require it outright and how many accept it as one of
// several options - never "often required" for a skill one posting names.

const ROW_GROUPS = [
  ["required_skills", "Required skills"],
  ["preferred_skills", "Preferred skills"],
  ["experience", "Experience asked for"],
  ["education", "Education asked for"],
  ["employment_types", "Employment type"],
  ["work_arrangements", "Work arrangement"],
  ["career_areas", "Career areas"],
];

// Phase 3G.1: skills as one compact table - how many postings ask, whether
// outright or as an option, and what your profile shows.
const EVIDENCE_TEXT = { verified: "Verified", listed: "Listed only", none: "No evidence" };

function SkillTable({ rows, preferred = false }) {
  return (
    <div className="trend-table-wrap">
      <table className="trend-table">
        <thead>
          <tr>
            <th scope="col">Skill</th>
            <th scope="col">Postings</th>
            <th scope="col">Your evidence</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.name}>
              <th scope="row">{row.name}</th>
              <td>
                {row.text}
                {!preferred && row.as_option > 0 && (
                  <span className="trend-option">
                    {row.mandatory > 0 ? ` (${row.as_option} as an option)` : " (only as an option)"}
                  </span>
                )}
              </td>
              <td>
                <span className={`trend-evidence is-${row.evidence}`}>{EVIDENCE_TEXT[row.evidence]}</span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Rows({ rows }) {
  return (
    <ul className="trend-rows">
      {rows.map((row) => (
        <li key={row.name}>
          <span className="trend-name">{row.name}</span>
          <span className="trend-count">{row.text}</span>
          <span className="trend-bar" aria-hidden="true">
            <span style={{ width: `${row.of ? Math.round((row.count / row.of) * 100) : 0}%` }} />
          </span>
          {row.note && <span className="trend-note">{row.note}</span>}
        </li>
      ))}
    </ul>
  );
}

export function TrendsContent({ trends }) {
  if (!trends) return null;
  const toReview = Array.isArray(trends.skills_to_review) ? trends.skills_to_review : [];
  // Rows with your evidence (Phase 3G.1 server) are shown as the table; the
  // separate "not yet shown" list is then redundant.
  const tabled = (key) => Array.isArray(trends[key]) && trends[key].length > 0 && trends[key].every((row) => EVIDENCE_TEXT[row.evidence]);
  const asTable = tabled("required_skills");

  return (
    <div className="trends-content">
      {trends.warning && (
        <p className="detail-notice tone-warning">
          <AlertTriangle size={16} aria-hidden="true" />
          {trends.warning}
        </p>
      )}
      {trends.postings > 0 && (
        <>
          {trends.headline && <p className="trend-headline">{trends.headline}</p>}
          <p className="detail-muted">
            {trends.note}
            {!trends.scope_text &&
              trends.reposts_merged > 0 &&
              ` ${trends.reposts_merged} repeated ${trends.reposts_merged === 1 ? "posting was" : "postings were"} merged.`}
          </p>
          {/* Phase 3G: why this count can differ from the visible lists. */}
          {trends.scope_text && <p className="detail-muted trend-scope">{trends.scope_text}</p>}
          {toReview.length > 0 && !asTable && (
            <section className="trend-group" aria-label="Skills to review">
              <h3 className="lm-subtitle">Asked for in these postings, not yet shown in your profile</h3>
              <ul className="lm-lines">
                {toReview.map((row) => (
                  <li key={row.name}>
                    <strong>{row.name}</strong>: {row.text}.
                  </li>
                ))}
              </ul>
              <p className="lm-footnote">No evidence in your profile does not mean you lack a skill.</p>
            </section>
          )}
          {ROW_GROUPS.map(([key, title]) =>
            Array.isArray(trends[key]) && trends[key].length > 0 ? (
              <section key={key} className="trend-group" aria-label={title}>
                <h3 className="lm-subtitle">{title}</h3>
                {tabled(key) ? <SkillTable rows={trends[key]} preferred={key === "preferred_skills"} /> : <Rows rows={trends[key]} />}
                {key === "required_skills" && asTable && (
                  <p className="lm-footnote">
                    Verified: a project, role or course shows it. Listed only: it is in your skills list without an example. No evidence in
                    your profile does not mean you lack a skill.
                  </p>
                )}
              </section>
            ) : null,
          )}
          {trends.postings_without_skills > 0 && (
            <p className="lm-footnote">
              {trends.postings_without_skills} of {trends.postings} postings name no skills this app recognises.
            </p>
          )}
        </>
      )}
      <p className="lm-footnote">Counted on this server from saved postings - no AI, nothing sent anywhere.</p>
    </div>
  );
}

function JobTrendsDrawer({ open, onClose, currentIds, currentLabel, careerAreas = [] }) {
  const panelRef = useRef(null);
  useDialogFocus(open, panelRef, onClose);
  const [scope, setScope] = useState("current");
  const [area, setArea] = useState("");
  // The answer for one request; loading while it is for another one.
  const [result, setResult] = useState({ key: "", error: "", trends: null });
  // Phase 4D.1: a failed count can be asked for again by the person (never automatically).
  const [attempt, setAttempt] = useState(0);
  const idsKey = (currentIds || []).join(",");
  const ready = scope !== "career_area" || Boolean(area);
  const requestKey = ready ? JSON.stringify([scope, scope === "current" ? idsKey : "", scope === "career_area" ? area : ""]) : "";

  useEffect(() => {
    if (!open || !requestKey) return undefined;
    let active = true;
    const [kind, ids, chosen] = JSON.parse(requestKey);
    const body = { scope: kind };
    if (kind === "current") body.ids = ids ? ids.split(",").map(Number) : [];
    if (kind === "career_area") body.career_area = chosen;
    apiRequest("/job-trends", { method: "POST", body })
      .then((data) => active && setResult({ key: requestKey, error: "", trends: data?.trends || null }))
      .catch((error) => active && setResult({ key: requestKey, error: getErrorMessage(error), trends: null }));
    return () => {
      active = false;
    };
  }, [open, requestKey, attempt]);

  const current = result.key === requestKey ? result : null;
  const state = {
    loading: Boolean(requestKey) && !current,
    error: current?.error || "",
    trends: current?.trends || null,
  };
  const slow = useSlow(state.loading);
  const retry = () => {
    setResult({ key: "", error: "", trends: null });
    setAttempt((value) => value + 1);
  };

  if (!open) return null;

  return (
    <div className="filter-drawer-root">
      <div className="filter-drawer-backdrop" onClick={onClose} aria-hidden="true" />
      <div
        ref={panelRef}
        className="filter-drawer trends-drawer"
        role="dialog"
        aria-modal="true"
        aria-labelledby="job-trends-title"
        tabIndex={-1}
      >
        <div className="filter-drawer-header">
          <h2 id="job-trends-title">
            <BarChart3 size={18} aria-hidden="true" /> What these postings ask for
          </h2>
          <Button variant="ghost" size="sm" iconOnly icon={X} onClick={onClose} data-autofocus>
            Close trends
          </Button>
        </div>
        <div className="filter-drawer-body">
          <div className="filter-group">
            <label htmlFor="trends-scope">Postings to count</label>
            <select id="trends-scope" value={scope} onChange={(event) => setScope(event.target.value)}>
              <option value="current">{currentLabel || "The current list"}</option>
              <option value="discovered">All saved Discover postings</option>
              <option value="applications">Postings saved to Applications</option>
              {careerAreas.length > 0 && <option value="career_area">One career area</option>}
            </select>
          </div>
          {scope === "career_area" && (
            <div className="filter-group">
              <label htmlFor="trends-area">Career area</label>
              <select id="trends-area" value={area} onChange={(event) => setArea(event.target.value)}>
                <option value="">Choose...</option>
                {careerAreas.map((entry) => (
                  <option key={entry} value={entry}>
                    {entry}
                  </option>
                ))}
              </select>
            </div>
          )}
          <div aria-live="polite" aria-busy={state.loading}>
            {state.loading && <p className="detail-muted">Counting...</p>}
            {state.loading && slow && <p className="detail-muted drawer-slow">{SLOW_TEXT}</p>}
            {state.error && (
              <div className="detail-notice tone-error" role="alert">
                <p>Could not count these postings: {state.error}</p>
                <Button size="sm" variant="secondary" onClick={retry}>
                  Try again
                </Button>
              </div>
            )}
            {!state.loading && !state.error && <TrendsContent trends={state.trends} />}
          </div>
        </div>
      </div>
    </div>
  );
}

export default JobTrendsDrawer;

import { useEffect, useState } from "react";
import { AlertTriangle, History, Info, Loader2, ShieldCheck, Sparkles, Trash2 } from "lucide-react";

import { apiRequest } from "../../api";
import { INSIGHT_CONSENT, insightErrorText, insightSections, outdatedText, rejectedSummary } from "../../careerInsights";
import { formatDate } from "../../discovery";
import Button from "../ui/Button";
import ConfirmDialog from "../ui/ConfirmDialog";

// The saved insight: each section's advice from the AI, next to the facts
// this app assembled itself from your information ("From your profile").
export function InsightContent({ content }) {
  const sections = insightSections(content);
  const rejected = rejectedSummary(content);

  return (
    <div className="ci-content">
      {sections.map((section) => (
        <section key={section.key} className="ci-section" aria-label={section.title}>
          <h4 className="lm-subtitle">{section.title}</h4>
          {section.overview && <p className="ci-overview">{section.overview}</p>}
          {section.postingFacts && (
            <p className="ci-reqs">
              <span className="ci-facts-label">From the posting:</span> {section.postingFacts}
            </p>
          )}
          {section.items.length > 0 && (
            <ul className="ci-items">
              {section.items.map((item) => (
                <li key={item.key}>
                  {item.evidence.length > 0 && (
                    <p className="ci-facts ci-evidence">
                      <ShieldCheck size={13} aria-hidden="true" />
                      <span>
                        <span className="ci-facts-label">Checked against your profile:</span> {item.evidence.join("; ")}
                      </span>
                    </p>
                  )}
                  {item.advice && (
                    <p className="ci-advice">
                      {/* Phase 3G.1: verified facts, posting requirements, AI suggestions and learning opportunities kept apart. */}
                      {/* Phase 3G.2: required and optional lines look different; no "learning" tag on generic steps. */}
                      {item.kind.tag && <span className={`ci-need is-${item.kind.tone}`}>{item.kind.tag}</span>}
                      <span className="ci-kind">{item.kind.text}</span>{" "}
                      {item.advice}
                    </p>
                  )}
                  {item.evidence.length === 0 && item.facts.length > 0 && (
                    <p className="ci-facts">
                      <ShieldCheck size={13} aria-hidden="true" />
                      <span>
                        <span className="ci-facts-label">From your profile:</span> {item.facts.join("; ")}
                      </span>
                    </p>
                  )}
                  {item.requirements.length > 0 && (
                    <p className="ci-reqs">
                      <span className="ci-facts-label">{section.key === "preferred_to_review" ? "Posting (preferred, optional):" : "Posting requirement:"}</span>{" "}
                      {item.requirements.join(", ")}
                    </p>
                  )}
                </li>
              ))}
            </ul>
          )}
        </section>
      ))}
      {rejected.count > 0 && (
        <div className="detail-notice tone-warning ci-rejected">
          <AlertTriangle size={16} aria-hidden="true" />
          <div>
            <p>{rejected.text} They are not shown as fact.</p>
            <details>
              <summary>Why they were left out</summary>
              <ul>
                {rejected.reasons.map((row) => (
                  <li key={row.reason}>
                    {row.reason}
                    {row.count > 1 ? ` (${row.count})` : ""}
                  </li>
                ))}
              </ul>
            </details>
          </div>
        </div>
      )}
    </div>
  );
}

export function ConsentLists({ request, changed = false }) {
  return (
    <div className="iq-ai-confirm">
      {changed && (
        <p className="detail-notice tone-warning" role="alert">
          <AlertTriangle size={16} aria-hidden="true" />
          {INSIGHT_CONSENT.changed}
        </p>
      )}
      <p className="iq-ai-cost">
        <Sparkles size={14} aria-hidden="true" /> {INSIGHT_CONSENT.cost}
      </p>
      <div className="iq-ai-lists">
        <div>
          <h3>Sent to the AI</h3>
          <ul>
            {(request?.sent || []).map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
        </div>
        <div>
          <h3>Never sent</h3>
          <ul>
            {(request?.never_sent || []).map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
        </div>
      </div>
      <p className="ci-consent-line">{INSIGHT_CONSENT.saved}</p>
      <p className="ci-consent-line">{INSIGHT_CONSENT.checked}</p>
    </div>
  );
}

// "Optional AI career insights" for one saved job (Phase 3F). Opening it
// reads the saved state (free). The AI is asked only after the person
// confirms; one request; a current insight is reused at no cost; a
// regeneration asks again. Failures save nothing and keep any earlier
// insight. initialView: for tests and screenshots (skips the first read).
function CareerInsights({ jobId, initialView = null }) {
  const [view, setView] = useState(initialView);
  const [loadError, setLoadError] = useState("");
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState("");
  const [confirming, setConfirming] = useState(null); // "new" | "regenerate" | "delete"
  const [consentChanged, setConsentChanged] = useState(false);

  useEffect(() => {
    if (initialView || jobId === null || jobId === undefined) return undefined;
    let cancelled = false;
    apiRequest(`/discovered-jobs/${jobId}/career-insights`)
      .then((data) => !cancelled && setView(data))
      .catch((error) => !cancelled && setLoadError(insightErrorText(error)));
    return () => {
      cancelled = true;
    };
  }, [jobId, initialView]);

  // One request, only from the dialog. The dialog's consent key tells the
  // server exactly what was shown; if that changed, nothing is sent and the
  // dialog opens again with the new description (Phase 3G).
  const request = async (force) => {
    const kind = confirming;
    setConfirming(null);
    setConsentChanged(false);
    setBusy(true);
    setFailure("");
    try {
      const key = encodeURIComponent(view?.request?.consent_key || "");
      const data = await apiRequest(`/discovered-jobs/${jobId}/career-insights?confirm=true&consent=${key}${force ? "&force=true" : ""}`, {
        method: "POST",
      });
      setView(data);
    } catch (error) {
      const fresh = error?.code === "consent_outdated" && error?.details?.[0]?.request;
      if (fresh) {
        setView((current) => (current ? { ...current, request: fresh } : current));
        setConsentChanged(true);
        setConfirming(kind);
      } else {
        setFailure(insightErrorText(error));
      }
    } finally {
      setBusy(false);
    }
  };

  const remove = async () => {
    setConfirming(null);
    try {
      await apiRequest(`/discovered-jobs/${jobId}/career-insights`, { method: "DELETE" });
      setView((current) => (current ? { ...current, insight: null, state: current.ai_configured ? "none" : "unavailable" } : current));
    } catch (error) {
      setFailure(insightErrorText(error));
    }
  };

  if (loadError) {
    return (
      <p className="detail-notice tone-warning" role="alert">
        <AlertTriangle size={16} aria-hidden="true" />
        Could not read saved AI career insights: {loadError}
      </p>
    );
  }

  if (!view) {
    return <p className="detail-muted">Checking for saved AI career insights...</p>;
  }

  const insight = view.insight;
  const pending = busy || view.state === "pending";
  const outdated = insight && !insight.current;
  const canAsk = view.ai_configured && view.can_request && !pending;

  return (
    <div className="career-insights">
      <p className="detail-muted ci-intro">
        Optional. Written by an AI model only when you ask, from a short summary of your matching information - the comparison above does
        not need it and is never changed by it.
      </p>

      {view.state === "unavailable" && !insight && (
        <p className="detail-notice tone-neutral">
          <Info size={16} aria-hidden="true" />
          AI is not set up on this server, so AI career insights are unavailable. Everything else on this page works without it.
        </p>
      )}
      {view.profile_empty && (
        <p className="detail-notice tone-neutral">
          <Info size={16} aria-hidden="true" />
          Add your resume or profile first: the insights are about your information.
        </p>
      )}

      {pending && (
        <p className="detail-notice tone-info" role="status">
          <Loader2 size={16} aria-hidden="true" className="spin" />
          Preparing AI career insights... One request; this can take a little while.
        </p>
      )}
      {failure && (
        <p className="detail-notice tone-error" role="alert">
          <AlertTriangle size={16} aria-hidden="true" />
          <span>
            <strong>AI career insights failed.</strong> {failure}
            {insight ? " Your earlier insights were kept." : ""}
          </span>
        </p>
      )}

      {insight && (
        <>
          {outdated && (
            <p className="detail-notice tone-warning">
              <History size={16} aria-hidden="true" />
              {outdatedText(insight.outdated_reasons)}
            </p>
          )}
          <InsightContent content={insight.content} />
          <p className="detail-muted ci-meta">
            Generated {insight.created_at ? formatDate(insight.created_at) : "earlier"}
            {insight.model ? ` by ${insight.model}` : ""}. AI text can be wrong: check it before relying on it.
          </p>
        </>
      )}

      {!pending && (
        <div className="reanalyze-row ci-actions">
          {/* The credit warning sits right next to the button that spends (Phase 3G). */}
          <span className="ci-action">
            {!insight && (
              <Button variant="secondary" icon={Sparkles} onClick={() => setConfirming("new")} disabled={!canAsk}>
                Get AI career insights
              </Button>
            )}
            {insight && (
              <Button variant="secondary" icon={Sparkles} onClick={() => setConfirming("regenerate")} disabled={!canAsk}>
                {outdated ? "Get updated insights" : "Regenerate"}
              </Button>
            )}
            {view.ai_configured && (
              <span className="credit-note">
                <span className="credit-badge">Uses AI credits</span>
                One request, only after you confirm.
              </span>
            )}
          </span>
          {insight && (
            <span className="ci-action">
              <Button variant="ghost" icon={Trash2} onClick={() => setConfirming("delete")}>
                Remove
              </Button>
              <span className="credit-note">Free - no AI request.</span>
            </span>
          )}
        </div>
      )}

      <ConfirmDialog
        open={confirming === "new" || confirming === "regenerate"}
        title={confirming === "regenerate" ? "Replace these AI career insights?" : "Get AI career insights for this job?"}
        message={
          confirming === "regenerate"
            ? "A new request replaces the saved insights only if the new answer passes the checks."
            : "Optional. The comparison on this page does not need it."
        }
        confirmLabel={confirming === "regenerate" ? "Send one new request" : "Send one request"}
        onConfirm={() => request(confirming === "regenerate")}
        onCancel={() => {
          setConfirming(null);
          setConsentChanged(false);
        }}
      >
        <ConsentLists request={view.request} changed={consentChanged} />
      </ConfirmDialog>
      <ConfirmDialog
        open={confirming === "delete"}
        tone="danger"
        title="Remove the saved AI career insights?"
        message="Free: no AI request. Only this job's saved insights are removed; nothing else changes."
        confirmLabel="Remove"
        onConfirm={remove}
        onCancel={() => setConfirming(null)}
      />
    </div>
  );
}

export default CareerInsights;

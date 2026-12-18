import { useState } from "react";
import {
  AlertTriangle,
  ArrowLeft,
  BriefcaseBusiness,
  CalendarDays,
  Clock,
  DollarSign,
  Globe,
  Info,
  ListChecks,
  MapPin,
  Quote,
  RefreshCw,
  SkipForward,
  Sparkles,
  Target,
} from "lucide-react";

import { analysisCaption, analysisNotice, checkNotes, eligibilityTopic } from "../../analysis";
import { formatDate, formatSalary, isSavedTab, matchCategory, postingAge, stateCategory, toListJob } from "../../discovery";
import { AI_ANALYSIS_NOT_SENT, AI_ANALYSIS_SENT, localMatchOf } from "../../localMatch";
import Button from "../ui/Button";
import ConfirmDialog from "../ui/ConfirmDialog";
import { SkeletonBlock } from "../ui/LoadingSkeleton";
import StatusBadge from "../ui/StatusBadge";
import { postingRequirements, requirementsSummary } from "../../requirements";
import { PHONE_QUERY, useMediaQuery } from "../../useMediaQuery";
import AIInsights from "./AIInsights";
import CompanyMark from "./CompanyMark";
import Section from "./DetailSection";
import JobActions from "./JobActions";
import JobDescription from "./JobDescription";
import LocalMatch from "./LocalMatch";
import MatchScoreRing from "./MatchScoreRing";
import PostingRequirements from "./PostingRequirements";
import PreferenceMatch from "./PreferenceMatch";
import ScoreBreakdown from "./ScoreBreakdown";
import SkillsAnalysis from "./SkillsAnalysis";

const NOTICE_TONE = {
  outdated: "warning",
  "score-only": "info",
  none: "info",
  "unknown-age": "neutral",
  insufficient: "neutral",
  unverified: "warning",
};

// The reason under its title, without repeating the title
// ("Job already discovered - its description changed" -> "Its description changed").
function skipDetail(item) {
  if (!item.reason) {
    return "No reason was given.";
  }

  if (item.reasonKind !== "duplicate") {
    return item.reason;
  }

  const rest = item.reason.replace(/^job already discovered\s*(?:-\s*)?/i, "");
  return rest ? rest.charAt(0).toUpperCase() + rest.slice(1) : "";
}

function reanalyzeLabel(kind) {
  if (kind === "score-only" || kind === "none") return "Get AI analysis";
  if (kind === "outdated" || kind === "unverified") return "Reanalyze";
  return "Reanalyze Job";
}

function Meta({ icon: Icon, children }) {
  return (
    <li>
      <Icon size={15} aria-hidden="true" />
      {children}
    </li>
  );
}

const SKIP_TITLES = {
  duplicate: "Already discovered",
  preferences: "Skipped: does not fit your preferences",
  "no-description": "Skipped: no description to analyze",
  "ai-failed": "Skipped: AI analysis failed",
  "low-score": "Skipped: match score below the review threshold",
  other: "Skipped",
};

export function JobDetailsSkeleton() {
  return (
    <div className="jd" role="status" aria-busy="true">
      <span className="sr-only">Loading job details...</span>
      <div className="jd-header">
        <SkeletonBlock width={56} height={56} radius={12} />
        <div className="skeleton-stack" style={{ flex: 1 }}>
          <SkeletonBlock width="60%" height={22} />
          <SkeletonBlock width="40%" height={14} />
        </div>
      </div>
      <SkeletonBlock height={140} radius={12} />
      <SkeletonBlock height={220} radius={12} />
    </div>
  );
}

// The selected job: header, AI match, breakdown, skills, insights,
// preference fit and description. Used by Discover Jobs (right panel /
// mobile view) and by the job details page (from Dashboard and
// Applications). It only displays data and calls the handlers it is
// given - opening a job never starts an AI request.
function JobDetailsPanel({
  job,
  tab = "recommended",
  loadError = "",
  reanalyze = null,
  save = null,
  canSave = false,
  onViewApplication,
  onBack,
  backLabel = "Back to results",
  onEditPreferences,
  onOpenSaved,
}) {
  const item = toListJob(job, tab);
  // Phones: the longer analysis sections can be folded away.
  const phone = useMediaQuery(PHONE_QUERY);
  const fitText = item.conflicts.length ? `${item.conflicts.length} ${item.conflicts.length === 1 ? "conflict" : "conflicts"}` : "";
  const isSaved = isSavedTab(tab) && item.id !== null;
  const notice = isSaved ? analysisNotice(job) : null;
  const notes = isSaved ? checkNotes(job) : [];
  const caption = isSaved ? analysisCaption(job) : "";
  const category = isSaved ? stateCategory(item.state, item.score) : matchCategory(item.score);
  // Nothing to send to the AI: reanalysis would be refused (no AI call).
  const canReanalyze = item.state !== "insufficient_information";
  const complete = item.analysis === "complete";
  const salary = formatSalary(item.salary);
  const age = postingAge(item.postedAt);
  // Only in a single job's details response (GET /discovered-jobs/{id}).
  const requirements = postingRequirements(job?.requirements);
  // Phase 3E: the local match (no AI). The AI analysis is optional and
  // shown apart from it, never mixed into it.
  const match = localMatchOf(job);
  const [confirming, setConfirming] = useState(false);
  const runAnalysis = () => {
    setConfirming(false);
    reanalyze?.run();
  };

  return (
    <article className="jd" aria-label={`${item.title || "Untitled position"} details`}>
      {onBack && (
        <button type="button" className="jd-back" onClick={onBack}>
          <ArrowLeft size={16} aria-hidden="true" />
          {backLabel}
        </button>
      )}

      {/* A. Header */}
      <header className="jd-header">
        <CompanyMark company={item.company} size="lg" />
        <div className="jd-heading">
          <h2 className="jd-title">{item.title || "Untitled position"}</h2>
          <p className="jd-company">{item.company || "Company not provided"}</p>
          <ul className="jd-meta">
            <Meta icon={MapPin}>{item.location || "Location not provided"}</Meta>
            {item.extraArrangements.length > 0 && <Meta icon={Globe}>{item.extraArrangements.join(" / ")}</Meta>}
            {item.employment && <Meta icon={BriefcaseBusiness}>{item.employment}</Meta>}
            {salary && <Meta icon={DollarSign}>{salary} (stated by employer)</Meta>}
            {item.postedAt && (
              <Meta icon={CalendarDays}>
                Posted {formatDate(item.postedAt)}
                {age ? ` · ${age}` : ""}
              </Meta>
            )}
            {job?.source && <Meta icon={Info}>Source: {job.source}</Meta>}
          </ul>
          {item.status && <StatusBadge status={item.status} className="jd-status" />}
        </div>
      </header>

      {/* Wide screens: actions under the header. Phones: the same actions
          in a bar that stays at the bottom while scrolling (below). */}
      <div className="jd-actions-top">
        <JobActions jobUrl={job?.job_url} save={save} canSave={canSave} onViewApplication={onViewApplication} />
      </div>

      {save?.error && (
        <p className="detail-notice tone-error" role="alert">
          <AlertTriangle size={16} aria-hidden="true" />
          {save.error}
        </p>
      )}
      {save?.result && (
        <p className="detail-notice tone-success" role="status">
          {save.result.already
            ? save.result.message || "This job is already in Applications."
            : 'Saved to Applications as "Saved". Use "Mark as Applied" there after you apply on the employer\'s site.'}
        </p>
      )}
      {loadError && (
        <p className="detail-notice tone-warning" role="alert">
          <AlertTriangle size={16} aria-hidden="true" />
          Could not load the latest saved analysis: {loadError}
        </p>
      )}

      {tab === "live" && (
        <p className="detail-notice tone-info">
          <Info size={16} aria-hidden="true" />
          Live preview only - this job is not saved. “Find &amp; Save Jobs” saves new jobs and compares them with your
          profile on this server (no AI).
        </p>
      )}

      {tab === "skipped" && (
        <div className="detail-notice tone-neutral skip-reason-card">
          <SkipForward size={16} aria-hidden="true" />
          <div>
            <strong>{SKIP_TITLES[item.reasonKind] || SKIP_TITLES.other}</strong>
            {skipDetail(item) && <p>{skipDetail(item)}</p>}
            {item.reasonKind === "duplicate" && item.id !== null && onOpenSaved && (
              <Button size="sm" variant="secondary" onClick={() => onOpenSaved(item.id)}>
                Open saved analysis
              </Button>
            )}
          </div>
        </div>
      )}

      {/* How this job matches your profile (Phase 3E, local, no AI) */}
      {match && (
        <Section title="How this job matches your profile" icon={Target} collapsible={phone}>
          <LocalMatch job={job} onOpenProfile={onEditPreferences} />
        </Section>
      )}

      {/* B. AI analysis (optional, separate from the local match). On phones
          it starts closed only when there is no analysis: a saved one opens
          with its "earlier analysis" note, never with the score alone. */}
      {(isSaved || item.score !== null) && (
        <Section title={match ? "AI analysis (optional)" : "AI Match Summary"} icon={Sparkles} collapsible={phone && Boolean(match)} defaultOpen={!match || !phone || item.analysis !== "none"}>
          {match && (
            <p className="detail-muted ai-separate-note">
              {item.analysis === "none"
                ? "No AI analysis for this job. The match above does not need one. An AI analysis adds a written opinion and a score; it is optional and asks first."
                : "Made by an AI model when it was requested. Separate from the match above, which does not use it."}
            </p>
          )}
          {(!match || item.analysis !== "none") && (
          <div className="match-summary">
            <MatchScoreRing score={item.score} category={item.score === null ? category : null} />
            <div className="match-summary-text">
              <p className={`match-category tone-${category.tone}`}>
                {category.label}
                {item.outdated && <span className="match-category-note"> · earlier analysis</span>}
              </p>
              {item.analysis === "score-only" && <p className="detail-muted">Only a match score was saved.</p>}
              {tab === "skipped" && item.score !== null && (
                <p className="detail-muted">Score from the last discovery run. This job was not saved.</p>
              )}
              {caption && (
                <p className="detail-muted">
                  <Clock size={14} aria-hidden="true" /> {caption}
                </p>
              )}
            </div>
          </div>
          )}

          {notice && !(match && item.analysis === "none") && (
            <p className={`detail-notice tone-${NOTICE_TONE[notice.kind] || "neutral"}`}>
              <AlertTriangle size={16} aria-hidden="true" />
              {notice.text}
            </p>
          )}
          {notes.map((note) => (
            <p key={note.kind} className={`detail-notice tone-${note.tone}`}>
              <Info size={16} aria-hidden="true" />
              {note.text}
            </p>
          ))}

          {isSaved && reanalyze && canReanalyze && (
            <div className="reanalyze-row">
              <Button variant="secondary" icon={RefreshCw} onClick={() => setConfirming(true)} disabled={reanalyze.busy}>
                {reanalyze.busy ? "Analyzing..." : reanalyzeLabel(notice?.kind)}
              </Button>
              <span className="credit-note">
                <span className="credit-badge">Uses AI credits</span>
                One AI request. An analysis that is already up to date is reused at no cost.
              </span>
            </div>
          )}
          {reanalyze?.message && (
            <p className="detail-notice tone-success" role="status">
              {reanalyze.message}
            </p>
          )}
          {reanalyze?.error && (
            <p className="detail-notice tone-error" role="alert">
              <span>
                <strong>Analysis failed.</strong> {reanalyze.error}
                {reanalyze.kept && " Your saved analysis was not changed."}
              </span>
            </p>
          )}
        </Section>
      )}

      {/* C. Score breakdown (AI) */}
      {isSaved && (!match || item.analysis !== "none") && (
        <Section title={match ? "AI score breakdown" : "Score Breakdown"} collapsible={phone}>
          {complete ? (
            <ScoreBreakdown breakdown={job.score_breakdown} score={item.score} />
          ) : (
            <p className="detail-muted">No score breakdown was saved for this job.</p>
          )}
        </Section>
      )}

      {/* D. Skills (AI) */}
      {isSaved && (!match || item.analysis !== "none") && (
        <Section title={match ? "AI skills analysis" : "Skills Analysis"} collapsible={phone}>
          <SkillsAnalysis
            matching={item.matchingSkills}
            missing={item.missingSkills}
            available={complete}
            related={item.relatedClaims}
            unverified={item.unverifiedClaims}
            unavailableText={
              item.state === "insufficient_information"
                ? "The posting does not say enough about the job to compare skills."
                : ""
            }
          />
        </Section>
      )}

      {/* What the posting asks for (Phase 3C): read from its text by fixed
          rules, shown for checking. It does not change the score. */}
      {requirements && (
        <Section
          title="What the posting asks for"
          icon={ListChecks}
          collapsible={phone || Boolean(match)}
          defaultOpen={!match}
          summary={requirementsSummary(requirements)}
          summaryTone="neutral"
        >
          <PostingRequirements requirements={requirements} />
        </Section>
      )}

      {/* What the posting itself says about eligibility - quoted, never
          assessed against the candidate. Phase 3C.1 shows these inside
          "What the posting asks for" when the response has them, so they
          are not shown twice. */}
      {isSaved && !match && item.eligibility.length > 0 && !requirements?.eligibility?.length && (
        <Section title="Eligibility stated in the posting" icon={Quote} collapsible={phone}>
          <ul className="eligibility-quotes">
            {item.eligibility.map((entry) => (
              <li key={entry.quote}>
                <span className="eligibility-topic">{eligibilityTopic(entry.topic)}</span>
                <blockquote>“{entry.quote}”</blockquote>
              </li>
            ))}
          </ul>
          <p className="detail-muted">Quoted from the posting. This app does not assess whether it applies to you.</p>
        </Section>
      )}

      {/* E. Insights */}
      {isSaved && complete && (
        <Section title="AI Insights" icon={Sparkles} collapsible={phone} defaultOpen={false}>
          <AIInsights job={job} />
        </Section>
      )}

      {/* G. Preferences (the local match above has all nine) */}
      {!match && (
        <Section title="Preference Compatibility" collapsible={phone} defaultOpen={false} summary={fitText}>
          <PreferenceMatch fit={job?.preference_fit} onEditPreferences={onEditPreferences} />
        </Section>
      )}

      {/* F. Description */}
      <Section title="Job Description" collapsible={phone}>
        <JobDescription
          text={job?.description}
          partial={item.partialDescription}
          source={job?.source}
          jobUrl={job?.job_url}
        />
      </Section>

      <ConfirmDialog
        open={confirming}
        title="Run an AI analysis of this job?"
        message="Optional. The match on this page does not need it."
        confirmLabel="Run AI analysis"
        onConfirm={runAnalysis}
        onCancel={() => setConfirming(false)}
      >
        <div className="iq-ai-confirm">
          <p className="iq-ai-cost">
            <Sparkles size={14} aria-hidden="true" /> Uses AI credits: one request, only now. An analysis that is already up to date is
            reused at no cost.
          </p>
          <div className="iq-ai-lists">
            <div>
              <h3>Sent to the AI</h3>
              <ul>
                {AI_ANALYSIS_SENT.map((line) => (
                  <li key={line}>{line}</li>
                ))}
              </ul>
            </div>
            <div>
              <h3>Never sent</h3>
              <ul>
                {AI_ANALYSIS_NOT_SENT.map((line) => (
                  <li key={line}>{line}</li>
                ))}
              </ul>
            </div>
          </div>
        </div>
      </ConfirmDialog>

      <div className="jd-sticky-actions">
        <JobActions compact jobUrl={job?.job_url} save={save} canSave={canSave} onViewApplication={onViewApplication} />
      </div>
    </article>
  );
}

export default JobDetailsPanel;

import { Suspense, lazy, useLayoutEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  ArrowLeft,
  BriefcaseBusiness,
  CalendarDays,
  Clock,
  Compass,
  DollarSign,
  Globe,
  History,
  Info,
  ListChecks,
  MapPin,
  Quote,
  SkipForward,
  Sparkles,
  Target,
} from "lucide-react";

import { analysisCaption, analysisNotice, checkNotes, eligibilityTopic } from "../../analysis";
import {
  isSavedTab,
  salaryParts,
  matchCategory,
  sourceText,
  stateCategory,
  toListJob,
} from "../../discovery";
import { MATCH_LABELS, localMatchOf, preferenceSummary, sameCount } from "../../localMatch";
import Button from "../ui/Button";
import { SkeletonBlock } from "../ui/LoadingSkeleton";
import StatusBadge from "../ui/StatusBadge";
import { postingRequirements, requirementsSummary } from "../../requirements";
import { formatStated, relativePosted } from "../../freshness";
import { PHONE_QUERY, useMediaQuery } from "../../useMediaQuery";
import { useToday } from "../../useToday";
import AIInsights from "./AIInsights";
import CompanyMark from "./CompanyMark";
import Section from "./DetailSection";
import DuplicateSources from "./DuplicateSources";
import FreshnessDetails from "./FreshnessDetails";
import JobActions from "./JobActions";
import JobDescription from "./JobDescription";
import LocalGuidance from "./LocalGuidance";
import LocalMatch from "./LocalMatch";
import MatchScoreRing from "./MatchScoreRing";
import PostingRequirements from "./PostingRequirements";
import PreferenceMatch from "./PreferenceMatch";
import ScoreBreakdown from "./ScoreBreakdown";
import SkillsAnalysis from "./SkillsAnalysis";

// Phase 3F: the optional AI part loads only when a saved job is opened.
const CareerInsights = lazy(() => import("./CareerInsights"));

// Phones: one part of the details at a time (visual review item 5), each
// keeping its own scroll position.
const DETAIL_PARTS = [
  ["overview", "Overview"],
  ["match", "Match details"],
  ["description", "Job description"],
  ["ai", "AI insights"],
];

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
  save = null,
  canSave = false,
  onViewApplication,
  onBack,
  backLabel = "Back to results",
  onEditPreferences,
  onOpenSaved,
  onOpenInterviews,
  insightsView = null,
  onDuplicatesChanged,
  duplicateDone,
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
  const complete = item.analysis === "complete";
  const salary = salaryParts(item.salary);
  // Phase 4C.1: the same posting date and count as the job's card.
  // Phase 4D: and the same "today", which moves at midnight while the
  // details stay open (useToday.js).
  const postedNow = useToday();
  const age = item.posting ? relativePosted(item.posting.value, item.posting.age, postedNow) : "";
  // Only in a single job's details response (GET /discovered-jobs/{id}).
  const requirements = postingRequirements(job?.requirements);
  // Phase 3E: the local match (no AI). The AI is optional and shown
  // apart from it, never mixed into it.
  const match = localMatchOf(job);
  const prefs = match ? preferenceSummary(match.raw) : null;
  const summaryLines = Array.isArray(match?.explanation?.summary) ? match.explanation.summary.slice(0, 2) : [];
  // Phase 3F (Decision 3): the old one-step AI analysis is no longer
  // offered; one made earlier stays readable, marked as historical.
  const historical = isSaved && Boolean(match) && item.analysis !== "none";
  const [part, setPart] = useState("overview");
  const scrolls = useRef({});
  const showPart = (key) => !phone || !match || part === key;
  const choosePart = (key) => {
    scrolls.current[part] = window.scrollY;
    setPart(key);
  };
  // Only a change of part restores its scroll position: a refreshed job
  // (a new match object) must not move the page.
  const hasMatch = Boolean(match);
  useLayoutEffect(() => {
    if (phone && hasMatch) window.scrollTo({ top: scrolls.current[part] || 0, behavior: "instant" });
  }, [part, phone, hasMatch]);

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
            {salary && (
              <Meta icon={DollarSign}>
                {salary.amount} (stated by employer{salary.missing ? `; ${salary.missing} not stated` : ""})
              </Meta>
            )}
            {item.posting && (
              <Meta icon={CalendarDays}>
                Posted {formatStated(item.posting.value)}
                {/* Phase 3G.1: phones show the date only (the age made this line wrap twice). */}
                {age && !phone ? ` · ${age}` : ""}
                {item.posting.otherSource && item.posting.source ? ` (earliest source: ${item.posting.source})` : ""}
              </Meta>
            )}
            {job?.source && <Meta icon={Info}>Source: {sourceText(job, item.tab)}</Meta>}
          </ul>
          {item.status && <StatusBadge status={item.status} className="jd-status" />}
        </div>
      </header>

      {/* Phones: one part at a time, with the title always above. */}
      {phone && match && (
        <nav className="jd-parts" aria-label="Job details sections">
          {DETAIL_PARTS.map(([key, label]) => (
            <button
              key={key}
              type="button"
              className={`jd-part${part === key ? " is-active" : ""}`}
              aria-current={part === key ? "true" : undefined}
              onClick={() => choosePart(key)}
            >
              {label}
            </button>
          ))}
        </nav>
      )}

      {/* Wide screens: actions under the header, kept in view while the
          details scroll. Phones: the same actions in a bar that stays at
          the bottom while scrolling (below). */}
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

      {/* Phase 4C: the source's dates, this app's dates and availability. */}
      {isSaved && item.freshness && (!phone || !match || part === "overview") && (
        <FreshnessDetails freshness={item.freshness} opportunity={item.opportunityFreshness} sample={item.sample} now={postedNow} />
      )}

      {/* Phase 4B: the job's other sources and possible duplicates. */}
      {isSaved && job?.duplicates && (!phone || !match || part === "overview") && (
        <DuplicateSources
          jobId={item.id}
          duplicates={job.duplicates}
          sourceFreshness={job.source_freshness}
          salary={job.salary}
          onChanged={onDuplicatesChanged}
          done={onDuplicatesChanged ? (duplicateDone?.jobId === item.id ? duplicateDone : null) : undefined}
        />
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

      {/* Phones, Overview: the short version, written from the results. */}
      {phone && match && part === "overview" && (
        <section className="jd-section jd-overview" aria-label="Overview">
          <p className="jd-overview-line">
            <span className={`match-label-pill tone-${MATCH_LABELS[match.technicalLabel]?.tone || match.tone}`}>
              {MATCH_LABELS[match.technicalLabel]?.text || match.labelText}
            </span>
            {prefs?.configured > 0 && <span className="detail-muted">Preferences: {prefs.text}</span>}
          </p>
          {/* Phase 3G.1: the count once - the first summary line already starts with it ("2 of 3 required qualifications are matched: ..."). */}
          {match.coverageText && !summaryLines.some((line) => sameCount(line, match.coverageText)) && (
            <p className="jd-overview-fact">{match.coverageText}</p>
          )}
          {summaryLines.map((line) => (
            <p key={line} className="jd-overview-fact">
              {line}
            </p>
          ))}
          <Button size="sm" variant="secondary" onClick={() => choosePart("match")}>
            See match details
          </Button>
        </section>
      )}

      {/* How this job matches your profile (Phase 3E, local, no AI) */}
      {match && showPart("match") && (
        <Section title="How this job matches your profile" icon={Target}>
          <LocalMatch job={job} onOpenProfile={onEditPreferences} />
        </Section>
      )}

      {/* Phase 3F: free guidance from the same results (no AI). */}
      {match?.guidance && showPart("match") && (
        <Section title="Preparing for this job" icon={Compass} collapsible={!phone} defaultOpen={!phone}>
          <LocalGuidance
            guidance={match.guidance}
            application={job?.application || null}
            onOpenInterviews={onOpenInterviews && job?.application ? () => onOpenInterviews(job.application) : undefined}
          />
        </Section>
      )}

      {/* Phase 3F: optional AI career insights (asks first; saved per job). */}
      {isSaved && match && showPart("ai") && (
        <Section title="Optional AI career insights" icon={Sparkles}>
          <Suspense fallback={<p className="detail-muted">Loading...</p>}>
            <CareerInsights jobId={item.id} initialView={insightsView} />
          </Suspense>
        </Section>
      )}

      {/* An AI analysis made earlier (before Phase 3F): kept, read-only. */}
      {historical && showPart("ai") && (
        <Section title="Earlier AI analysis (historical)" icon={History} collapsible defaultOpen={false}>
          <p className="detail-muted ai-separate-note">
            Made by an AI model when it was requested, before AI career insights replaced it. Kept as it was and never updated; separate
            from the comparison above, which does not use it.
          </p>
          <div className="match-summary">
            <MatchScoreRing score={item.score} category={item.score === null ? category : null} />
            <div className="match-summary-text">
              <p className={`match-category tone-${category.tone}`}>
                {category.label}
                {item.outdated && <span className="match-category-note"> · earlier analysis</span>}
              </p>
              {item.analysis === "score-only" && <p className="detail-muted">Only a match score was saved.</p>}
              {caption && (
                <p className="detail-muted">
                  <Clock size={14} aria-hidden="true" /> {caption}
                </p>
              )}
            </div>
          </div>
          {notice && (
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
          {complete && (
            <>
              <h4 className="lm-subtitle">AI score breakdown</h4>
              <ScoreBreakdown breakdown={job.score_breakdown} score={item.score} />
              <h4 className="lm-subtitle">AI skills analysis</h4>
              <SkillsAnalysis
                matching={item.matchingSkills}
                missing={item.missingSkills}
                available={complete}
                related={item.relatedClaims}
                unverified={item.unverifiedClaims}
              />
              <h4 className="lm-subtitle">AI insights</h4>
              <AIInsights job={job} />
            </>
          )}
        </Section>
      )}

      {/* Without a local match (live previews, skipped jobs, an older
          backend): the AI summary as before, read-only. */}
      {!match && (isSaved || item.score !== null) && (
        <Section title="AI Match Summary" icon={Sparkles} collapsible={phone}>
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
          {notice && (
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
        </Section>
      )}
      {!match && isSaved && (
        <Section title="Score Breakdown" collapsible={phone}>
          {complete ? (
            <ScoreBreakdown breakdown={job.score_breakdown} score={item.score} />
          ) : (
            <p className="detail-muted">No score breakdown was saved for this job.</p>
          )}
        </Section>
      )}
      {!match && isSaved && (
        <Section title="Skills Analysis" collapsible={phone}>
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
      {requirements && showPart("description") && (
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
          assessed against the candidate. */}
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

      {/* E. Insights (older backend only; otherwise under the historical analysis) */}
      {isSaved && complete && !match && (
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
      {showPart("description") && (
        <Section title="Job Description" collapsible={phone && !match}>
          <JobDescription
            text={job?.description}
            partial={item.partialDescription}
            source={job?.source}
            jobUrl={job?.job_url}
          />
        </Section>
      )}

      {/* Phase 3G.1: a named region, so screen-reader users can find the sticky actions. */}
      <div className="jd-sticky-actions" role="region" aria-label="Job actions">
        <JobActions compact jobUrl={job?.job_url} save={save} canSave={canSave} onViewApplication={onViewApplication} />
      </div>
    </article>
  );
}

export default JobDetailsPanel;

import { AlertTriangle, Clock, ExternalLink } from "lucide-react";

import { analysisCaption, analysisNotice, checkNotes } from "../../analysis";
import { matchScore } from "../../applications";
import { stateCategory, toListJob } from "../../discovery";
import { localMatchOf } from "../../localMatch";
import { useSavedJob } from "../../useSavedJob";
import AIInsights from "../discover/AIInsights";
import LocalMatch from "../discover/LocalMatch";
import MatchScoreRing from "../discover/MatchScoreRing";
import ScoreBreakdown from "../discover/ScoreBreakdown";
import SkillsAnalysis from "../discover/SkillsAnalysis";
import Button from "../ui/Button";
import Disclosure from "../ui/Disclosure";
import { SkeletonBlock } from "../ui/LoadingSkeleton";

const NOTICE_TONE = {
  outdated: "warning",
  "score-only": "info",
  none: "info",
  "unknown-age": "neutral",
  insufficient: "neutral",
  unverified: "warning",
};

// The saved match of the linked job (GET only - never the AI). Phase 3F:
// an AI analysis made earlier stays readable here, marked historical;
// optional AI career insights are asked for in the job details.
function LinkedAnalysis({ jobId, onViewAnalysis }) {
  const state = useSavedJob({ id: jobId });
  const job = state.job;

  if (job?.title === undefined) {
    if (state.loadError) {
      return (
        <p className="detail-notice tone-warning" role="alert">
          <AlertTriangle size={16} aria-hidden="true" />
          Could not load the saved analysis: {state.loadError}
        </p>
      );
    }

    return (
      <div className="skeleton-stack" role="status" aria-busy="true">
        <span className="sr-only">Loading the saved analysis...</span>
        <SkeletonBlock height={72} radius={12} />
        <SkeletonBlock height={16} width="70%" />
      </div>
    );
  }

  const item = toListJob(job, "recommended");
  const notice = analysisNotice(job);
  const notes = checkNotes(job);
  const caption = analysisCaption(job);
  const category = stateCategory(item.state, item.score);
  const complete = item.analysis === "complete";
  // Phase 3E: the local match comes first; the AI analysis is optional
  // and shown apart from it. Neither ever changes the application.
  const match = localMatchOf(job);

  // The saved AI analysis (score, breakdown, skills, insights), read-only.
  const aiAnalysis = (
    <>
      <div className="match-summary">
        <MatchScoreRing score={item.score} category={item.score === null ? category : null} size={56} stroke={6} />
        <div className="match-summary-text">
          <p className={`match-category tone-${category.tone}`}>{category.label}</p>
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
          {note.text}
        </p>
      ))}

      {/* Folded by default so the drawer stays short; nothing is lost. */}
      {complete && (
        <Disclosure title="Score breakdown" summary={`${item.score}% overall`}>
          <ScoreBreakdown breakdown={job.score_breakdown} score={item.score} />
        </Disclosure>
      )}

      <Disclosure
        title="Skills"
        summary={complete ? `${item.matchingSkills.length} matching · ${item.missingSkills.length} missing` : "Not available"}
      >
        <SkillsAnalysis
          matching={item.matchingSkills}
          missing={item.missingSkills}
          available={complete}
          related={item.relatedClaims}
          unverified={item.unverifiedClaims}
        />
      </Disclosure>

      {complete && (
        <Disclosure title="AI insights" summary="Recommendation, strengths, gaps">
          <AIInsights job={job} />
        </Disclosure>
      )}
    </>
  );

  return (
    <div className="app-analysis is-compact">
      {match && (
        <>
          <div className="lm-head">
            <span className={`match-label-pill is-large tone-${match.tone}`}>{match.labelText}</span>
            <p className="lm-help">{[match.coverageText, match.conflicts.length ? `Conflicts with: ${match.conflicts.join(", ")}` : ""].filter(Boolean).join(" · ")}</p>
          </div>
          <Disclosure title="How this job matches your profile" summary="Requirements, evidence, preferences">
            <LocalMatch job={job} />
          </Disclosure>
        </>
      )}
      {/* Phase 3F (Decision 3): an AI analysis made earlier is kept,
          read-only; optional AI career insights are in the job details.
          Phase 3G: beside a local match it starts folded, like the job
          details' "Earlier AI analysis (historical)". */}
      {match && item.analysis === "none" ? (
        <>
          <h4 className="lm-subtitle">Optional AI career insights</h4>
          <p className="detail-muted">Optional, in the job details, and only when you ask. The match above does not need it.</p>
        </>
      ) : match ? (
        <Disclosure title="Earlier AI analysis (historical)" summary="Kept read-only; the match above does not use it">
          {aiAnalysis}
        </Disclosure>
      ) : (
        aiAnalysis
      )}

      {onViewAnalysis && (
        <Button size="sm" variant="secondary" icon={ExternalLink} onClick={onViewAnalysis}>
          {match ? "Open job details" : "Open full analysis"}
        </Button>
      )}
    </div>
  );
}

// AI analysis for an application: the linked job's saved analysis, or a
// clear "not analyzed" state (never treated as "no missing skills").
function ApplicationAnalysis({ application, onViewAnalysis }) {
  if (application.analysis_job_id) {
    return <LinkedAnalysis key={application.analysis_job_id} jobId={application.analysis_job_id} onViewAnalysis={onViewAnalysis} />;
  }

  const score = matchScore(application);

  return (
    <div className="app-analysis">
      <p className="detail-muted">
        {score === null
          ? "Not analyzed. This application is not linked to a saved job analysis (for example, it was added by hand), so there is no match score, skills or recommendations."
          : `A ${score}% match score is stored with this application, but it is not linked to a saved analysis, so there is no breakdown, skills or recommendations.`}
      </p>
    </div>
  );
}

export default ApplicationAnalysis;

import { AlertTriangle, ExternalLink, Lightbulb, ListChecks, ShieldAlert, Sparkles } from "lucide-react";

import { analysisLists, descriptionNotice, relevantItems } from "../../preparation";
import SkillsAnalysis from "../discover/SkillsAnalysis";
import Button from "../ui/Button";
import { SkeletonBlock } from "../ui/LoadingSkeleton";
import PrepSection from "./PrepSection";

function TextList({ title, icon: Icon, items, empty }) {
  return (
    <div className="prep-review-block">
      <h3 className="prep-block-title">
        <Icon size={16} aria-hidden="true" />
        {title}
      </h3>
      {items.length ? (
        <ul className="prep-bullets">
          {items.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      ) : (
        <p className="detail-muted">{empty}</p>
      )}
    </div>
  );
}

function ProfileItems({ title, items, matching }) {
  const rows = relevantItems(items, matching);

  return (
    <div className="prep-review-block">
      <h3 className="prep-block-title">
        <ListChecks size={16} aria-hidden="true" />
        {title}
      </h3>
      {rows.length ? (
        <ul className="prep-profile-items">
          {rows.map((row) => (
            <li key={row.index}>
              <span>{row.text}</span>
              {row.mentions.length > 0 && <span className="prep-mentions">Mentions: {row.mentions.join(", ")}</span>}
            </li>
          ))}
        </ul>
      ) : (
        <p className="detail-muted">None saved in your profile.</p>
      )}
    </div>
  );
}

// The saved analysis next to what the profile actually contains, so the
// user can check it before generating anything. No ATS score, no rewriting
// and nothing invented: missing analysis is shown as missing.
function ResumeReviewSection({ application, profile, analysis, onViewAnalysis, children }) {
  const job = analysis.job;
  const lists = analysisLists(job);
  const notice = descriptionNotice(application, job);

  return (
    <PrepSection
      id="resume"
      title="Resume review"
      description="Compare the job's requirements with what your profile and resume already show. Nothing here is generated or changed."
      actions={
        onViewAnalysis && application.analysis_job_id ? (
          <Button variant="secondary" size="sm" icon={ExternalLink} onClick={onViewAnalysis}>
            Full analysis
          </Button>
        ) : null
      }
    >
      {notice.partial && (
        <p className="detail-notice tone-warning">
          <AlertTriangle size={16} aria-hidden="true" />
          {notice.text}
        </p>
      )}

      {analysis.status === "loading" && (
        <div className="skeleton-stack" role="status" aria-busy="true">
          <span className="sr-only">Loading the saved analysis...</span>
          <SkeletonBlock height={20} width="40%" />
          <SkeletonBlock height={64} />
        </div>
      )}

      {analysis.status === "error" && (
        <p className="detail-notice tone-warning" role="alert">
          <AlertTriangle size={16} aria-hidden="true" />
          Could not load the saved analysis: {analysis.error}
        </p>
      )}

      {analysis.status === "none" && (
        <p className="detail-notice tone-info">
          <Sparkles size={16} aria-hidden="true" />
          This application is not linked to a saved AI analysis, so there are no matching or missing skills to show. That does not mean nothing is missing.
        </p>
      )}

      {analysis.status === "ready" && (
        <>
          {lists.recommendation && <p className="prep-recommendation">{lists.recommendation}</p>}
          <SkillsAnalysis matching={lists.matching} missing={lists.missing} available={lists.complete} />
          {lists.complete && (
            <div className="prep-review-grid">
              <TextList title="Strengths" icon={Sparkles} items={lists.strengths} empty="The analysis listed no strengths." />
              <TextList title="Important qualification gaps" icon={ShieldAlert} items={lists.gaps} empty="The analysis listed no gaps." />
              <TextList title="Improvement suggestions" icon={Lightbulb} items={lists.suggestions} empty="The analysis gave no suggestions." />
            </div>
          )}
          {!lists.complete && (
            <p className="detail-muted">Only a match score was saved for this job, so strengths, gaps and suggestions are not available.</p>
          )}
        </>
      )}

      <div className="prep-review-grid">
        <ProfileItems title="Relevant experience (from your profile)" items={profile?.experience} matching={lists.matching} />
        <ProfileItems title="Relevant projects (from your profile)" items={profile?.projects} matching={lists.matching} />
      </div>

      {children}
    </PrepSection>
  );
}

export default ResumeReviewSection;

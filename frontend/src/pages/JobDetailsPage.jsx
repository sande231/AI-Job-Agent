import { useEffect, useState } from "react";

import { apiRequest, getErrorMessage } from "../api";
import {
  analysisCaption,
  analysisNotice,
  hasBreakdown,
} from "../analysis";
import PreferenceFit from "../components/PreferenceFit";

function JobDetailsPage({
  job,
  onBack,
  backLabel = "← Back to Discover Jobs",
  // Not passed when opened from Applications (already moved).
  onMoveToApplications,
}) {
  const [currentJob, setCurrentJob] = useState(job);
  const [loadError, setLoadError] = useState("");
  const [reanalyzing, setReanalyzing] = useState(false);
  const [reanalyzeMessage, setReanalyzeMessage] = useState("");
  const [reanalyzeError, setReanalyzeError] = useState("");

  useEffect(() => {
    setCurrentJob(job);

    if (!job?.id) {
      return undefined;
    }

    // Always show the analysis saved on the server (it survives
    // restarts and refreshes, and may be newer than the list's copy).
    // Reading it never calls the AI.
    let cancelled = false;

    apiRequest(`/discovered-jobs/${job.id}`)
      .then((data) => {
        if (!cancelled) {
          setLoadError("");
          setCurrentJob(data.job);
        }
      })
      .catch((error) => {
        if (!cancelled) {
          setLoadError(getErrorMessage(error));
        }
      });

    return () => {
      cancelled = true;
    };
  }, [job]);
  const handleReanalyze = async () => {
    if (!currentJob?.id) {
      return;
    }

    try {
      setReanalyzing(true);
      setReanalyzeError("");
      setReanalyzeMessage("");

      const result = await apiRequest(
        `/discovered-jobs/${currentJob.id}/reanalyze`,
        { method: "POST" }
      );

      setCurrentJob(result.job);

      setReanalyzeMessage(
        result.reused_saved_analysis
          ? result.message
          : "Job analysis refreshed successfully."
      );
    } catch (error) {
      setReanalyzeError(getErrorMessage(error));
    } finally {
      setReanalyzing(false);
    }
  };

  if (!currentJob) {
  return (
      <main className="page">
        <div className="page-header">
          <div>
            <p className="eyebrow">AI JOB ANALYSIS</p>
            <h1>Job Details</h1>
          </div>
        </div>

        <section className="dashboard-section">
          <div className="empty-card">
            No job selected.
          </div>

          <button
            className="secondary-button"
            onClick={onBack}
          >
            {backLabel}
          </button>
        </section>
      </main>
    );
  }

  // Opened with only an id (e.g. from Applications): wait for the
  // saved job to load.
  if (!currentJob.title) {
    return (
      <main className="page">
        <div className="page-header">
          <div>
            <p className="eyebrow">AI JOB ANALYSIS</p>
            <h1>Job Details</h1>
          </div>

          <button
            className="secondary-button"
            onClick={onBack}
          >
            {backLabel}
          </button>
        </div>

        {loadError ? (
          <div className="discovery-error">{loadError}</div>
        ) : (
          <div className="empty-card">
            Loading the saved analysis...
          </div>
        )}
      </main>
    );
  }

  const breakdown = currentJob.score_breakdown || {};
  const notice = analysisNotice(currentJob);
  const caption = analysisCaption(currentJob);

  return (
    <main className="page job-details-page">
      <div className="page-header">
        <div>
          <p className="eyebrow">
            AI JOB ANALYSIS
          </p>

          <h1>{currentJob.title}</h1>

          <p className="page-subtitle">
            {currentJob.company}
            {currentJob.location
              ? ` • ${currentJob.location}`
              : ""}
          </p>
        </div>

        <button
          className="secondary-button"
          onClick={onBack}
        >
          {backLabel}
        </button>
      </div>

      {loadError && (
        <div className="discovery-error">
          Could not load the latest saved analysis: {loadError}
        </div>
      )}

      <section className="job-details-summary">
        <div className="job-details-score">
          <strong>
            {currentJob.match_score ?? 0}%
          </strong>

          <span>Overall Match</span>
        </div>

        <div>
          <p className="job-details-label">
            STATUS
          </p>

          <span
            className={`status ${
              currentJob.status?.toLowerCase() || "review"
            }`}
          >
            {currentJob.status || "Review"}
          </span>
        </div>

        <div>
          <p className="job-details-label">
            SOURCE
          </p>

          <strong>
            {currentJob.source || "Unknown"}
          </strong>
        </div>
      </section>

      {(notice || caption) && (
        <section className="analysis-meta">
          {caption && (
            <p className="analysis-caption">{caption}</p>
          )}

          {notice && (
            <div className={`analysis-notice ${notice.kind}`}>
              {notice.text}
            </div>
          )}

          <PreferenceFit fit={currentJob.preference_fit} defaultOpen />
        </section>
      )}

      {hasBreakdown(currentJob) && (
        <section className="dashboard-section">
          <div className="section-header">
            <div>
              <h2>Score Breakdown</h2>

              <p className="section-description">
                How the AI calculated your job match.
              </p>
            </div>
          </div>

          <div className="job-score-grid">
            <div className="job-score-item">
              <span>Technical Skills</span>
              <strong>
                {breakdown.technical_skills ?? 0}
                <small> / 40</small>
              </strong>
            </div>

            <div className="job-score-item">
              <span>Experience & Projects</span>
              <strong>
                {breakdown.experience_projects ?? 0}
                <small> / 25</small>
              </strong>
            </div>

            <div className="job-score-item">
              <span>Education</span>
              <strong>
                {breakdown.education ?? 0}
                <small> / 15</small>
              </strong>
            </div>

            <div className="job-score-item">
              <span>Role Relevance</span>
              <strong>
                {breakdown.role_relevance ?? 0}
                <small> / 10</small>
              </strong>
            </div>

            <div className="job-score-item">
              <span>Preferred Qualifications</span>
              <strong>
                {breakdown.preferred_qualifications ?? 0}
                <small> / 10</small>
              </strong>
            </div>
          </div>
        </section>
      )}

      <div className="job-details-columns">
        <section className="dashboard-section">
          <h2>Matching Skills</h2>

          {currentJob.matching_skills?.length > 0 ? (
            <div className="analysis-skills">
              {currentJob.matching_skills.map(
                (skill, index) => (
                  <span
                    className="matching-skill"
                    key={`${skill}-${index}`}
                  >
                    {skill}
                  </span>
                )
              )}
            </div>
          ) : (
            <p className="analysis-empty">
              No matching skills returned.
            </p>
          )}
        </section>

        <section className="dashboard-section">
          <h2>Missing Skills</h2>

          {currentJob.missing_skills?.length > 0 ? (
            <div className="analysis-skills">
              {currentJob.missing_skills.map(
                (skill, index) => (
                  <span
                    className="missing-skill"
                    key={`${skill}-${index}`}
                  >
                    {skill}
                  </span>
                )
              )}
            </div>
          ) : (
            <p className="analysis-empty">
              No major missing skills identified.
            </p>
          )}
        </section>
      </div>

      {currentJob.strengths?.length > 0 && (
        <section className="dashboard-section">
          <h2>Strengths</h2>

          <ul className="analysis-detail-list">
            {currentJob.strengths.map(
              (strength, index) => (
                <li key={index}>
                  {strength}
                </li>
              )
            )}
          </ul>
        </section>
      )}

      {currentJob.gaps?.length > 0 && (
        <section className="dashboard-section">
          <h2>Areas to Improve</h2>

          <ul className="analysis-detail-list">
            {currentJob.gaps.map(
              (gap, index) => (
                <li key={index}>
                  {gap}
                </li>
              )
            )}
          </ul>
        </section>
      )}

      {currentJob.improvement_suggestions?.length > 0 && (
        <section className="dashboard-section">
          <h2>How to Improve Your Match</h2>

          <ul className="analysis-detail-list">
            {currentJob.improvement_suggestions.map(
              (suggestion, index) => (
                <li key={index}>
                  {suggestion}
                </li>
              )
            )}
          </ul>
        </section>
      )}

      {currentJob.recommendation && (
        <section className="dashboard-section">
          <h2>AI Recommendation</h2>

          <div className="job-ai-recommendation">
            <p>{currentJob.recommendation}</p>
          </div>
        </section>
      )}

      {currentJob.explanation && (
        <section className="dashboard-section">
          <h2>Why This Score</h2>

          <div className="job-ai-recommendation">
            <p>{currentJob.explanation}</p>
          </div>
        </section>
      )}

      {currentJob.description && (
        <section className="dashboard-section">
          <h2>Job Description</h2>

          <p className="job-description-text">
            {currentJob.description}
          </p>
        </section>
      )}

      {reanalyzeMessage && (
        <div className="profile-success">
          {reanalyzeMessage}
        </div>
      )}

      {reanalyzeError && (
        <div className="discovery-error">
          {reanalyzeError}
        </div>
      )}

      <section className="job-details-actions">
        {currentJob.job_url && (
          <a
            href={currentJob.job_url}
            target="_blank"
            rel="noreferrer"
            className="view-job-secondary"
          >
            View Original Job
          </a>
        )}

        {currentJob.id && (
          <button
            className="reanalyze-button"
            onClick={handleReanalyze}
            disabled={reanalyzing}
            title="Uses one OpenAI request unless the saved analysis is already up to date"
          >
            {reanalyzing
              ? "Reanalyzing..."
              : notice?.kind === "score-only" ||
                  notice?.kind === "none"
                ? "Get Full Analysis"
                : notice?.kind === "outdated"
                  ? "Update Analysis"
                  : "Reanalyze Job"}
          </button>
        )}

        {currentJob.id && onMoveToApplications && (
          <button
            className="move-application-button"
            onClick={() =>
              onMoveToApplications(currentJob)
            }
          >
            Move to Applications
          </button>
        )}
      </section>
    </main>
  );
}

export default JobDetailsPage;

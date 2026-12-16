import { useEffect, useState } from "react";
import { formatInterviewDate } from "../interviewDates";
import { countLabel } from "../text";

import { apiRequest, getErrorMessage } from "../api";
import { formatResponseRate, statusClass } from "../lifecycle";

function DashboardPage() {
  const [dashboard, setDashboard] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [checkingEmails, setCheckingEmails] = useState(false);
  const [emailResult, setEmailResult] = useState(null);

  const loadDashboard = async () => {
    try {
      setLoading(true);
      setError("");

      const data = await apiRequest("/dashboard");
      setDashboard(data);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDashboard();
  }, []);

  const handleCheckRecruitingEmails = async () => {
    try {
      setCheckingEmails(true);
      setEmailResult(null);

      const result = await apiRequest("/emails/process", {
        method: "POST",
      });

      setEmailResult(result);

      // Reload dashboard because application
      // statuses may have changed.
      await loadDashboard();
    } catch (err) {
      setEmailResult({
        error: getErrorMessage(err),
      });
    } finally {
      setCheckingEmails(false);
    }
  };

  if (loading && !dashboard) {
    return (
      <div className="page">
        <div className="page-placeholder">
          <h2>Loading dashboard...</h2>
        </div>
      </div>
    );
  }

  if (error && !dashboard) {
    return (
      <div className="page">
        <div className="page-placeholder">
          <h2>Unable to load dashboard</h2>
          <p>{error}</p>

          <button
            className="refresh-button dashboard-refresh"
            onClick={loadDashboard}
          >
            Try Again
          </button>
        </div>
      </div>
    );
  }

  // Saved / Preparing jobs never count as submitted applications.
  const stats = dashboard?.application_stats || {};
  const topJobs = dashboard?.top_discovered_jobs || [];
  const applications = dashboard?.recent_applications || [];

  return (
    <div className="page">
      <div className="page-header dashboard-page-header">
        <div>
          <h1>Dashboard</h1>
          <p>
            Overview of your job search and application progress.
          </p>
        </div>

        <div>
          <button
            className="dashboard-refresh"
            onClick={handleCheckRecruitingEmails}
            disabled={checkingEmails}
          >
            {checkingEmails
              ? "Checking Emails..."
              : "Check Recruiting Emails"}
          </button>

          <button
            className="dashboard-refresh"
            onClick={loadDashboard}
            disabled={loading}
          >
            {loading ? "Refreshing..." : "Refresh"}
          </button>
        </div>
      </div>

      {emailResult && (
        <div className={
          emailResult.error
            ? "discovery-error"
            : "empty-card"
        }>
          {emailResult.error ? (
            <p>{emailResult.error}</p>
          ) : (
            <>
              <strong>
                Recruiting email check completed.
              </strong>

              <p>
                {countLabel(
                  emailResult.updated_applications,
                  "application"
                )}{" "}
                updated.
              </p>

              {emailResult.processed?.map(
                (item, index) => (
                  <p key={index}>
                    {item.company} — {item.title}:{" "}
                    {item.old_status} → {item.new_status}
                  </p>
                )
              )}
            </>
          )}
        </div>
      )}

      <section className="stats-grid">
        <div className="stat-card">
          <p>Saved Jobs</p>
          <h2>{stats.not_yet_applied ?? 0}</h2>
          <small>Not applied yet</small>
        </div>

        <div className="stat-card">
          <p>Applications Submitted</p>
          <h2>{stats.applications_submitted ?? 0}</h2>
        </div>

        <div className="stat-card">
          <p>Assessments</p>
          <h2>{stats.assessments ?? 0}</h2>
        </div>

        <div className="stat-card">
          <p>Interviews</p>
          <h2>{stats.interviews ?? 0}</h2>
        </div>

        <div className="stat-card">
          <p>Offers</p>
          <h2>{stats.offers ?? 0}</h2>
        </div>

        <div className="stat-card">
          <p>Rejections</p>
          <h2>{stats.rejections ?? 0}</h2>
        </div>

        <div className="stat-card">
          <p>Response Rate</p>
          <h2>{formatResponseRate(stats.response_rate)}</h2>
          <small>Of submitted applications</small>
        </div>
      </section>

      <section className="dashboard-section">
        <div className="section-header">
          <div>
            <h2>Top Job Matches</h2>
            <p className="section-description">
              Highest-ranked opportunities currently available.
            </p>
          </div>

          <span>
            {countLabel(dashboard?.review_jobs_count, "job")} to review
          </span>
        </div>

        {topJobs.length === 0 ? (
          <div className="empty-card">
            No job matches available right now.
          </div>
        ) : (
          <div className="job-grid">
            {topJobs.slice(0, 4).map((job) => (
              <div
                className="job-card"
                key={job.id}
              >
                <div className="job-card-top">
                  <div>
                    <h3>{job.title}</h3>
                    <p className="company">
                      {job.company}
                    </p>
                  </div>

                  <div className="score">
                    {job.match_score ?? 0}%
                  </div>
                </div>

                <p className="location">
                  {job.location ||
                    "Location not provided"}
                </p>

                <div className="job-footer">
                  <span
                    className={`status ${job.status.toLowerCase()}`}
                  >
                    {job.status}
                  </span>

                  {job.job_url && (
                    <a
                      href={job.job_url}
                      target="_blank"
                      rel="noreferrer"
                    >
                      View Job
                    </a>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      <section className="dashboard-section">
        <h2>Recent Applications</h2>

        {applications.length === 0 ? (
          <div className="empty-card">
            No applications yet.
          </div>
        ) : (
          <div className="table-wrapper">
            <table>
              <thead>
                <tr>
                  <th>Company</th>
                  <th>Position</th>
                  <th>Status</th>
                  <th>Match</th>
                  <th>Date Applied</th>
                </tr>
              </thead>

              <tbody>
                {applications.slice(0, 5).map(
                  (application) => (
                    <tr key={application.id}>
                      <td>{application.company}</td>

                      <td>{application.title}</td>

                      <td>
                        <span
                          className={statusClass(application.status)}
                        >
                          {application.status}
                        </span>
                      </td>

                      <td>
                        {application.match_score !== null
                          ? `${application.match_score}%`
                          : "—"}
                      </td>

                      <td>
                        {application.date_applied || "—"}
                      </td>
                    </tr>
                  )
                )}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="dashboard-section">
        <h2>Upcoming Interviews</h2>

        {dashboard?.upcoming_interviews?.length === 0 ? (
          <div className="empty-card">
            No upcoming interviews.
          </div>
        ) : (
          <div className="job-grid">
            {dashboard?.upcoming_interviews?.map(
              (interview) => (
                <div
                  className="job-card"
                  key={interview.id}
                >
                  <h3>{interview.title}</h3>

                  <p className="company">
                    {interview.company}
                  </p>

                  <p>
                    {formatInterviewDate(interview.interview_date)}
                  </p>
                </div>
              )
            )}
          </div>
        )}
      </section>
    </div>
  );
}

export default DashboardPage;

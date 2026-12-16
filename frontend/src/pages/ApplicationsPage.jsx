import { useEffect, useState } from "react";
import CollapsiblePanel from "../components/CollapsiblePanel";
import { useNarrowScreen } from "../useNarrowScreen";
import { interviewSummary, notesSummary } from "../panelSummaries";
import { formatInterviewDate } from "../interviewDates";
import { countLabel } from "../text";

import {
  apiRequest,
  getErrorMessage,
  isHttpStatus,
} from "../api";
import {
  STATUSES,
  canMarkAsApplied,
  countByStatus,
  filterApplications,
  isSubmitted,
  statusClass,
  statusOptions,
  todayIso,
} from "../lifecycle";
import FormAssistancePanel from "../components/FormAssistancePanel";
import { recall, remember } from "../pageMemory";

function ApplicationsPage({ onViewAnalysis }) {
  const narrowScreen = useNarrowScreen();
  const [applications, setApplications] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [interviewDates, setInterviewDates] = useState({});
  const [notesDrafts, setNotesDrafts] = useState({});

  const [updatingStatusId, setUpdatingStatusId] = useState(null);
  const [schedulingInterviewId, setSchedulingInterviewId] = useState(null);
  const [savingNotesId, setSavingNotesId] = useState(null);
  const [deletingId, setDeletingId] = useState(null);
  const [generatingMaterialsId, setGeneratingMaterialsId] =
    useState(null);

  const [applicationMaterials, setApplicationMaterials] =
    useState({});

  // Kept while the app is open, so "Back" from a job's analysis returns
  // to the same filter.
  const [statusFilter, setStatusFilterState] = useState(() => recall("applications:statusFilter", "All"));
  const setStatusFilter = (value) => setStatusFilterState(remember("applications:statusFilter", value));
  const [appliedDates, setAppliedDates] = useState({});
  const [markingAppliedId, setMarkingAppliedId] = useState(null);
  const [correctingDateId, setCorrectingDateId] = useState(null);

  // Form Assistance: one panel open at a time. Work in a closed panel
  // is kept (see formAssistance.js), so switching does not lose it.
  const [openPanelId, setOpenPanelId] = useState(null);
  const [markingPreparingId, setMarkingPreparingId] = useState(null);

  const [review, setReview] = useState(null);
  const [reviewLoading, setReviewLoading] = useState(false);
  const [reviewError, setReviewError] = useState("");

  const loadApplications = async () => {
    try {
      setLoading(true);
      setError("");

      const data = await apiRequest("/applications");

      setApplications(data.applications || []);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadApplications();
  }, []);

  const handleStatusChange = async (
    applicationId,
    newStatus
  ) => {
    try {
      setUpdatingStatusId(applicationId);

      await apiRequest(`/applications/${applicationId}/status`, {
        method: "PUT",
        body: { status: newStatus },
      });

      await loadApplications();
    } catch (err) {
      alert(getErrorMessage(err));
    } finally {
      setUpdatingStatusId(null);
    }
  };

  // The user confirms they applied themselves. Nothing is submitted
  // from here - this only updates the tracker.
  const handleMarkApplied = async (application) => {
    const dateApplied =
      appliedDates[application.id] || todayIso();

    const confirmed = window.confirm(
      `Mark "${application.title}" at ${application.company} as ` +
        `applied on ${dateApplied}?\n\nOnly do this after you have ` +
        "submitted the application yourself. Nothing is sent from " +
        "this app."
    );

    if (!confirmed) {
      return;
    }

    try {
      setMarkingAppliedId(application.id);

      await apiRequest(
        `/applications/${application.id}/mark-applied`,
        {
          method: "POST",
          body: { date_applied: dateApplied },
        }
      );
    } catch (err) {
      alert(getErrorMessage(err));
    } finally {
      setMarkingAppliedId(null);
      await loadApplications();
    }
  };

  const handleCorrectDate = async (application) => {
    const dateApplied = appliedDates[application.id];

    if (!dateApplied) {
      alert("Please choose the date you applied.");
      return;
    }

    try {
      setCorrectingDateId(application.id);

      await apiRequest(
        `/applications/${application.id}/applied-date`,
        {
          method: "PUT",
          body: { date_applied: dateApplied },
        }
      );

      setAppliedDates((previous) => ({
        ...previous,
        [application.id]: "",
      }));

      await loadApplications();
    } catch (err) {
      alert(getErrorMessage(err));
    } finally {
      setCorrectingDateId(null);
    }
  };

  // Only shows/hides the panel. Opening it changes nothing on the
  // server (no status change, no AI request).
  const togglePreparePanel = (applicationId) => {
    setOpenPanelId((current) =>
      current === applicationId ? null : applicationId
    );
  };

  // Explicit button inside the panel - opening it changes nothing.
  const handleMarkPreparing = async (applicationId) => {
    try {
      setMarkingPreparingId(applicationId);

      await apiRequest(`/applications/${applicationId}/status`, {
        method: "PUT",
        body: { status: "Preparing" },
      });

      await loadApplications();
    } catch (err) {
      alert(getErrorMessage(err));
    } finally {
      setMarkingPreparingId(null);
    }
  };

  // Read-only: lists applications whose saved status may be wrong.
  const loadReview = async () => {
    try {
      setReviewLoading(true);
      setReviewError("");

      setReview(
        await apiRequest("/applications/status-review")
      );
    } catch (err) {
      setReviewError(getErrorMessage(err));
    } finally {
      setReviewLoading(false);
    }
  };

  const counts = countByStatus(applications);
  const visibleApplications = filterApplications(
    applications,
    statusFilter
  );

  const handleScheduleInterview = async (
    applicationId
  ) => {
    const interviewDate =
      interviewDates[applicationId];

    if (!interviewDate) {
      alert("Please select an interview date and time.");
      return;
    }

    try {
      setSchedulingInterviewId(applicationId);

      const formattedDate =
        interviewDate.replace("T", " ") + ":00";

      await apiRequest(`/applications/${applicationId}/interview`, {
        method: "PUT",
        body: { interview_date: formattedDate },
      });

      setInterviewDates((previous) => ({
        ...previous,
        [applicationId]: "",
      }));

      await loadApplications();
    } catch (err) {
      alert(getErrorMessage(err));
    } finally {
      setSchedulingInterviewId(null);
    }
  };

  const handleSaveNotes = async (
    applicationId
  ) => {
    const notes =
      notesDrafts[applicationId];

    if (notes === undefined) {
      alert("Please enter notes first.");
      return;
    }

    try {
      setSavingNotesId(applicationId);

      await apiRequest(`/applications/${applicationId}/notes`, {
        method: "PUT",
        body: { notes },
      });

      await loadApplications();
    } catch (err) {
      alert(getErrorMessage(err));
    } finally {
      setSavingNotesId(null);
    }
  };

  const handleDeleteApplication = async (
    applicationId
  ) => {
    const confirmed = window.confirm(
      "Delete this application?"
    );

    if (!confirmed) {
      return;
    }

    try {
      setDeletingId(applicationId);

      await apiRequest(`/applications/${applicationId}`, {
        method: "DELETE",
      });

      await loadApplications();
    } catch (err) {
      // Already deleted (e.g. in another tab): just refresh the list.
      if (isHttpStatus(err, 404)) {
        await loadApplications();
        return;
      }

      alert(getErrorMessage(err));
    } finally {
      setDeletingId(null);
    }
  };

  const handleGenerateMaterials = async (
    applicationId
  ) => {
    try {
      setGeneratingMaterialsId(applicationId);

      const result = await apiRequest(
        `/applications/${applicationId}/generate-materials`,
        { method: "POST" }
      );

      setApplicationMaterials((previous) => ({
        ...previous,
        [applicationId]: result.materials,
      }));
    } catch (err) {
      alert(getErrorMessage(err));
    } finally {
      setGeneratingMaterialsId(null);
    }
  };

  return (
    <div className="page">
      <div className="page-header dashboard-page-header">
        <div>
          <h1>Applications</h1>
          <p>
            Track and manage every stage of your job
            applications.
          </p>
        </div>

        <button
          className="dashboard-refresh"
          onClick={loadApplications}
          disabled={loading}
        >
          {loading ? "Refreshing..." : "Refresh"}
        </button>
      </div>

      {error && (
        <div className="discovery-error">
          {error}
        </div>
      )}

      {applications.length > 0 && (
        <div
          className="status-filter-bar"
          role="group"
          aria-label="Filter by status"
        >
          {["All", ...STATUSES].map((status) => (
            <button
              key={status}
              className={
                statusFilter === status
                  ? "status-filter active"
                  : "status-filter"
              }
              onClick={() => setStatusFilter(status)}
              aria-pressed={statusFilter === status}
            >
              {status} ({counts[status] ?? 0})
            </button>
          ))}
        </div>
      )}

      <section className="status-review-panel">
        <div>
          <h3>Check older statuses</h3>
          <p>
            Lists applications whose saved status may be wrong -
            for example jobs an older version marked "Applied"
            just because they were moved from Discover Jobs.
            Nothing is changed automatically.
          </p>
        </div>

        <button
          className="secondary-button"
          onClick={loadReview}
          disabled={reviewLoading}
        >
          {reviewLoading ? "Checking..." : "Review Statuses"}
        </button>

        {reviewError && (
          <div className="discovery-error">{reviewError}</div>
        )}

        {review && (
          <div className="status-review-results">
            <p>
              Checked {countLabel(review.checked, "application")}:{" "}
              {review.flagged === 0
                ? "nothing to review."
                : `${review.flagged} may need a correction.`}
            </p>

            {review.items.map((item) => (
              <div
                className="status-review-item"
                key={item.application_id}
              >
                <strong>
                  #{item.application_id} {item.title} -{" "}
                  {item.company}
                </strong>{" "}
                <span className={statusClass(item.status)}>
                  {item.status}
                </span>

                <ul>
                  {item.issues.map((issue) => (
                    <li key={issue.code}>
                      {issue.message}{" "}
                      <em>{issue.suggestion}</em>
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        )}
      </section>

      {loading && applications.length === 0 ? (
        <div className="page-placeholder">
          <h2>Loading applications...</h2>
        </div>
      ) : applications.length === 0 ? (
        <div className="page-placeholder">
          <h2>No applications yet</h2>
          <p>
            Move a discovered job into Applications to start
            tracking it here. It starts as "Saved" until you mark
            it as applied.
          </p>
        </div>
      ) : visibleApplications.length === 0 ? (
        <div className="page-placeholder">
          <h2>No {statusFilter} applications</h2>
          <p>Choose another status filter to see more.</p>
        </div>
      ) : (
        <div className="applications-list">
          {visibleApplications.map((application) => (
            <article
              className="application-card"
              key={application.id}
            >
              <div className="application-card-header">
                <div>
                  <span className={statusClass(application.status)}>
                    {application.status}
                  </span>

                  <h2>{application.title}</h2>

                  <p className="company">
                    {application.company}
                  </p>

                  <p className="location">
                    {application.location ||
                      "Location not provided"}
                  </p>
                </div>

                <div className="application-match">
                  {application.match_score !== null
                    ? `${application.match_score}%`
                    : "—"}
                </div>
              </div>

              <div className="application-meta-grid">
                <div>
                  <span className="meta-label">
                    Status
                  </span>

                  <select
                    className="status-select"
                    value={application.status}
                    disabled={
                      updatingStatusId === application.id
                    }
                    onChange={(event) =>
                      handleStatusChange(
                        application.id,
                        event.target.value
                      )
                    }
                  >
                    {statusOptions(application).map((status) => (
                      <option key={status} value={status}>
                        {status}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <span className="meta-label">
                    Date Applied
                  </span>

                  <strong>
                    {application.date_applied ||
                      (isSubmitted(application)
                        ? "Not recorded"
                        : "Not applied yet")}
                  </strong>
                </div>

                <div>
                  <span className="meta-label">
                    Deadline
                  </span>

                  <strong>
                    {application.deadline || "—"}
                  </strong>
                </div>

                <div>
                  <span className="meta-label">
                    Job Link
                  </span>

                  {application.job_url ? (
                    <a
                      href={application.job_url}
                      target="_blank"
                      rel="noreferrer"
                      className="application-link"
                    >
                      Open Job
                    </a>
                  ) : (
                    <strong>—</strong>
                  )}
                </div>
              </div>

              <div className="application-lifecycle-panel">
                {canMarkAsApplied(application) ? (
                  <>
                    <p>
                      <strong>Not applied yet.</strong> Apply on
                      the employer's site, then record it here.
                    </p>

                    <input
                      type="date"
                      className="interview-input"
                      aria-label="Date applied"
                      max={todayIso()}
                      value={
                        appliedDates[application.id] || todayIso()
                      }
                      onChange={(event) =>
                        setAppliedDates((previous) => ({
                          ...previous,
                          [application.id]: event.target.value,
                        }))
                      }
                    />

                    <button
                      className="secondary-button"
                      onClick={() => togglePreparePanel(application.id)}
                      aria-expanded={openPanelId === application.id}
                    >
                      {openPanelId === application.id
                        ? "Hide Preparation"
                        : "Prepare Application"}
                    </button>

                    <button
                      className="mark-applied-button"
                      onClick={() =>
                        handleMarkApplied(application)
                      }
                      disabled={
                        markingAppliedId === application.id
                      }
                    >
                      {markingAppliedId === application.id
                        ? "Saving..."
                        : "Mark as Applied"}
                    </button>
                  </>
                ) : isSubmitted(application) ? (
                  <>
                    <p>
                      Applied on{" "}
                      <strong>
                        {application.date_applied ||
                          "an unknown date"}
                      </strong>
                    </p>

                    <input
                      type="date"
                      className="interview-input"
                      aria-label="Correct the date applied"
                      max={todayIso()}
                      value={appliedDates[application.id] || ""}
                      onChange={(event) =>
                        setAppliedDates((previous) => ({
                          ...previous,
                          [application.id]: event.target.value,
                        }))
                      }
                    />

                    <button
                      className="secondary-button"
                      onClick={() =>
                        handleCorrectDate(application)
                      }
                      disabled={
                        correctingDateId === application.id ||
                        !appliedDates[application.id]
                      }
                    >
                      {correctingDateId === application.id
                        ? "Saving..."
                        : "Correct Date"}
                    </button>
                  </>
                ) : (
                  <p>
                    {application.status} - not applied.
                  </p>
                )}
              </div>

              {openPanelId === application.id &&
                canMarkAsApplied(application) && (
                  <FormAssistancePanel
                    application={application}
                    onClose={() => setOpenPanelId(null)}
                    onMarkPreparing={() =>
                      handleMarkPreparing(application.id)
                    }
                    markingPreparing={
                      markingPreparingId === application.id
                    }
                  />
                )}

              <div className="application-workflow-grid">
                <CollapsiblePanel
                  title="Interview"
                  collapsible={narrowScreen}
                  summary={interviewSummary(
                    application,
                    interviewDates[application.id]
                  )}
                >

                  <p className="current-interview">
                    {application.interview_date
                      ? `Current: ${formatInterviewDate(
                          application.interview_date
                        )}`
                      : "No interview scheduled"}
                  </p>

                  {canMarkAsApplied(application) && (
                    <p className="analysis-caption">
                      Mark the job as applied before scheduling
                      an interview.
                    </p>
                  )}

                  <div className="interview-controls">
                    <input
                      type="datetime-local"
                      disabled={canMarkAsApplied(application)}
                      className="interview-input"
                      value={
                        interviewDates[application.id] || ""
                      }
                      onChange={(event) =>
                        setInterviewDates((previous) => ({
                          ...previous,
                          [application.id]:
                            event.target.value,
                        }))
                      }
                    />

                    <button
                      className="schedule-button"
                      onClick={() =>
                        handleScheduleInterview(
                          application.id
                        )
                      }
                      disabled={
                        schedulingInterviewId ===
                          application.id ||
                        canMarkAsApplied(application)
                      }
                    >
                      {schedulingInterviewId ===
                      application.id
                        ? "Saving..."
                        : application.interview_date
                        ? "Update Interview"
                        : "Schedule Interview"}
                    </button>
                  </div>
                </CollapsiblePanel>

                <CollapsiblePanel
                  title="Notes"
                  collapsible={narrowScreen}
                  summary={notesSummary(
                    application,
                    notesDrafts[application.id]
                  )}
                >

                  <textarea
                    className="notes-input"
                    placeholder="Add notes..."
                    value={
                      notesDrafts[application.id] !==
                      undefined
                        ? notesDrafts[application.id]
                        : application.notes || ""
                    }
                    onChange={(event) =>
                      setNotesDrafts((previous) => ({
                        ...previous,
                        [application.id]:
                          event.target.value,
                      }))
                    }
                  />

                  <button
                    className="notes-button"
                    onClick={() =>
                      handleSaveNotes(application.id)
                    }
                    disabled={
                      savingNotesId === application.id
                    }
                  >
                    {savingNotesId === application.id
                      ? "Saving..."
                      : "Save Notes"}
                  </button>
                </CollapsiblePanel>
              </div>

              <div className="application-materials-panel">
                <button
                  className="generate-materials-button"
                  onClick={() =>
                    handleGenerateMaterials(application.id)
                  }
                  disabled={
                    generatingMaterialsId === application.id
                  }
                >
                  {generatingMaterialsId === application.id
                    ? "Generating..."
                    : "Generate Application Materials"}
                </button>

                {applicationMaterials[application.id] && (
                  <div className="generated-materials">
                    <div className="generated-section">
                      <h3>Cover Letter Draft</h3>

                      <pre className="cover-letter-output">
                        {
                          applicationMaterials[
                            application.id
                          ].cover_letter
                        }
                      </pre>
                    </div>

                    <div className="generated-section">
                      <h3>Resume Suggestions</h3>

                      {applicationMaterials[
                        application.id
                      ].resume_suggestions?.length > 0 ? (
                        <ul>
                          {applicationMaterials[
                            application.id
                          ].resume_suggestions.map(
                            (suggestion, index) => (
                              <li key={index}>
                                {suggestion}
                              </li>
                            )
                          )}
                        </ul>
                      ) : (
                        <p>No resume suggestions returned.</p>
                      )}
                    </div>

                    <div className="generated-section">
                      <h3>Skills to Emphasize</h3>

                      {applicationMaterials[
                        application.id
                      ].skills_to_emphasize?.length > 0 ? (
                        <div className="analysis-skills">
                          {applicationMaterials[
                            application.id
                          ].skills_to_emphasize.map(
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
                        <p>No skills returned.</p>
                      )}
                    </div>
                  </div>
                )}
              </div>

              <div className="application-card-footer">
                <span>
                  Application #{application.id}
                </span>

                {application.analysis_job_id &&
                  onViewAnalysis && (
                    <button
                      className="view-analysis-button"
                      onClick={() =>
                        onViewAnalysis(application)
                      }
                    >
                      View AI Analysis
                    </button>
                  )}

                <button
                  className="delete-application-button"
                  onClick={() =>
                    handleDeleteApplication(
                      application.id
                    )
                  }
                  disabled={
                    deletingId === application.id
                  }
                >
                  {deletingId === application.id
                    ? "Deleting..."
                    : "Delete"}
                </button>
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}

export default ApplicationsPage;

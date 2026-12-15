import { useEffect, useState } from "react";

import {
  apiRequest,
  getErrorMessage,
  isHttpStatus,
} from "../api";
import ProfileSectionCard from "../components/profile/ProfileSectionCard";
import ResumeReviewPanel from "../components/profile/ResumeReviewPanel";
import SkillsCard from "../components/profile/SkillsCard";
import { completenessTone, keptFieldsMessage } from "../profile";
import { installBeforeUnload } from "../unsavedChanges";

installBeforeUnload();

function ProfilePage() {
  const [profile, setProfile] = useState(null);
  const [review, setReview] = useState(null);
  const [resumeFile, setResumeFile] = useState(null);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const loadReview = async () => {
    try {
      setReview(await apiRequest("/profile/resume-import"));
    } catch (err) {
      if (isHttpStatus(err, 404)) {
        setReview(null);
      } else {
        throw err;
      }
    }
  };

  // Reads only - never calls the AI.
  const loadProfile = async () => {
    try {
      setLoading(true);
      setError("");
      const data = await apiRequest("/profile");
      setProfile(data);

      if (data?.pending_resume_import) {
        await loadReview();
      } else {
        setReview(null);
      }
    } catch (err) {
      // 404 = no profile yet: the page still lets you start one.
      if (isHttpStatus(err, 404)) {
        setProfile(null);
        setReview(null);
      } else {
        setError(getErrorMessage(err));
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadProfile();
  }, []);

  const saveSection = async (section, body) => {
    const result = await apiRequest(`/profile/sections/${section}`, {
      method: "PUT",
      body,
    });
    setProfile(result.profile);
    return result;
  };

  const handleResumeUpload = async () => {
    if (!resumeFile) {
      setError("Please select a PDF resume first.");
      return;
    }

    if (
      resumeFile.type !== "application/pdf" &&
      !resumeFile.name.toLowerCase().endsWith(".pdf")
    ) {
      setError("Please select a PDF file.");
      return;
    }

    try {
      setUploading(true);
      setError("");
      setMessage("");

      const formData = new FormData();
      formData.append("file", resumeFile);

      const result = await apiRequest("/upload-resume", {
        method: "POST",
        formData,
      });

      setMessage(
        [result.message, keptFieldsMessage(result.kept_from_previous_profile)]
          .filter(Boolean)
          .join(" ")
      );

      setResumeFile(null);
      const fileInput = document.getElementById("resume-file");
      if (fileInput) {
        fileInput.value = "";
      }

      await loadProfile();
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setUploading(false);
    }
  };

  const applyReview = async (decision) => {
    const result = await apiRequest(`/profile/resume-import/${review.import_id}/apply`, {
      method: "POST",
      body: decision,
    });
    setProfile(result.profile);
    setReview(null);
    setMessage(result.message);
  };

  const discardReview = async () => {
    const result = await apiRequest(`/profile/resume-import/${review.import_id}/discard`, {
      method: "POST",
    });
    setReview(null);
    setMessage(result.message);
    await loadProfile();
  };

  const completeness = profile?.completeness;

  return (
    <div className="page profile-page">
      <div className="page-header dashboard-page-header">
        <div>
          <h1>Profile & Resume</h1>
          <p>
            Review and edit the information the AI Job Agent uses for
            matching, job search and application forms.
          </p>
        </div>

        <button className="dashboard-refresh" onClick={loadProfile} disabled={loading}>
          {loading ? "Refreshing..." : "Refresh Profile"}
        </button>
      </div>

      {message && <div className="profile-success" role="status">{message}</div>}
      {error && <div className="discovery-error" role="alert">{error}</div>}

      {review && (
        <ResumeReviewPanel
          key={review.import_id}
          review={review}
          onApply={applyReview}
          onDiscard={discardReview}
        />
      )}

      <section className="profile-overview">
        <div className="profile-completeness-card" aria-label="Profile completeness">
          <div className="profile-completeness-top">
            <h2>Profile completeness</h2>
            <strong>{completeness ? `${completeness.percent}%` : "0%"}</strong>
          </div>

          <div
            className={`profile-completeness-bar ${completenessTone(completeness?.percent || 0)}`}
            role="progressbar"
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={completeness?.percent || 0}
          >
            <span style={{ width: `${completeness?.percent || 0}%` }} />
          </div>

          {loading && !profile ? (
            <p className="profile-field-help">Loading your profile...</p>
          ) : !profile ? (
            <p className="profile-field-help">
              No profile yet. Upload a resume, or fill in the sections below.
            </p>
          ) : completeness?.missing?.length ? (
            <div className="profile-missing">
              <span>Still missing:</span>
              <ul>
                {completeness.missing.map((item) => <li key={item}>{item}</li>)}
              </ul>
            </div>
          ) : (
            <p className="profile-field-help">Everything is filled in.</p>
          )}

          <div className="profile-legend" aria-label="What the labels mean">
            <span className="profile-source-badge resume">From resume</span>
            <span className="profile-source-badge manual">Entered by you</span>
            <span className="profile-source-badge cleared">Cleared by you</span>
            <span className="profile-source-badge missing">Missing</span>
          </div>
        </div>

        <div className="resume-upload-card">
          <div className="resume-upload-icon">PDF</div>
          <h2>Resume</h2>
          <p>
            {profile?.has_resume
              ? "A resume is on file. Uploading a new one never changes your profile until you review the differences."
              : "Upload a PDF resume to fill in your profile automatically."}
          </p>

          <label htmlFor="resume-file" className="resume-file-label">
            Choose PDF Resume
          </label>

          <input
            id="resume-file"
            type="file"
            accept=".pdf,application/pdf"
            className="resume-file-input"
            onChange={(event) => {
              setResumeFile(event.target.files?.[0] || null);
              setError("");
              setMessage("");
            }}
          />

          {resumeFile && (
            <div className="selected-resume">
              <span>Selected file</span>
              <strong>{resumeFile.name}</strong>
            </div>
          )}

          <button
            className="resume-upload-button"
            onClick={handleResumeUpload}
            disabled={uploading || !resumeFile || Boolean(review)}
          >
            {uploading ? "Reading Resume..." : "Upload Resume"}
          </button>

          {review && (
            <p className="profile-field-help">Finish the review above before uploading another resume.</p>
          )}
        </div>
      </section>

      <p className="profile-privacy-note">
        Work authorization, visa sponsorship, demographic questions, salary
        and legal declarations are never stored in your profile or guessed
        from it - you answer them yourself for each application.
      </p>

      <ProfileSectionCard section="personal" profile={profile} onSave={saveSection} />
      <ProfileSectionCard section="professional" profile={profile} onSave={saveSection} />
      <SkillsCard profile={profile} onSave={saveSection} />
      <ProfileSectionCard section="preferences" profile={profile} onSave={saveSection} />
    </div>
  );
}

export default ProfilePage;

import { CheckCircle2, Circle, Eye, FileText, MapPin, Pencil, UploadCloud } from "lucide-react";

import { completenessTone, profileStage } from "../../profile";
import { currentRole, formatBytes, formatUpdated, initials, nextSteps, resumeStatus, sectionLabel } from "../../profileWorkspace";
import Button from "../ui/Button";

// The top of the page: who this profile is about and the main actions.
export function ProfileHeader({ profile, loading, onOpen }) {
  const name = profile?.name || "";
  const location = profile?.location;
  const role = currentRole(profile);
  const completeness = profile?.completeness;

  return (
    <header className="profile-header">
      <div className="profile-header-main">
        <div className="profile-avatar" aria-hidden="true">{initials(name)}</div>
        <div className="profile-header-text">
          <p className="prep-eyebrow">Profile & Resume</p>
          <h1 className="profile-name">{loading && !profile ? "Loading your profile..." : name || "Your profile"}</h1>
          {profile?.preferred_name && <p className="profile-preferred">Goes by {profile.preferred_name}</p>}
          {profile?.headline && <p className="profile-headline">{profile.headline}</p>}
          <ul className="profile-header-facts">
            {location && (
              <li>
                <MapPin size={14} aria-hidden="true" /> {location}
              </li>
            )}
            {role && <li>{role}</li>}
            {profile?.updated_at && <li>Updated {formatUpdated(profile.updated_at)}</li>}
            {completeness && <li className="profile-header-percent">Profile {completeness.percent}% complete</li>}
          </ul>
        </div>
      </div>
      <div className="profile-header-actions">
        <Button icon={Pencil} onClick={() => onOpen("personal")}>Edit profile</Button>
        <Button icon={UploadCloud} onClick={() => onOpen("resume")}>Upload resume</Button>
        {/* Only offered when there is text to preview (no unexplained
            disabled button; Upload resume is right beside it). */}
        {profile?.has_resume && (
          <Button icon={Eye} onClick={() => onOpen("resume", { preview: true })}>
            Preview resume text
          </Button>
        )}
      </div>
    </header>
  );
}

function CompletenessCard({ completeness, onOpen }) {
  const percent = completeness?.percent || 0;
  const items = completeness?.items || [];
  const optional = completeness?.optional || [];

  if (!completeness) {
    return (
      <div className="profile-overview-card profile-completeness-card">
        <h3 className="profile-block-title">Profile completeness</h3>
        <p className="profile-field-help">The checklist could not be loaded. Use Refresh to try again.</p>
      </div>
    );
  }

  return (
    <div className="profile-overview-card profile-completeness-card" aria-labelledby="completeness-title">
      <div className="profile-completeness-top">
        <h3 id="completeness-title" className="profile-block-title">Profile completeness</h3>
        <strong>{percent}%</strong>
      </div>
      <div
        className={`profile-completeness-bar ${completenessTone(percent)}`}
        role="progressbar"
        aria-labelledby="completeness-title"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={percent}
        aria-valuetext={`${completeness.completed} of ${completeness.total} items done`}
      >
        <span style={{ width: `${percent}%` }} />
      </div>
      <p className="profile-field-help">
        {completeness.completed} of {completeness.total} items. {completeness.explanation || "Each item counts the same. This is not a match score, an ATS score or a prediction of being hired."}
      </p>
      <ul className="profile-check-list" aria-label="What counts">
        {items.map((item) => (
          <li key={item.key} className={item.done ? "is-done" : "is-missing"}>
            {item.done ? <CheckCircle2 size={16} aria-hidden="true" /> : <Circle size={16} aria-hidden="true" />}
            <span className="sr-only">{item.done ? "Done: " : "Missing: "}</span>
            <span className="profile-check-text">
              {item.done ? (
                item.label
              ) : (
                <button type="button" className="profile-link-button" onClick={() => onOpen(item.section)}>
                  {item.label}
                </button>
              )}
              {item.why && <span className="profile-check-why">{item.why}</span>}
            </span>
          </li>
        ))}
      </ul>
      {optional.length > 0 && (
        <details className="profile-optional-items">
          <summary>Optional - not counted ({optional.filter((item) => item.done).length} of {optional.length} added)</summary>
          <ul className="profile-check-list">
            {optional.map((item) => (
              <li key={item.key} className={item.done ? "is-done" : "is-optional"}>
                {item.done ? <CheckCircle2 size={16} aria-hidden="true" /> : <Circle size={16} aria-hidden="true" />}
                <span className="sr-only">{item.done ? "Added: " : "Not added (optional): "}</span>
                <span className="profile-check-text">
                  {item.done ? item.label : <button type="button" className="profile-link-button" onClick={() => onOpen(item.section)}>{item.label}</button>}
                </span>
              </li>
            ))}
          </ul>
        </details>
      )}
    </div>
  );
}

function ProfileOverview({ profile, emptyCompleteness = null, loading, review, onOpen }) {
  if (loading && !profile) {
    return (
      <section className="profile-section-card" aria-busy="true">
        <h2 className="profile-section-title">Overview</h2>
        <p className="profile-field-help">Loading your profile...</p>
      </section>
    );
  }

  // Without a profile: the same criteria, all still to do (0 of 11).
  const completeness = profile ? profile.completeness : emptyCompleteness;
  const stage = profileStage({ profile, completeness });
  const steps = nextSteps(completeness);
  const resume = profile?.resume;
  const status = resumeStatus(resume);
  const counts = [
    ["education", "Education", profile?.education_entries?.length || 0],
    ["experience", "Experience", profile?.experience_entries?.length || 0],
    ["projects", "Projects", profile?.project_entries?.length || 0],
    ["skills", "Skills", profile?.skills?.length || 0],
    ["certifications", "Certifications", profile?.certification_entries?.length || 0],
  ];

  return (
    <section className="profile-section-card" aria-labelledby="overview-title">
      <header className="profile-section-header">
        <div>
          <h2 id="overview-title" className="profile-section-title" tabIndex={-1}>
            Overview
          </h2>
          <p>Where your profile stands. Opening this page only reads - it changes nothing and uses no AI.</p>
        </div>
      </header>

      {stage === "empty" && (
        <div className="profile-empty profile-empty-start">
          <p>
            <strong>Let's set up your profile.</strong> Upload a PDF resume to fill in what it can, or complete it by hand.
            You can review and edit everything afterwards.
          </p>
          <div className="empty-actions">
            <Button variant="primary" icon={UploadCloud} onClick={() => onOpen("resume")}>Upload resume</Button>
            <Button icon={Pencil} onClick={() => onOpen("personal")}>Complete manually</Button>
          </div>
        </div>
      )}

      {review && (
        <p className="detail-notice tone-warning">
          A new resume is waiting for your review.{" "}
          <button type="button" className="profile-link-button" onClick={() => onOpen("resume")}>Review it now</button>
        </p>
      )}

      <div className="profile-overview-grid">
        <CompletenessCard completeness={completeness} onOpen={onOpen} />

        <div className="profile-overview-side">
          <div className="profile-overview-card">
            <h3 className="profile-block-title">Next steps</h3>
            {steps.length ? (
              <ol className="profile-steps">
                {steps.map((step) => (
                  <li key={step.key}>
                    <button type="button" className="profile-link-button" onClick={() => onOpen(step.section)}>
                      Add {step.label.toLowerCase()}
                    </button>
                    <span className="profile-muted"> · {sectionLabel(step.section)}</span>
                  </li>
                ))}
              </ol>
            ) : stage === "complete" ? (
              <p className="profile-field-help">Everything that counts is filled in. Keep it current as you finish projects and courses.</p>
            ) : (
              <p className="profile-field-help">Next steps appear here once the checklist loads.</p>
            )}
          </div>

          <div className="profile-overview-card">
            <h3 className="profile-block-title">
              <FileText size={16} aria-hidden="true" /> Active resume
            </h3>
            {resume?.has_text ? (
              <dl className="app-facts">
                <div className="app-fact">
                  <dt>File</dt>
                  <dd className="profile-break">{resume.filename || "Name not recorded"}</dd>
                </div>
                <div className="app-fact">
                  <dt>Uploaded</dt>
                  <dd>{formatUpdated(resume.uploaded_at) || "Not recorded"}{resume.file_size ? ` · ${formatBytes(resume.file_size)}` : ""}</dd>
                </div>
                <div className="app-fact">
                  <dt>Text</dt>
                  <dd>
                    <span className={`profile-status tone-${status.tone}`}>{status.label}</span>
                  </dd>
                </div>
              </dl>
            ) : (
              <p className="profile-muted">No resume on file.</p>
            )}
            <Button size="sm" onClick={() => onOpen("resume")}>{resume?.has_text ? "Manage resume" : "Upload resume"}</Button>
          </div>

          {profile && (
          <div className="profile-overview-card">
            <h3 className="profile-block-title">In your profile</h3>
            <ul className="profile-count-list">
              {counts.map(([section, label, count]) => (
                <li key={section}>
                  <button type="button" className="profile-link-button" onClick={() => onOpen(section)}>{label}</button>
                  <strong>{count}</strong>
                </li>
              ))}
            </ul>
          </div>
          )}
        </div>
      </div>
    </section>
  );
}

export default ProfileOverview;

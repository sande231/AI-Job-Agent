import { AlertCircle, Pencil, UploadCloud } from "lucide-react";

import { completenessTone } from "../../profile";
import Button from "../ui/Button";
import EmptyState from "../ui/EmptyState";

const MAX_MISSING = 4;

// A meter for the profile's completeness and what is still missing. The
// numbers come from the backend (GET /profile, or GET /profile/completeness
// when there is no profile yet), the same calculation the Profile page
// uses. onOpenProfile(section) opens the Profile page, optionally at a
// section.
function ProfileCompletenessWidget({ completeness, missingProfile, error, onOpenProfile }) {
  if (error || (!missingProfile && !completeness)) {
    return (
      <EmptyState compact tone="error" icon={AlertCircle} title="Profile not available" description={error || "Try again later."} />
    );
  }

  const percent = completeness?.percent || 0;
  const missing = completeness?.missing || [];
  const completed = completeness?.completed || 0;
  const total = completeness?.total || 0;
  const shown = missing.slice(0, MAX_MISSING);
  // Never a success message without a profile or without criteria.
  const complete = !missingProfile && total > 0 && completed >= total;

  return (
    <div className="completeness">
      <div className="completeness-top">
        <span className="completeness-value">{percent}%</span>
        {total > 0 && (
          <span className="completeness-count">
            {completed} of {total} items
          </span>
        )}
      </div>
      <div
        className={`meter tone-${completenessTone(percent)}`}
        role="progressbar"
        aria-label="Profile completeness"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={percent}
        aria-valuetext={total > 0 ? `${completed} of ${total} items` : `${percent}%`}
      >
        <span className="meter-fill" style={{ width: `${percent}%` }} />
      </div>
      {missingProfile ? (
        <>
          <p className="completeness-note">
            Let's set up your profile. Upload a PDF resume to fill in what it can, or complete it by hand.
          </p>
          <div className="completeness-actions">
            <Button variant="primary" size="sm" icon={UploadCloud} onClick={() => onOpenProfile("resume")}>
              Upload resume
            </Button>
            <Button variant="secondary" size="sm" icon={Pencil} onClick={() => onOpenProfile("personal")}>
              Complete manually
            </Button>
          </div>
        </>
      ) : (
        <>
          {complete ? (
            <p className="completeness-note">Your profile is complete.</p>
          ) : (
            shown.length > 0 && (
              <div className="completeness-missing">
                <span className="completeness-note">Still missing:</span>
                <ul className="chip-list">
                  {shown.map((item) => (
                    <li key={item} className="chip">
                      {item}
                    </li>
                  ))}
                  {missing.length > shown.length && <li className="chip is-more">+{missing.length - shown.length} more</li>}
                </ul>
              </div>
            )
          )}
          <Button variant="secondary" size="sm" onClick={() => onOpenProfile()} className="completeness-action">
            {complete ? "View profile" : "Complete profile"}
          </Button>
        </>
      )}
    </div>
  );
}

export default ProfileCompletenessWidget;

import { AlertCircle, FileUp } from "lucide-react";

import { completenessTone } from "../../profile";
import Button from "../ui/Button";
import EmptyState from "../ui/EmptyState";

const MAX_MISSING = 4;

// A meter for the profile's completeness (from GET /profile) and what is
// still missing.
function ProfileCompletenessWidget({ completeness, missingProfile, error, onOpenProfile }) {
  if (missingProfile) {
    return (
      <EmptyState
        compact
        icon={FileUp}
        title="No profile yet"
        description="Upload your resume to get job matches and application help."
        action={
          <Button variant="primary" size="sm" onClick={onOpenProfile}>
            Upload resume
          </Button>
        }
      />
    );
  }

  if (error || !completeness) {
    return (
      <EmptyState compact tone="error" icon={AlertCircle} title="Profile not available" description={error || "Try again later."} />
    );
  }

  const { percent, missing, completed, total } = completeness;
  const shown = missing.slice(0, MAX_MISSING);

  return (
    <div className="completeness">
      <div className="completeness-top">
        <span className="completeness-value">{percent}%</span>
        <span className="completeness-count">
          {completed} of {total} items
        </span>
      </div>
      <div
        className={`meter tone-${completenessTone(percent)}`}
        role="progressbar"
        aria-label="Profile completeness"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={percent}
      >
        <span className="meter-fill" style={{ width: `${percent}%` }} />
      </div>
      {missing.length === 0 ? (
        <p className="completeness-note">Your profile is complete.</p>
      ) : (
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
      )}
      <Button variant="secondary" size="sm" onClick={onOpenProfile} className="completeness-action">
        {missing.length === 0 ? "View profile" : "Complete profile"}
      </Button>
    </div>
  );
}

export default ProfileCompletenessWidget;

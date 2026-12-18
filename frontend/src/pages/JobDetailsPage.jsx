import { ArrowLeft, FileQuestion } from "lucide-react";

import SavedJobDetails from "../components/discover/SavedJobDetails";
import Button from "../components/ui/Button";
import EmptyState from "../components/ui/EmptyState";

// A saved job's details on their own page - opened from the Dashboard
// ("View" on a recommended job) or from Applications ("View AI
// Analysis"). Same panel as Discover Jobs. Opening it only reads the
// saved analysis; nothing is analyzed until the user asks.
function JobDetailsPage({
  job,
  onBack,
  backLabel = "Back to Discover Jobs",
  // false when opened from Applications (the job is already there).
  allowSave = true,
  onNavigate = () => {},
  onOpenInterviewPrep,
}) {
  if (!job?.id) {
    return (
      <div className="job-details-page">
        <EmptyState
          icon={FileQuestion}
          title="No job selected"
          description="Open a job from Discover Jobs, the Dashboard or Applications."
          action={
            <Button variant="secondary" icon={ArrowLeft} onClick={onBack}>
              {backLabel}
            </Button>
          }
        />
      </div>
    );
  }

  return (
    <div className="job-details-page">
      <SavedJobDetails
        key={job.id}
        job={job}
        allowSave={allowSave}
        onBack={onBack}
        backLabel={backLabel}
        onViewApplication={() => onNavigate("applications")}
        onEditPreferences={() => onNavigate("profile")}
        onOpenInterviews={onOpenInterviewPrep}
      />
    </div>
  );
}

export default JobDetailsPage;

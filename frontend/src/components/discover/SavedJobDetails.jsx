import { AlertCircle } from "lucide-react";

import { useSavedJob } from "../../useSavedJob";
import Button from "../ui/Button";
import EmptyState from "../ui/EmptyState";
import JobDetailsPanel, { JobDetailsSkeleton } from "./JobDetailsPanel";

const IN_APPLICATIONS = ["Saved", "Applied"];
// Every job Discover Jobs keeps may be saved - also one that needs a look
// or is a Low match: the user decides.
const SAVABLE = ["Discovered", "Review", "Needs review", "Low match"];

// A saved (discovered) job in the details panel. Render with
// key={job.id} so every job starts fresh (see useSavedJob).
function SavedJobDetails({
  job,
  allowSave = true,
  onUpdated,
  onSaved,
  onRemoved,
  onViewApplication,
  onBack,
  backLabel,
  onEditPreferences,
  onOpenInterviews,
  onDuplicatesChanged,
  duplicateDone,
}) {
  const state = useSavedJob(job, { onUpdated, onSaved, onRemoved });
  const current = state.job;

  // Wait for the job's details, not for a title: a posting may have an
  // empty title, and it must still open (shown as "Untitled position").
  // Phase 4D: a compact list row has only what its card needs; the details
  // wait for the job's full record (one request, as before).
  if (current?.title === undefined || (current?._compact && (state.loading || state.loadError))) {
    if (state.loadError) {
      return (
        <div className="jd">
          <EmptyState
            tone="error"
            icon={AlertCircle}
            title="Could not load this job"
            description={state.loadError}
            action={onBack && <Button onClick={onBack}>{backLabel}</Button>}
          />
        </div>
      );
    }

    return <JobDetailsSkeleton />;
  }

  // A job already in Applications shows that instead of a save button.
  const save =
    !state.save.result && IN_APPLICATIONS.includes(current.status)
      ? { ...state.save, result: { already: true, applicationId: null, message: "This job is already in Applications." } }
      : state.save;

  return (
    <JobDetailsPanel
      job={current}
      tab="recommended"
      loadError={state.loadError}
      save={save}
      canSave={allowSave && SAVABLE.includes(current.status)}
      onViewApplication={onViewApplication}
      onBack={onBack}
      backLabel={backLabel}
      onEditPreferences={onEditPreferences}
      onOpenInterviews={onOpenInterviews}
      onDuplicatesChanged={onDuplicatesChanged}
      duplicateDone={duplicateDone}
    />
  );
}

export default SavedJobDetails;

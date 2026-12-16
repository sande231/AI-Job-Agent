import { useId, useState } from "react";

import { appliedDateError, todayIso } from "../../applications";
import ConfirmDialog from "../ui/ConfirmDialog";

// "Mark as Applied": the user confirms they applied themselves and picks
// the date. Nothing is submitted from this app. The date is checked the
// same way the server checks it (no future dates, a real date).
function MarkAppliedDialog({ application, busy, error, onConfirm, onCancel }) {
  const [date, setDate] = useState(() => todayIso());
  const [touched, setTouched] = useState(false);
  const inputId = useId();
  const hintId = useId();
  const dateError = appliedDateError(date);

  return (
    <ConfirmDialog
      open
      title="Mark as applied?"
      message={`Only do this after you have submitted "${application.title || "this application"}" at ${
        application.company || "the employer"
      } yourself. Nothing is sent from this app - this only updates your tracker.`}
      confirmLabel="Mark as Applied"
      busy={busy}
      confirmDisabled={Boolean(dateError)}
      error={error}
      onConfirm={() => {
        setTouched(true);
        if (!dateError) onConfirm(date);
      }}
      onCancel={onCancel}
    >
      <div className="field">
        <label className="field-label" htmlFor={inputId}>
          Date you applied
        </label>
        <input
          id={inputId}
          type="date"
          className="field-input"
          value={date}
          max={todayIso()}
          min="2000-01-01"
          aria-invalid={Boolean(dateError) || undefined}
          aria-describedby={hintId}
          onChange={(event) => {
            setTouched(true);
            setDate(event.target.value);
          }}
        />
        <p id={hintId} className={dateError && touched ? "field-error" : "field-hint"} role={dateError && touched ? "alert" : undefined}>
          {dateError && touched ? dateError : "Today by default. Pick the real date if you applied earlier."}
        </p>
      </div>
    </ConfirmDialog>
  );
}

export default MarkAppliedDialog;

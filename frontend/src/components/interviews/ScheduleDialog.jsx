import { useEffect, useId, useMemo, useRef, useState } from "react";
import { AlertTriangle, Info, X } from "lucide-react";

import {
  DATE_FIELDS,
  INTERVIEW_TYPES,
  LIMITS,
  applicationMoment,
  formatWhen,
  localZone,
  rescheduleSummary,
  scheduleErrors,
  schedulePayload,
  schedulableOptions,
  statusChangeNotice,
} from "../../interviews";
import { registerUnsaved } from "../../unsavedChanges";
import { useDialogFocus } from "../../useDialogFocus";
import Button from "../ui/Button";
import ConfirmDialog from "../ui/ConfirmDialog";

function zoneOptions(current) {
  let zones = [];
  try {
    zones = Intl.supportedValuesOf("timeZone");
  } catch {
    zones = [];
  }
  const local = localZone();
  return [...new Set([local, current, ...zones].filter(Boolean))];
}

function Field({ id, label, error, warning, hint, children, wide = false }) {
  const message = error || warning || hint;
  return (
    <div className={`field${wide ? " is-wide" : ""}`}>
      <label className="field-label" htmlFor={id}>
        {label}
      </label>
      {children}
      {message && (
        <p id={`${id}-msg`} className={error ? "field-error" : warning ? "field-warning" : "field-hint"}>
          {message}
        </p>
      )}
    </div>
  );
}

const describedBy = (id, has) => (has ? `${id}-msg` : undefined);

// Schedule a new interview, add details to a date saved without them, or
// edit/reschedule a round. Before saving:
// - a status change (e.g. Applied -> Interview) is explained and confirmed;
// - a new date or time is shown "from -> to" and confirmed;
// - an older date without details is kept or replaced only when chosen.
// Nothing is sent to anyone and no calendar event is created. The text
// typed stays in the form when saving fails.
function ScheduleDialog({ mode, initial, round = null, application = null, schedulable = [], now, onSubmit, onClose }) {
  const panelRef = useRef(null);
  const id = useId();
  const [form, setForm] = useState(initial);
  const [shown, setShown] = useState({});
  const [state, setState] = useState({ busy: false, error: "", code: "" });
  const [confirming, setConfirming] = useState(null);
  const [existingChoice, setExistingChoice] = useState("");
  const [discardAsk, setDiscardAsk] = useState(false);
  const zone = localZone();
  const zones = useMemo(() => zoneOptions(initial.timeZone), [initial.timeZone]);
  const dirty = JSON.stringify(form) !== JSON.stringify(initial);

  const options = schedulableOptions(schedulable);
  // A phone's select cannot show a long title in full: say it below.
  const chosenOption = options.find((option) => String(option.id) === String(form.applicationId));
  const chosen = mode === "create" ? schedulable.find((entry) => String(entry.id) === String(form.applicationId)) || null : application;
  const statusNotice = mode === "edit" ? "" : statusChangeNotice(chosen);
  const creating = mode !== "edit";
  const legacyMoment = creating && chosen ? applicationMoment(chosen.interview_date) : null;
  const askExisting = creating && (state.code === "existing_interview_date" || state.code === "existing_date_unreadable");

  const { errors, warnings } = scheduleErrors(form, { now, zone, requireApplication: mode === "create" });
  const visibleErrors = Object.fromEntries(Object.entries(errors).filter(([key]) => shown[key] || shown.all));

  useEffect(() => registerUnsaved("interview-schedule", () => dirty), [dirty]);

  const close = () => {
    if (state.busy) return;
    if (dirty) setDiscardAsk(true);
    else onClose();
  };
  useDialogFocus(true, panelRef, close);

  const set = (key) => (event) => {
    const value = event.target.type === "checkbox" ? event.target.checked : event.target.value;
    setForm((current) => ({ ...current, [key]: value }));
    setShown((current) => ({ ...current, [key]: true }));
    if (key === "applicationId") {
      setExistingChoice("");
      setState({ busy: false, error: "", code: "" });
    }
  };

  const save = async (extra = {}) => {
    setConfirming(null);
    setState({ busy: true, error: "", code: "" });
    const payload = mode === "edit" ? schedulePayload(form, { zone, fields: changedFields() }) : schedulePayload(form, { zone });
    const result = await onSubmit({ ...payload, ...extra }, form.applicationId);
    if (result.ok) {
      setState({ busy: false, error: "", code: "" });
      onClose({ saved: true });
      return;
    }
    if (result.code === "status_change_confirmation_required") {
      setState({ busy: false, error: "", code: "" });
      setConfirming({ kind: "status" });
      return;
    }
    setState({ busy: false, error: result.error, code: result.code });
  };

  // Only what changed is sent when editing.
  function changedFields() {
    const before = schedulePayload(initial, { zone });
    const after = schedulePayload(form, { zone });
    const changed = Object.keys(after).filter((key) => JSON.stringify(before[key]) !== JSON.stringify(after[key]));
    return changed.some((key) => DATE_FIELDS.includes(key)) ? [...new Set([...changed, ...DATE_FIELDS])] : changed;
  }

  const submit = (event) => {
    event.preventDefault();
    setShown({ all: true });
    if (Object.keys(errors).length || state.busy) {
      panelRef.current?.querySelector("[aria-invalid='true']")?.focus();
      return;
    }
    if (askExisting && !existingChoice) {
      setState((current) => ({ ...current, error: "Choose what to do with the date already saved on this application." }));
      return;
    }
    const extra = creating ? { existing_date: existingChoice || undefined } : {};

    if (mode === "edit") {
      const fields = changedFields();
      if (!fields.length) {
        onClose();
        return;
      }
      if (fields.some((key) => DATE_FIELDS.includes(key))) {
        const summary = rescheduleSummary(round, form, { now, zone });
        if (summary.changed) {
          setConfirming({ kind: "reschedule", summary });
          return;
        }
      }
      save();
      return;
    }

    if (statusNotice) {
      setConfirming({ kind: "status", extra });
      return;
    }
    save({ ...extra, confirm_status_change: false });
  };

  const title = mode === "edit" ? "Edit interview" : mode === "details" ? "Add interview details" : "Schedule interview";
  const input = (key, extra = {}) => ({
    id: `${id}-${key}`,
    value: form[key],
    onChange: set(key),
    className: "field-input",
    "aria-invalid": visibleErrors[key] ? true : undefined,
    "aria-describedby": describedBy(`${id}-${key}`, visibleErrors[key] || warnings[key] || extra.hint),
    ...extra.attrs,
  });

  return (
    <div className="filter-drawer-root">
      <div className="filter-drawer-backdrop" aria-hidden="true" onClick={close} />
      <form ref={panelRef} className="filter-drawer add-drawer iv-schedule" role="dialog" aria-modal="true" aria-labelledby={`${id}-heading`} tabIndex={-1} onSubmit={submit} noValidate>
        <div className="filter-drawer-header">
          <h2 id={`${id}-heading`}>{title}</h2>
          <Button variant="ghost" size="sm" iconOnly icon={X} onClick={close} disabled={state.busy}>
            Close
          </Button>
        </div>

        <div className="filter-drawer-body add-fields iv-schedule-fields">
          <p className="detail-notice tone-info">
            <Info size={16} aria-hidden="true" />
            Saved in this app only. No email, invitation or calendar event is sent or created.
          </p>

          {mode === "create" ? (
            <Field id={`${id}-applicationId`} label="Application" error={visibleErrors.applicationId} hint={chosenOption ? `Selected: ${chosenOption.label} (${chosenOption.status})` : options.length ? "Only applications you have submitted are listed." : ""}>
              <select {...input("applicationId", { hint: true })} data-autofocus>
                <option value="">Choose an application</option>
                {options.map((option) => (
                  <option key={option.id} value={option.id}>
                    {option.label} ({option.status})
                  </option>
                ))}
              </select>
            </Field>
          ) : (
            <p className="iv-schedule-for">
              <span className="field-label">Application</span>
              {application?.company || "Company not provided"} - {application?.title || "Untitled position"}
            </p>
          )}

          {statusNotice && (
            <p className="detail-notice tone-warning" role="note">
              <AlertTriangle size={16} aria-hidden="true" />
              {statusNotice}
            </p>
          )}

          {mode === "create" && legacyMoment && !askExisting && (
            <p className="detail-notice tone-info">
              <Info size={16} aria-hidden="true" />
              This application already has an interview date saved without details: {formatWhen(legacyMoment, now)}.
            </p>
          )}

          <fieldset className="iv-when-fields">
            <legend className="field-label">When</legend>
            <label className="filter-option is-wide">
              <input type="checkbox" checked={form.noDate} onChange={set("noDate")} />
              Date not scheduled yet
            </label>
            {!form.noDate && (
              <div className="iv-when-grid">
                <Field id={`${id}-date`} label="Date" error={visibleErrors.date} warning={warnings.date}>
                  <input type="date" min="2000-01-01" max="2100-12-31" {...input("date")} />
                </Field>
                <Field id={`${id}-time`} label="Start time" error={visibleErrors.time} warning={warnings.time}>
                  <input type="time" disabled={form.noTime} {...input("time")} />
                </Field>
                <label className="filter-option is-wide">
                  <input type="checkbox" checked={form.noTime} onChange={set("noTime")} />
                  Time not known yet (no time is shown or guessed)
                </label>
                {!form.noTime && (
                  <Field id={`${id}-timeZone`} label="Time zone" error={visibleErrors.timeZone} hint={`The time as the employer gave it. Shown to you in your time (${zone || "this device's time"}).`} wide>
                    <select {...input("timeZone", { hint: true })}>
                      <option value="">My time zone{zone ? ` (${zone.replace(/_/g, " ")})` : ""}</option>
                      {zones.filter((name) => name !== zone).map((name) => (
                        <option key={name} value={name}>
                          {name.replace(/_/g, " ")}
                        </option>
                      ))}
                    </select>
                  </Field>
                )}
              </div>
            )}
          </fieldset>

          <div className="iv-schedule-grid">
            <Field id={`${id}-interviewType`} label="Interview type">
              <select {...input("interviewType")}>
                {INTERVIEW_TYPES.map((type) => (
                  <option key={type.id} value={type.id}>
                    {type.label}
                  </option>
                ))}
              </select>
            </Field>
            <Field id={`${id}-duration`} label="Length in minutes (optional)" error={visibleErrors.duration}>
              <input type="number" inputMode="numeric" min="5" max="600" step="5" {...input("duration")} />
            </Field>
          </div>
          <Field id={`${id}-roundLabel`} label="Round name (optional)" error={visibleErrors.roundLabel} hint="For example: Recruiter call, Final round.">
            <input type="text" maxLength={LIMITS.round_label} {...input("roundLabel", { hint: true })} />
          </Field>
          <Field id={`${id}-location`} label="Location or phone details (optional)" error={visibleErrors.location}>
            <input type="text" maxLength={LIMITS.location} {...input("location")} />
          </Field>
          <Field id={`${id}-meetingLink`} label="Meeting link (optional)" error={visibleErrors.meetingLink} hint="Paste it from the employer's message. Links are never created or opened automatically.">
            <input type="url" inputMode="url" maxLength={LIMITS.meeting_link} placeholder="https://" {...input("meetingLink", { hint: true })} />
          </Field>
          <Field id={`${id}-interviewerDetails`} label="Interviewers (optional)" error={visibleErrors.interviewerDetails}>
            <textarea rows={2} maxLength={LIMITS.interviewer_details} {...input("interviewerDetails")} />
          </Field>
          <Field id={`${id}-notes`} label="Notes (optional)" error={visibleErrors.notes} hint={`${form.notes.length} / ${LIMITS.notes} characters. Private: never sent to the AI.`}>
            <textarea rows={4} maxLength={LIMITS.notes} {...input("notes", { hint: true })} />
          </Field>

          {askExisting && (
            <fieldset className="iv-existing" aria-describedby={`${id}-existing-text`}>
              <legend className="field-label">The date already saved on this application</legend>
              <p id={`${id}-existing-text`} className="detail-muted">
                {formatWhen(legacyMoment, now)}. Keep it as its own earlier interview round, or replace it with this interview?
              </p>
              <label className={`filter-option is-wide${existingChoice === "keep" ? " is-checked" : ""}`}>
                <input type="radio" name={`${id}-existing`} value="keep" checked={existingChoice === "keep"} disabled={state.code === "existing_date_unreadable"} onChange={() => setExistingChoice("keep")} />
                Keep it as a separate round
              </label>
              <label className={`filter-option is-wide${existingChoice === "replace" ? " is-checked" : ""}`}>
                <input type="radio" name={`${id}-existing`} value="replace" checked={existingChoice === "replace"} onChange={() => setExistingChoice("replace")} />
                Replace it with this interview
              </label>
            </fieldset>
          )}

          {state.error && (
            <p className="detail-notice tone-error" role="alert">
              <AlertTriangle size={16} aria-hidden="true" />
              {state.error}
              {state.code && state.code !== "existing_interview_date" && " Your entries are still here."}
            </p>
          )}
        </div>

        <div className="filter-drawer-footer">
          <Button variant="ghost" onClick={close} disabled={state.busy}>
            Cancel
          </Button>
          <Button variant="primary" type="submit" disabled={state.busy}>
            {state.busy ? "Saving..." : mode === "edit" ? "Save changes" : "Save interview"}
          </Button>
        </div>
      </form>

      <ConfirmDialog
        open={confirming?.kind === "status"}
        title={`Move to Interview?`}
        message={`${statusNotice} The applied date stays as it is.`}
        confirmLabel="Move to Interview and save"
        onConfirm={() => save({ ...(confirming?.extra || {}), confirm_status_change: true })}
        onCancel={() => setConfirming(null)}
      />
      <ConfirmDialog
        open={confirming?.kind === "reschedule"}
        title="Reschedule this interview?"
        message="The earlier date is kept in this interview's history. Nobody is notified."
        confirmLabel="Reschedule"
        onConfirm={() => save()}
        onCancel={() => setConfirming(null)}
      >
        {confirming?.summary && (
          <dl className="iv-change">
            <div>
              <dt>From</dt>
              <dd>{confirming.summary.before}</dd>
            </div>
            <div>
              <dt>To</dt>
              <dd>{confirming.summary.after}</dd>
            </div>
          </dl>
        )}
      </ConfirmDialog>
      <ConfirmDialog
        open={discardAsk}
        title="Discard your changes?"
        message="What you typed in this form has not been saved."
        confirmLabel="Discard changes"
        cancelLabel="Keep editing"
        tone="danger"
        onConfirm={() => {
          setDiscardAsk(false);
          onClose();
        }}
        onCancel={() => setDiscardAsk(false)}
      />
    </div>
  );
}

export default ScheduleDialog;

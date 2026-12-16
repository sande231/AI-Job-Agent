import { useId, useRef, useState } from "react";
import { AlertTriangle, X } from "lucide-react";

import { findDuplicate, newApplicationErrors } from "../../applications";
import { useDialogFocus } from "../../useDialogFocus";
import Button from "../ui/Button";

const EMPTY = { title: "", company: "", location: "", job_url: "", deadline: "", description: "" };

function Field({ id, label, error, hint, required, children }) {
  return (
    <div className="field">
      <label className="field-label" htmlFor={id}>
        {label}
        {required && <span className="field-required"> (required)</span>}
      </label>
      {children}
      {error ? (
        <p id={`${id}-msg`} className="field-error">
          {error}
        </p>
      ) : (
        hint && (
          <p id={`${id}-msg`} className="field-hint">
            {hint}
          </p>
        )
      )}
    </div>
  );
}

// Add an application by hand. It is always created as "Saved" with no
// applied date and no match score (nothing is guessed). A record with
// the same link, or the same position, company and location, is pointed
// out before anything is added.
function AddApplicationDialog({ applications, onCreate, onClose }) {
  const panelRef = useRef(null);
  const id = useId();
  const [values, setValues] = useState(EMPTY);
  const [errors, setErrors] = useState({});
  const [state, setState] = useState({ busy: false, error: "" });
  const [duplicateOk, setDuplicateOk] = useState(false);
  useDialogFocus(true, panelRef, () => {
    if (!state.busy) onClose();
  });

  const duplicate = findDuplicate(applications, values);
  const set = (key) => (event) => {
    setValues((current) => ({ ...current, [key]: event.target.value }));
    setErrors((current) => ({ ...current, [key]: undefined }));
    setDuplicateOk(false);
  };

  const submit = async (event) => {
    event.preventDefault();
    const found = newApplicationErrors(values);
    setErrors(found);

    if (Object.keys(found).length || (duplicate && !duplicateOk) || state.busy) {
      return;
    }

    setState({ busy: true, error: "" });
    const result = await onCreate(values);

    if (result.ok) {
      onClose();
    } else {
      setState({ busy: false, error: result.error });
    }
  };

  const input = (key, props = {}) => (
    <input
      id={`${id}-${key}`}
      className="field-input"
      value={values[key]}
      onChange={set(key)}
      aria-invalid={errors[key] ? true : undefined}
      aria-describedby={`${id}-${key}-msg`}
      {...props}
    />
  );

  return (
    <div className="filter-drawer-root">
      <div className="filter-drawer-backdrop" aria-hidden="true" onClick={state.busy ? undefined : onClose} />
      <form ref={panelRef} className="filter-drawer add-drawer" role="dialog" aria-modal="true" aria-labelledby={`${id}-heading`} tabIndex={-1} onSubmit={submit} noValidate>
        <div className="filter-drawer-header">
          <h2 id={`${id}-heading`}>Add application</h2>
          <Button variant="ghost" size="sm" iconOnly icon={X} onClick={onClose} disabled={state.busy}>
            Close
          </Button>
        </div>
        <div className="filter-drawer-body add-fields">
          <p className="detail-muted">Added as Saved. Use Mark as Applied after you apply on the employer&apos;s site.</p>
          <Field id={`${id}-title`} label="Position" required error={errors.title}>
            {input("title", { autoComplete: "off", "data-autofocus": true })}
          </Field>
          <Field id={`${id}-company`} label="Company" required error={errors.company}>
            {input("company", { autoComplete: "organization" })}
          </Field>
          <Field id={`${id}-location`} label="Location" hint="Optional">
            {input("location", { autoComplete: "off" })}
          </Field>
          <Field id={`${id}-job_url`} label="Link to the posting" hint="Optional - opened only when you click it" error={errors.job_url}>
            {input("job_url", { type: "url", inputMode: "url", placeholder: "https://" })}
          </Field>
          <Field id={`${id}-deadline`} label="Application deadline" hint="Optional - only if the posting states one" error={errors.deadline}>
            {input("deadline", { type: "date" })}
          </Field>
          <Field id={`${id}-description`} label="Description" hint="Optional - paste the job description to keep it with the record">
            <textarea
              id={`${id}-description`}
              className="field-input"
              rows={4}
              value={values.description}
              onChange={set("description")}
              aria-describedby={`${id}-description-msg`}
            />
          </Field>

          {duplicate && (
            <div className="detail-notice tone-warning" role="alert">
              <AlertTriangle size={16} aria-hidden="true" />
              <div>
                <strong>This looks like one you already track:</strong> {duplicate.title || "Untitled position"} at{" "}
                {duplicate.company || "an unnamed company"} ({duplicate.status}).
                <label className="add-duplicate-ok">
                  <input type="checkbox" checked={duplicateOk} onChange={(event) => setDuplicateOk(event.target.checked)} /> Add it anyway
                </label>
              </div>
            </div>
          )}

          {state.error && (
            <p className="detail-notice tone-error" role="alert">
              <AlertTriangle size={16} aria-hidden="true" />
              {state.error}
            </p>
          )}
        </div>
        <div className="filter-drawer-footer">
          <Button variant="ghost" onClick={onClose} disabled={state.busy}>
            Cancel
          </Button>
          <Button variant="primary" type="submit" disabled={state.busy || (duplicate && !duplicateOk)}>
            {state.busy ? "Adding..." : "Add as Saved"}
          </Button>
        </div>
      </form>
    </div>
  );
}

export default AddApplicationDialog;

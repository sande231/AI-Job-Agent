import { useId, useState } from "react";
import { Ban, CheckCircle2, Clock, Globe2 } from "lucide-react";

import { formatWhen, hasPassed, originalZoneText, outcomeLabel, OUTCOMES, prepProgress, relativeText } from "../../interviews";

// Preparation progress (checklist tasks done). Never an outcome or a score.
export function PrepMeter({ item, compact = false }) {
  const progress = prepProgress(item);
  const text = progress.known ? `${progress.done} of ${progress.total} prep tasks` : "Prep not started";

  return (
    <span className={`iv-prep${compact ? " is-compact" : ""}`} title="Interview preparation checklist">
      <span
        className="iv-prep-track"
        role="progressbar"
        aria-label="Interview preparation"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={progress.percent}
        aria-valuetext={progress.known ? `${progress.done} of ${progress.total} preparation tasks done` : "Preparation not started"}
      >
        <span className="iv-prep-fill" style={{ width: `${progress.percent}%` }} />
      </span>
      <span className="iv-prep-text">{text}</span>
    </span>
  );
}

// Round state and recorded outcome. A past interview without an outcome
// is shown as such - it is never called completed.
export function StateBadge({ item, now }) {
  if (item.state === "cancelled") {
    return (
      <span className="status-badge tone-neutral">
        <Ban size={12} aria-hidden="true" /> Cancelled
      </span>
    );
  }

  if (item.state === "completed") {
    const outcome = OUTCOMES.find((entry) => entry.id === item.outcome);
    return (
      <span className={`status-badge tone-${outcome?.tone || "success"}`}>
        <CheckCircle2 size={12} aria-hidden="true" /> {outcome ? outcomeLabel(item.outcome) : "Completed"}
      </span>
    );
  }

  if (hasPassed(item.moment, now)) {
    return <span className="status-badge tone-warning">Outcome not recorded</span>;
  }

  return null;
}

// The date and time with a short relative hint, and the original time
// when it was entered in another time zone.
export function ItemWhen({ item, now, withRelative = true }) {
  const relative = withRelative && item.state !== "cancelled" ? relativeText(item.moment, now) : "";
  const original = originalZoneText(item.moment);

  return (
    <span className="iv-when">
      <Clock size={14} aria-hidden="true" />
      <span>
        <span className="iv-when-text">{formatWhen(item.moment, now)}</span>
        {relative && <span className="iv-when-relative"> · {relative}</span>}
        {original && (
          <span className="iv-when-zone">
            <Globe2 size={12} aria-hidden="true" /> {original}
          </span>
        )}
      </span>
    </span>
  );
}

// Long text (notes, next steps) shows its first lines with Show more /
// Show less, so a long note does not push everything else away.
export function LongText({ text, lines = 6 }) {
  const [open, setOpen] = useState(false);
  const value = String(text || "");
  const long = value.length > 360 || value.split("\n").length > lines;
  const id = useId();
  return (
    <div className={`iv-longtext${long && !open ? " is-clamped" : ""}`} style={{ "--iv-lines": lines }}>
      <p id={id} className="iv-pre">
        {value}
      </p>
      {long && (
        <button type="button" className="iv-longtext-toggle" aria-expanded={open} aria-controls={id} onClick={() => setOpen(!open)}>
          {open ? "Show less" : "Show more"}
        </button>
      )}
    </div>
  );
}

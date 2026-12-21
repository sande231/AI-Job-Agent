import { useId } from "react";
import { CalendarClock } from "lucide-react";

import { availabilitySentence, freshnessRows, opportunitySentence } from "../../freshness";

const TONES = { closed: "danger", possibly_closed: "warning", recently_observed: "success", unknown: "neutral" };

// Phase 4C: the dates the source states and the dates this app recorded,
// labelled apart, and one sentence saying what availability is based on.
// Shown once, in the details (a card shows at most one short chip).
function FreshnessDetails({ freshness, opportunity, sample = false }) {
  const titleId = useId();
  if (!freshness) return null;
  const rows = freshnessRows(freshness, { sample });
  const across = sample ? "" : opportunitySentence(opportunity);
  const tone = sample ? "neutral" : TONES[freshness.availability] || "neutral";

  return (
    <section className="jd-freshness" aria-labelledby={titleId}>
      <h3 id={titleId} className="jd-freshness-title">
        <CalendarClock size={16} aria-hidden="true" />
        Dates and availability
      </h3>
      <p className={`jd-freshness-status tone-${tone}`}>{availabilitySentence(freshness, { sample })}</p>
      {across && <p className="jd-freshness-note">{across}</p>}
      <dl className="jd-freshness-dates">
        {rows.map((row) => (
          <div key={row.key} className="jd-freshness-row">
            <dt>{row.label}</dt>
            <dd>{row.value}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

export default FreshnessDetails;

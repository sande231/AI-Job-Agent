import { useId, useState } from "react";
import { CalendarClock } from "lucide-react";

import {
  REPOST_NOTE,
  availabilityParts,
  availabilitySentence,
  foundBeforePosted,
  freshnessRows,
  opportunitySentence,
} from "../../freshness";

const TONES = { closed: "danger", possibly_closed: "warning", recently_observed: "success", unknown: "neutral" };

// Phase 4C: the dates the source states and the dates this app recorded,
// labelled apart, and one sentence saying what availability is based on.
// Shown once, in the details (a card shows at most one short chip).
function FreshnessDetails({ freshness, opportunity, sample = false, now = new Date() }) {
  const titleId = useId();
  const moreId = useId();
  const [more, setMore] = useState(false);
  if (!freshness) return null;
  const rows = freshnessRows(freshness, { sample, opportunity });
  // Phase 4C.1: first found on an earlier day than the date the source now states.
  const reposted = !sample && foundBeforePosted(freshness);
  const across = sample ? "" : opportunitySentence(opportunity);
  const tone = sample ? "neutral" : TONES[freshness.availability] || "neutral";
  // Phase 4D: the first sentence always; the rest (more detail, the other
  // sources, a possible repost) when asked for.
  const status = availabilityParts(availabilitySentence(freshness, { sample, now }));
  const extra = [status.rest, across, reposted ? REPOST_NOTE : ""].filter(Boolean);

  return (
    <section className="jd-freshness" aria-labelledby={titleId}>
      <h3 id={titleId} className="jd-freshness-title">
        <CalendarClock size={16} aria-hidden="true" />
        Dates and availability
      </h3>
      <p className={`jd-freshness-status tone-${tone}`}>{status.lead}</p>
      {extra.length > 0 && (
        <>
          <button type="button" className="link-button jd-freshness-more" aria-expanded={more} aria-controls={moreId} onClick={() => setMore((v) => !v)}>
            {more ? "Less about availability" : "More about availability"}
          </button>
          {/* Phase 4D: the rest of a long explanation, in the page but folded. */}
          <div id={moreId} className="jd-freshness-extra" hidden={!more}>
            {extra.map((text) => (
              <p key={text} className="jd-freshness-note">
                {text}
              </p>
            ))}
          </div>
        </>
      )}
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

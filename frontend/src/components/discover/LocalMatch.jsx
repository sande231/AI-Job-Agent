import { AlertTriangle, EyeOff, Info, MapPin, Quote } from "lucide-react";

import { eligibilityTopic } from "../../analysis";
import { MATCH_LABELS, checkRows, excludedText, localMatchOf, preferenceRows, requirementGroups } from "../../localMatch";

function Pill({ tone, children }) {
  return <span className={`outcome-pill tone-${tone}`}>{children}</span>;
}

function Evidence({ item }) {
  if (!item.evidence.length) {
    return <p className="req-none">{item.help}</p>;
  }

  return (
    <ul className="req-evidence">
      {item.evidence.map((entry) => (
        <li key={entry.id || entry.quote}>
          <span className="req-evidence-kind">
            {entry.kind}
            {entry.record ? ` · ${entry.record}` : ""}
            {entry.skill && entry.skill.toLowerCase() !== item.text.toLowerCase() ? ` · ${entry.skill}` : ""}
          </span>
          <q>{entry.quote}</q>
        </li>
      ))}
    </ul>
  );
}

// One requirement: what the posting says next to what your profile
// shows. A native <details>, so it opens with the keyboard and screen
// readers announce it as expandable.
function Requirement({ item }) {
  return (
    <li className="req-item">
      <details>
        <summary>
          <span className="req-text">{item.text || "Requirement"}</span>
          <Pill tone={item.tone}>{item.label}</Pill>
        </summary>
        <div className="req-body">
          {item.quote && (
            <p className="req-quote">
              <span className="req-label">The posting says</span>
              <q>{item.quote}</q>
            </p>
          )}
          {item.options.length > 1 && (
            <ul className="req-options" aria-label="Options in this requirement">
              {item.options.map((option) => (
                <li key={option.skill}>
                  {option.skill}: {option.label}
                  {option.via ? ` (through ${option.via})` : ""}
                </li>
              ))}
            </ul>
          )}
          <div>
            <span className="req-label">Your evidence</span>
            {item.via && <p className="req-note">Counted through {item.via}, which supports it.</p>}
            <Evidence item={item} />
          </div>
          {item.note && <p className="req-note">{item.note}</p>}
          {item.evidence.length > 0 && <p className="req-help">{item.help}</p>}
        </div>
      </details>
    </li>
  );
}

// "How this job matches your profile" (Phase 3E): the local match, from
// the server's fixed rules. A list response has the summary only; the
// details response adds each requirement with the posting's words and
// your evidence. Nothing here calls the AI or changes anything.
function LocalMatch({ job, onOpenProfile }) {
  const match = localMatchOf(job);

  if (!match) {
    return null;
  }

  const raw = match.raw;
  const groups = requirementGroups(raw);
  const checks = checkRows(raw);
  const preferences = preferenceRows(raw);
  const configured = preferences.filter((row) => row.status !== "not_set");
  const detailed = Array.isArray(raw.requirements);
  const gaps = Array.isArray(raw.gap_list) ? raw.gap_list : [];
  const unknowns = (Array.isArray(raw.unknowns) ? raw.unknowns : []).filter((line) => line !== match.locationNote);
  const eligibility = Array.isArray(raw.eligibility) ? raw.eligibility.filter((entry) => entry?.quote) : [];

  return (
    <div className="local-match">
      <div className="lm-head">
        <span className={`match-label-pill is-large tone-${match.tone}`}>{match.labelText}</span>
        <p className="lm-help">{MATCH_LABELS[match.label].help}</p>
      </div>

      <ul className="lm-facts">
        {match.coverageText && <li>{match.coverageText}</li>}
        {match.preferredText && <li>{match.preferredText}</li>}
        {match.reviewText && <li>{match.reviewText}</li>}
        <li>{match.career.areas.length ? `${match.career.areas.join(", ")} - ${match.career.text.toLowerCase()}` : match.career.text}</li>
        {match.level.job && <li>Job level: {match.level.job}</li>}
      </ul>

      {match.label === "preference_conflict" && match.technicalLabel !== match.label && (
        <p className="detail-notice tone-warning">
          <AlertTriangle size={16} aria-hidden="true" />
          On skills and experience alone: {MATCH_LABELS[match.technicalLabel].text}. It conflicts with {match.conflicts.join(", ")} - a
          preference you set as a requirement.
        </p>
      )}
      {match.excluded && (
        <p className="detail-notice tone-neutral">
          <EyeOff size={16} aria-hidden="true" />
          {excludedText(match)}. It stays saved and can be opened; it is not recommended.
        </p>
      )}
      {raw.insufficient_reason && (
        <p className="detail-notice tone-neutral">
          <Info size={16} aria-hidden="true" />
          {raw.insufficient_reason}
        </p>
      )}
      {match.locationNote && (
        <p className="detail-notice tone-info">
          <MapPin size={16} aria-hidden="true" />
          {match.locationNote}
        </p>
      )}

      {!detailed && <p className="detail-muted">Loading the requirement-by-requirement comparison...</p>}

      {groups.map((group) => (
        <div key={group.key} className="lm-group">
          <h4 className="lm-subtitle">
            {group.title} <span className="lm-count">({group.items.length})</span>
          </h4>
          <ul className="req-list">
            {group.items.map((item) => (
              <Requirement key={item.key} item={item} />
            ))}
          </ul>
        </div>
      ))}
      {detailed && groups.length === 0 && (
        <p className="detail-muted">The posting names no skills this app recognizes, so there is nothing to compare skill by skill.</p>
      )}

      {checks.length > 0 && (
        <div className="lm-group">
          <h4 className="lm-subtitle">Other checks</h4>
          <dl className="lm-checks">
            {checks.map((row) => (
              <div key={row.key}>
                <dt>{row.name}</dt>
                <dd>{row.text}</dd>
              </div>
            ))}
          </dl>
        </div>
      )}

      {gaps.length > 0 && (
        <div className="lm-group">
          <h4 className="lm-subtitle">Gaps found</h4>
          <ul className="lm-lines">
            {gaps.map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
        </div>
      )}
      {unknowns.length > 0 && (
        <div className="lm-group">
          <h4 className="lm-subtitle">Not known</h4>
          <ul className="lm-lines">
            {unknowns.map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
        </div>
      )}

      {detailed && (
        <div className="lm-group">
          <h4 className="lm-subtitle">Your preferences</h4>
          {configured.length === 0 ? (
            <p className="detail-muted">No preferences set. That costs nothing - every job is compared on skills and experience only.</p>
          ) : (
            <table className="lm-prefs">
              <thead>
                <tr>
                  <th scope="col">Preference</th>
                  <th scope="col">Result</th>
                  <th scope="col">Why</th>
                </tr>
              </thead>
              <tbody>
                {preferences.map((row) => (
                  <tr key={row.key}>
                    <th scope="row">{row.name}</th>
                    <td>
                      <Pill tone={row.tone}>{row.statusText}</Pill>
                    </td>
                    <td>{row.text}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}

      {eligibility.length > 0 && (
        <div className="lm-group">
          <h4 className="lm-subtitle">
            <Quote size={14} aria-hidden="true" /> Eligibility stated in the posting
          </h4>
          <ul className="eligibility-quotes">
            {eligibility.map((entry) => (
              <li key={entry.quote}>
                <span className="eligibility-topic">{eligibilityTopic(entry.topic)}</span>
                <blockquote>“{entry.quote}”</blockquote>
              </li>
            ))}
          </ul>
          <p className="detail-muted">Quoted only. It never changes the label, and this app does not assess whether it applies to you.</p>
        </div>
      )}

      <p className="lm-footnote">
        Worked out on this server by fixed rules (rules {match.rulesVersion || "3e.1"}) from your profile and resume - no AI, nothing sent
        anywhere. A label is not a prediction of an interview or an offer.
        {match.rank !== null && ` Position ${match.rank} in “Best match” order${match.tied ? " (equal to the next job on every check; ordered by posting date, then by when it was saved)" : ""}.`}{" "}
        {onOpenProfile && (
          <button type="button" className="link-button" onClick={onOpenProfile}>
            Review your evidence or preferences
          </button>
        )}
      </p>
    </div>
  );
}

export default LocalMatch;

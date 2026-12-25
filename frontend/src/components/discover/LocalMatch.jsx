import { useState } from "react";
import { AlertTriangle, EyeOff, Filter, Info, MapPin, Quote } from "lucide-react";

import { eligibilityTopic } from "../../analysis";
import {
  EXPERIENCE_CONFIRM_TEXT,
  MATCH_LABELS,
  checkRows,
  excludedText,
  localMatchOf,
  preferenceRows,
  profileHints,
  preferenceSummary,
  requirementCountText,
  requirementGroups,
  unknownGroups,
} from "../../localMatch";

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
// shows. A native <details>, closed by default (visual review item 5), so
// it opens with the keyboard and screen readers announce it as expandable.
function Requirement({ item, open }) {
  return (
    <li className="req-item">
      <details open={open || undefined}>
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

function preferenceChip(match, prefs) {
  if (match.filtered) return { tone: "warning", text: `Filtered out: strict ${match.filteredBy.join(", ").toLowerCase()} preference` };
  const conflicts = prefs.conflicts.length || match.conflicts.length;
  if (conflicts) return { tone: "warning", text: `${conflicts} preference ${conflicts === 1 ? "conflict" : "conflicts"}` };
  if (prefs.configured) return { tone: "success", text: "No preference conflicts" };
  return null;
}

// "How this job matches your profile" (Phase 3E, reworked in 3F): the
// local match, from the server's fixed rules. Skills and experience (the
// label) and your preferences are two separate dimensions. A list
// response has the summary only; the details response adds a job-specific
// summary written from the structured results, each requirement with the
// posting's words and your evidence, and the compact preferences.
function LocalMatch({ job, onOpenProfile }) {
  const [allOpen, setAllOpen] = useState(false);
  const [allPreferences, setAllPreferences] = useState(false);
  const match = localMatchOf(job);

  if (!match) {
    return null;
  }

  const raw = match.raw;
  const groups = requirementGroups(raw);
  const checks = checkRows(raw);
  const preferences = preferenceRows(raw);
  const prefs = preferenceSummary(raw);
  const detailed = Array.isArray(raw.requirements);
  const gaps = Array.isArray(raw.gap_list) ? raw.gap_list : [];
  const unknownBlocks = unknownGroups(raw, { experienceShown: checks.some((row) => row.key === "experience"), hide: [match.locationNote] });
  const hints = profileHints(raw);
  const eligibility = Array.isArray(raw.eligibility) ? raw.eligibility.filter((entry) => entry?.quote) : [];
  const explanation = match.explanation;
  const summary = Array.isArray(explanation?.summary) ? explanation.summary.filter(Boolean) : [];
  const chip = preferenceChip(match, prefs);
  // An older backend (rules 3e.1) still sends "Preference conflict" as the label.
  const legacyConflict = match.label === "preference_conflict" && match.technicalLabel !== match.label;
  const skillsLabel = legacyConflict ? MATCH_LABELS[match.technicalLabel] : MATCH_LABELS[match.label];
  const countText = requirementCountText(raw);
  const shownPreferences = preferences.filter((row) => row.status !== "not_set");

  return (
    <div className="local-match">
      <div className="lm-head">
        <div className="lm-dimensions" aria-label="Match summary">
          <span className="lm-dimension">
            <span className="lm-dimension-name">Skills and experience</span>
            <span className={`match-label-pill is-large tone-${skillsLabel.tone}`}>{skillsLabel.text}</span>
          </span>
          {chip && (
            <span className="lm-dimension">
              <span className="lm-dimension-name">Your preferences</span>
              <span className={`outcome-pill tone-${chip.tone}`}>{chip.text}</span>
            </span>
          )}
        </div>
        {summary.length > 0 ? (
          <ul className="lm-summary">
            {summary.map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
        ) : (
          <p className="lm-help">{skillsLabel.help}</p>
        )}
      </div>

      {explanation?.ranking_note && !match.filtered && !match.excluded && !summary.some((line) => /\branked\b/.test(line)) && (
        <p className="detail-notice tone-info">
          <Info size={16} aria-hidden="true" />
          {explanation.ranking_note}
        </p>
      )}
      {legacyConflict && (
        <p className="detail-notice tone-warning">
          <AlertTriangle size={16} aria-hidden="true" />
          On skills and experience alone: {MATCH_LABELS[match.technicalLabel].text}. It conflicts with {match.conflicts.join(", ")}.
        </p>
      )}
      {match.filtered && (
        <p className="detail-notice tone-neutral">
          <Filter size={16} aria-hidden="true" />
          Filtered out of your main list by your strict {match.filteredBy.join(", ").toLowerCase()} preference. It stays saved and can be
          opened; nothing is deleted.
        </p>
      )}
      {match.excluded && (
        <p className="detail-notice tone-neutral">
          <EyeOff size={16} aria-hidden="true" />
          {excludedText(match)}. It stays saved and can be opened; it is not recommended.
        </p>
      )}
      {raw.insufficient_reason && !summary.length && (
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

      {!detailed && (
        <ul className="lm-facts">
          {match.coverageText && <li>{match.coverageText}</li>}
          {match.preferredText && <li>{match.preferredText}</li>}
          <li>{match.career.areas.length ? `${match.career.areas.join(", ")} - ${match.career.text.toLowerCase()}` : match.career.text}</li>
        </ul>
      )}
      {!detailed && <p className="detail-muted">Loading the requirement-by-requirement comparison...</p>}

      {groups.length > 0 && (
        <div className="lm-group-tools">
          {countText && <p className="lm-countline">{countText}</p>}
          <button type="button" className="link-button" aria-pressed={allOpen} onClick={() => setAllOpen((value) => !value)}>
            {allOpen ? "Collapse all evidence" : "Expand all evidence"}
          </button>
        </div>
      )}
      {groups.map((group) => (
        <div key={group.key} className="lm-group">
          <h4 className="lm-subtitle">
            {group.title} <span className="lm-count">({group.items.length})</span>
          </h4>
          <ul className="req-list">
            {group.items.map((item) => (
              <Requirement key={`${item.key}-${allOpen}`} item={item} open={allOpen} />
            ))}
          </ul>
        </div>
      ))}
      {detailed && groups.length === 0 && (
        <p className="detail-muted">The posting names no skills this app recognizes, so there is nothing to compare skill by skill.</p>
      )}

      {checks.length > 0 && (
        <div className="lm-group">
          <h4 className="lm-subtitle">Experience, education and level</h4>
          <dl className="lm-checks">
            {checks.map((row) => (
              <div key={row.key}>
                <dt>{row.name}</dt>
                <dd>
                  {row.needsConfirmation && (
                    <span className="outcome-pill tone-info lm-confirm">
                      <Info size={12} aria-hidden="true" /> {row.confirmText || EXPERIENCE_CONFIRM_TEXT}
                    </span>
                  )}
                  {row.text}
                  {row.durations?.length > 0 && (
                    <ul className="lm-durations">
                      {row.durations.map((line) => (
                        <li key={line}>{line}</li>
                      ))}
                    </ul>
                  )}
                </dd>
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
      {unknownBlocks.map((group) => (
        <div key={group.key} className="lm-group">
          <h4 className="lm-subtitle">{group.title}</h4>
          <ul className="lm-lines">
            {group.items.map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
        </div>
      ))}
      {hints.length > 0 && (
        <div className="lm-group lm-hints">
          <h4 className="lm-subtitle">What would make this comparison more reliable</h4>
          <ul className="lm-lines">
            {hints.map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
        </div>
      )}

      {detailed && (
        <div className="lm-group">
          <h4 className="lm-subtitle">Your preferences</h4>
          {prefs.configured === 0 ? (
            <p className="detail-muted">No preferences set. Every job is compared on skills and experience only.</p>
          ) : (
            <>
              <p className="lm-pref-summary">{prefs.text}</p>
              {(prefs.conflicts.length > 0 || prefs.unknowns.length > 0) && (
                <ul className="lm-pref-list">
                  {prefs.conflicts.map((row) => (
                    <li key={row.key}>
                      <Pill tone="warning">{row.strict ? "Strict conflict" : "Conflict"}</Pill>
                      <span>
                        <strong>{row.name.charAt(0).toUpperCase() + row.name.slice(1)}:</strong> {row.text}
                      </span>
                    </li>
                  ))}
                  {prefs.unknowns.map((row) => (
                    <li key={row.key}>
                      <Pill tone="neutral">Unknown</Pill>
                      <span>
                        <strong>{row.name.charAt(0).toUpperCase() + row.name.slice(1)}:</strong> {row.text || "The posting does not say."}
                      </span>
                    </li>
                  ))}
                </ul>
              )}
              <button
                type="button"
                className="link-button"
                aria-expanded={allPreferences}
                onClick={() => setAllPreferences((value) => !value)}
              >
                {allPreferences ? "Hide the full preference list" : "View all preferences"}
              </button>
              {allPreferences && (
                <table className="lm-prefs">
                  <thead>
                    <tr>
                      <th scope="col">Preference</th>
                      <th scope="col">Result</th>
                      <th scope="col">Why</th>
                    </tr>
                  </thead>
                  <tbody>
                    {shownPreferences.map((row) => (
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
              {allPreferences && shownPreferences.length < preferences.length && (
                <p className="detail-muted">
                  Not set: {preferences.filter((row) => row.status === "not_set").map((row) => row.name.toLowerCase()).join(", ")}.
                </p>
              )}
            </>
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
        Worked out on this server from your profile and resume - no AI, nothing sent anywhere. A label is not a prediction of an
        interview or an offer.{" "}
        {onOpenProfile && (
          <button type="button" className="link-button" onClick={onOpenProfile}>
            Review your evidence or preferences
          </button>
        )}
      </p>
      <details className="lm-technical">
        <summary>Technical details</summary>
        <p>
          Matching rules {match.rulesVersion || "3e.1"}
          {explanation?.version ? `, explanation ${explanation.version}` : ""}.
          {match.rank !== null &&
            ` Position ${match.rank} in “Best match” order${match.tied ? " (equal to the next job on every check; ordered by posting date, then by when it was saved)" : ""}.`}
        </p>
      </details>
    </div>
  );
}

export default LocalMatch;

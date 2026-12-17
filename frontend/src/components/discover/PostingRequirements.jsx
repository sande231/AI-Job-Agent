import { CircleDot, ListChecks, Star } from "lucide-react";

import { ignoredText } from "../../requirements";

function SkillGroup({ title, icon: Icon, items, tone }) {
  if (!items.length) return null;

  return (
    <div className={`skill-group tone-${tone}`}>
      <h4 className="skill-group-title">
        <Icon size={16} aria-hidden="true" />
        {title}
        <span className="skill-group-count">{items.length}</span>
      </h4>
      <ul className="skill-chips">
        {items.map((item) => (
          <li key={item.skill} className={`skill-chip tone-${tone}`}>
            {item.skill}
          </li>
        ))}
      </ul>
    </div>
  );
}

// Every skill with the sentence it was read from, folded by default.
function Sources({ groups }) {
  const rows = groups.flatMap(({ label, items }) => items.filter((item) => item.quote).map((item) => ({ ...item, label })));
  if (!rows.length) return null;

  return (
    <details className="req-sources">
      <summary>Where each skill was found</summary>
      <ul>
        {rows.map((row) => (
          <li key={`${row.label}-${row.skill}`}>
            <span className="req-source-skill">
              {row.skill} <span className="req-source-kind">({row.label})</span>
            </span>
            <blockquote>“{row.quote}”</blockquote>
          </li>
        ))}
      </ul>
    </details>
  );
}

// What the posting asks for, read from its own text by fixed rules (no
// AI). Read-only: it does not change the match score or the ranking.
function PostingRequirements({ requirements }) {
  if (requirements.empty) {
    return (
      <div className="posting-requirements">
        <p className="detail-muted">The posting does not state skills, experience, education or pay in a way this app can read.</p>
        {requirements.hasIgnored && <p className="detail-muted req-ignored">{ignoredText(requirements.ignored)}</p>}
      </div>
    );
  }

  const groups = [
    { label: "required", items: requirements.required },
    { label: "preferred", items: requirements.preferred },
    { label: "mentioned", items: requirements.other },
  ];

  return (
    <div className="posting-requirements">
      <SkillGroup title="Required skills" icon={ListChecks} items={requirements.required} tone="primary" />
      <SkillGroup title="Preferred skills" icon={Star} items={requirements.preferred} tone="neutral" />
      <SkillGroup title="Also mentioned" icon={CircleDot} items={requirements.other} tone="muted" />
      <Sources groups={groups} />

      {requirements.facts.length > 0 && (
        <dl className="req-facts">
          {requirements.facts.map((fact) => (
            <div key={fact.key} className="req-fact">
              <dt>{fact.label}</dt>
              <dd>
                <span className="req-fact-value">{fact.value}</span>
                {fact.quote ? (
                  <blockquote>“{fact.quote}”</blockquote>
                ) : (
                  fact.note && <span className="req-fact-note"> ({fact.note})</span>
                )}
              </dd>
            </div>
          ))}
        </dl>
      )}

      {requirements.hasIgnored && <p className="detail-muted req-ignored">{ignoredText(requirements.ignored)}</p>}
      <p className="detail-muted skills-note">
        Read from the posting’s text by fixed rules, not by AI. Unusual wording can be missed. This does not change the
        match score.
      </p>
    </div>
  );
}

export default PostingRequirements;

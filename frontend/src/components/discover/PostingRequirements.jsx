import { CircleDot, ListChecks, ShieldCheck, Split, Star, TriangleAlert, Wrench } from "lucide-react";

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
            {item.version ? `${item.skill} ${item.version}` : item.skill}
          </li>
        ))}
      </ul>
    </div>
  );
}

// Phase 3G: required and preferred qualifications as the local match
// counts them - "Python or Java" is one chip, one qualification.
function QualificationGroup({ title, icon: Icon, items, technologies, tone }) {
  if (!items.length) return null;
  const named = technologies > items.length ? `${technologies} technologies named; one of several options counts once.` : "";

  return (
    <div className={`skill-group tone-${tone}`}>
      <h4 className="skill-group-title">
        <Icon size={16} aria-hidden="true" />
        {title}
        <span className="skill-group-count">{items.length}</span>
      </h4>
      <ul className="skill-chips">
        {items.map((item) => (
          <li key={item.key} className={`skill-chip tone-${tone}`}>
            {item.options > 1 && <span className="sr-only">One of: </span>}
            {item.value}
          </li>
        ))}
      </ul>
      {named && <p className="detail-muted req-named">{named}</p>}
    </div>
  );
}

// The posting's exact words. The heading a line sat under is shown next to
// the quote, never inside it, so the quote stays word for word.
function Quote({ quote, heading }) {
  if (!quote) return null;

  return (
    <>
      {heading && <span className="req-context">Under “{heading}”</span>}
      <blockquote>“{quote}”</blockquote>
    </>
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
            <Quote quote={row.quote} heading={row.heading} />
          </li>
        ))}
      </ul>
    </details>
  );
}

// "One of Python or Java", "Bachelor's degree or equivalent experience":
// options the posting offers. Each choice is one requirement, not several.
function Choices({ items }) {
  if (!items.length) return null;

  return (
    <div className="req-choices">
      <h4 className="skill-group-title">
        <Split size={16} aria-hidden="true" />
        Either / or
      </h4>
      <ul>
        {items.map((item) => (
          <li key={item.key}>
            <span className="req-fact-value">
              {item.value}
              {item.preferred && <span className="req-fact-note"> (preferred)</span>}
            </span>
            <Quote quote={item.quote} heading={item.heading} />
          </li>
        ))}
      </ul>
    </div>
  );
}

// What the posting says about who may apply: work authorization,
// sponsorship, citizenship, clearance... A statement about the posting,
// never an assessment of the person reading it.
function Eligibility({ rows }) {
  if (!rows.length) return null;

  return (
    <div className="req-eligibility">
      <h4 className="skill-group-title">
        <ShieldCheck size={16} aria-hidden="true" />
        Eligibility the posting states
      </h4>
      <ul>
        {rows.map((row) => (
          <li key={row.key}>
            <span className="req-fact-value">{row.value}</span>
            {row.quote ? (
              <Quote quote={row.quote} heading={row.heading} />
            ) : (
              row.note && <span className="req-fact-note"> ({row.note})</span>
            )}
          </li>
        ))}
      </ul>
      <p className="detail-muted">This describes the posting. The app does not judge whether it applies to you.</p>
    </div>
  );
}

function Conflicts({ items }) {
  if (!items.length) return null;

  return (
    <div className="req-conflicts" role="note">
      <h4 className="skill-group-title">
        <TriangleAlert size={16} aria-hidden="true" />
        Unclear or contradictory
      </h4>
      <ul>
        {items.map((item) => (
          <li key={item.key}>
            <span>{item.detail}</span>
            {item.quotes.map((quote) => (
              <blockquote key={quote}>“{quote}”</blockquote>
            ))}
          </li>
        ))}
      </ul>
    </div>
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
    { label: "used in the work", items: requirements.responsibility },
    { label: "mentioned", items: requirements.other },
  ];

  return (
    <div className="posting-requirements">
      <Conflicts items={requirements.conflicts} />
      {requirements.requiredQualifications ? (
        <QualificationGroup
          title="Required qualifications"
          icon={ListChecks}
          items={requirements.requiredQualifications}
          technologies={requirements.required.length}
          tone="primary"
        />
      ) : (
        <SkillGroup title="Required skills" icon={ListChecks} items={requirements.required} tone="primary" />
      )}
      {requirements.preferredQualifications ? (
        <QualificationGroup
          title="Preferred qualifications"
          icon={Star}
          items={requirements.preferredQualifications}
          technologies={requirements.preferred.length}
          tone="neutral"
        />
      ) : (
        <SkillGroup title="Preferred skills" icon={Star} items={requirements.preferred} tone="neutral" />
      )}
      <SkillGroup title="Used in the work" icon={Wrench} items={requirements.responsibility} tone="muted" />
      <SkillGroup title="Also mentioned" icon={CircleDot} items={requirements.other} tone="muted" />
      <Choices items={requirements.choices} />
      <Sources groups={groups} />

      {requirements.facts.length > 0 && (
        <dl className="req-facts">
          {requirements.facts.map((fact) => (
            <div key={fact.key} className="req-fact">
              <dt>{fact.label}</dt>
              <dd>
                <span className="req-fact-value">{fact.value}</span>
                {fact.quote ? (
                  <Quote quote={fact.quote} heading={fact.heading} />
                ) : (
                  fact.note && <span className="req-fact-note"> ({fact.note})</span>
                )}
              </dd>
            </div>
          ))}
        </dl>
      )}

      <Eligibility rows={requirements.eligibility} />

      {requirements.hasIgnored && <p className="detail-muted req-ignored">{ignoredText(requirements.ignored)}</p>}
      {requirements.truncated && (
        <p className="detail-muted">The posting is very long; only its first part was read.</p>
      )}
      <p className="detail-muted skills-note">
        Read from the posting’s text by fixed rules, not by AI. Unusual wording can be missed. This does not change the
        match score.
      </p>
    </div>
  );
}

export default PostingRequirements;

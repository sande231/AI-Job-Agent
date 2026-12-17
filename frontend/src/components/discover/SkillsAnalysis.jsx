import { CheckCircle2, CircleAlert, CircleHelp, Link2 } from "lucide-react";

function SkillGroup({ title, icon: Icon, skills, tone, empty }) {
  return (
    <div className={`skill-group tone-${tone}`}>
      <h4 className="skill-group-title">
        <Icon size={16} aria-hidden="true" />
        {title}
        <span className="skill-group-count">{skills.length}</span>
      </h4>
      {skills.length > 0 ? (
        <ul className="skill-chips">
          {skills.map((skill) => (
            <li key={skill} className={`skill-chip tone-${tone}`}>
              {skill}
            </li>
          ))}
        </ul>
      ) : (
        <p className="detail-muted">{empty}</p>
      )}
    </div>
  );
}

// Matching (green) and missing (amber) skills from a complete analysis.
// Without one, nothing is claimed either way. Matching skills are the
// verified ones (in your profile and asked for by the posting); "missing"
// means the posting asks for it and your profile does not show it.
// related / unverified: AI claims the server did not count as matches.
function SkillsAnalysis({ matching, missing, available, related = [], unverified = [], unavailableText = "" }) {
  if (!available) {
    return (
      <p className="detail-muted">
        {unavailableText ||
          "Skills analysis is not available for this job yet. Get the full analysis to see which skills match and which are missing."}
      </p>
    );
  }

  return (
    <div className="skills-analysis">
      <SkillGroup
        title="Matching skills"
        icon={CheckCircle2}
        skills={matching}
        tone="success"
        empty="The analysis found no matching skills."
      />
      <SkillGroup
        title="Missing skills"
        icon={CircleAlert}
        skills={missing}
        tone="warning"
        empty="The analysis found no missing skills."
      />
      {related.length > 0 && (
        <div className="skill-group tone-neutral">
          <h4 className="skill-group-title">
            <Link2 size={16} aria-hidden="true" />
            Related evidence (not counted as a match)
          </h4>
          <ul className="skill-claims">
            {related.map((claim) => (
              <li key={claim.skill}>
                <strong>{claim.skill}</strong>: your profile shows {claim.relatedTo.join(", ")}
              </li>
            ))}
          </ul>
        </div>
      )}
      {unverified.length > 0 && (
        <div className="skill-group tone-error">
          <h4 className="skill-group-title">
            <CircleHelp size={16} aria-hidden="true" />
            Unverified AI claims
            <span className="skill-group-count">{unverified.length}</span>
          </h4>
          <p className="detail-muted">The AI said you have these, but your resume and profile do not show them.</p>
          <ul className="skill-chips">
            {unverified.map((skill) => (
              <li key={skill} className="skill-chip tone-error">
                {skill}
              </li>
            ))}
          </ul>
        </div>
      )}
      <p className="detail-muted skills-note">
        “Missing” means the posting asks for it and your profile does not show it - not that you lack it.
      </p>
    </div>
  );
}

export default SkillsAnalysis;

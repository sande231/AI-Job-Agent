import { CheckCircle2, CircleAlert } from "lucide-react";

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
// Without one, nothing is claimed either way.
function SkillsAnalysis({ matching, missing, available }) {
  if (!available) {
    return (
      <p className="detail-muted">
        Skills analysis is not available for this job yet. Get the full analysis to see which skills match and
        which are missing.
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
    </div>
  );
}

export default SkillsAnalysis;

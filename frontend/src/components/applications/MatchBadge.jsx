import { matchScore } from "../../applications";
import { matchCategory } from "../../discovery";

// The stored match score as a small pill. No score -> "Not analyzed"
// (never a guess, never an empty circle).
function MatchBadge({ application, short = false }) {
  const score = matchScore(application);

  if (score === null) {
    return (
      <span className="match-pill is-empty" title="No AI match score saved for this application">
        {short ? "—" : "Not analyzed"}
        {short && <span className="sr-only">Not analyzed</span>}
      </span>
    );
  }

  const category = matchCategory(score);

  return (
    <span className={`match-pill tone-${category.tone}`} title={`${score}% match - ${category.label}`}>
      {score}%
    </span>
  );
}

export default MatchBadge;

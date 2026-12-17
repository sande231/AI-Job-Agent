import { matchCategory } from "../../discovery";

// The real match percentage as a ring, with a visual category label.
// The category is display only - it never changes the stored score.
// category: a label for a job without a usable score ("Not enough
// information", "Needs review"); the ring then shows no number.
function MatchScoreRing({ score, category: given = null, size = 104, stroke = 9 }) {
  const known = typeof score === "number" && Number.isFinite(score);
  const value = known ? Math.min(Math.max(score, 0), 100) : 0;
  const category = given || matchCategory(known ? score : null);
  const radius = (size - stroke) / 2;
  const circumference = 2 * Math.PI * radius;

  return (
    <div
      className={`score-ring tone-${category.tone}`}
      role="img"
      aria-label={known ? `${score}% match - ${category.label}` : `Match score: ${category.label.toLowerCase()}`}
      style={{ width: size, height: size }}
    >
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} aria-hidden="true">
        <circle className="score-ring-track" cx={size / 2} cy={size / 2} r={radius} strokeWidth={stroke} />
        {known && (
          <circle
            className="score-ring-value-arc"
            cx={size / 2}
            cy={size / 2}
            r={radius}
            strokeWidth={stroke}
            strokeDasharray={circumference}
            strokeDashoffset={circumference * (1 - value / 100)}
            transform={`rotate(-90 ${size / 2} ${size / 2})`}
          />
        )}
      </svg>
      <span className="score-ring-number" aria-hidden="true">
        {known ? (
          <>
            {score}
            <small>%</small>
          </>
        ) : (
          "—"
        )}
      </span>
    </div>
  );
}

export default MatchScoreRing;

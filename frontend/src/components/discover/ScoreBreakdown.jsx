import { breakdownRows } from "../../discovery";

// The five AI score parts as bars with their real value / maximum.
function ScoreBreakdown({ breakdown, score }) {
  const rows = breakdownRows(breakdown);

  return (
    <div className="score-breakdown">
      <ul className="score-bars">
        {rows.map((row) => (
          <li key={row.key} className="score-bar-row">
            <div className="score-bar-label">
              <span>{row.label}</span>
              <span className="score-bar-value">
                {row.value === null ? (
                  "Not saved"
                ) : (
                  <>
                    <strong>{row.value}</strong> / {row.max}
                  </>
                )}
              </span>
            </div>
            <div className="score-bar-track" aria-hidden="true">
              <span className="score-bar-fill" style={{ width: `${row.percent}%` }} />
            </div>
          </li>
        ))}
      </ul>
      {typeof score === "number" && (
        <div className="score-breakdown-total">
          <span>Overall match</span>
          <span>
            <strong>{score}</strong> / 100
          </span>
        </div>
      )}
    </div>
  );
}

export default ScoreBreakdown;

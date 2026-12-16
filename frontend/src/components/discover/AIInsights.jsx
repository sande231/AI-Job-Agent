import { Lightbulb, Sparkles, Target, TrendingUp } from "lucide-react";

function InsightList({ title, icon: Icon, items, tone }) {
  if (!items.length) {
    return null;
  }

  return (
    <div className={`insight-block tone-${tone}`}>
      <h4 className="insight-title">
        <Icon size={16} aria-hidden="true" />
        {title}
      </h4>
      <ul className="insight-list">
        {items.map((item, index) => (
          <li key={index}>{item}</li>
        ))}
      </ul>
    </div>
  );
}

const list = (value) => (Array.isArray(value) ? value.filter((item) => typeof item === "string" && item.trim()) : []);

// The written parts of a saved analysis. Missing parts are left out, not
// replaced by placeholder text.
function AIInsights({ job }) {
  const strengths = list(job?.strengths);
  const gaps = list(job?.gaps);
  const suggestions = list(job?.improvement_suggestions);
  const recommendation = typeof job?.recommendation === "string" ? job.recommendation.trim() : "";
  const explanation = typeof job?.explanation === "string" ? job.explanation.trim() : "";

  if (!strengths.length && !gaps.length && !suggestions.length && !recommendation && !explanation) {
    return <p className="detail-muted">The saved analysis has no written insights.</p>;
  }

  return (
    <div className="ai-insights">
      {recommendation && (
        <div className="ai-callout">
          <h4 className="insight-title">
            <Sparkles size={16} aria-hidden="true" />
            AI Recommendation
          </h4>
          <p>{recommendation}</p>
        </div>
      )}
      <div className="insight-grid">
        <InsightList title="Strengths" icon={TrendingUp} items={strengths} tone="success" />
        <InsightList title="Areas to Improve" icon={Target} items={gaps} tone="warning" />
      </div>
      <InsightList title="Improvement Suggestions" icon={Lightbulb} items={suggestions} tone="primary" />
      {explanation && (
        <div className="insight-block tone-neutral">
          <h4 className="insight-title">Why This Score</h4>
          <p className="insight-text">{explanation}</p>
        </div>
      )}
    </div>
  );
}

export default AIInsights;

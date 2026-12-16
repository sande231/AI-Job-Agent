// A compact metric: icon, label, large value and a short explanation.
// With onClick it becomes one large button (keyboard accessible) that
// opens the related page.
function StatCard({ icon: Icon, label, value, hint, tone = "primary", onClick, actionLabel }) {
  const content = (
    <>
      <span className="stat-card-top">
        <span className="stat-card-label">{label}</span>
        {Icon && (
          <span className={`stat-card-icon tone-${tone}`} aria-hidden="true">
            <Icon size={18} />
          </span>
        )}
      </span>
      <span className="stat-card-value">{value}</span>
      {hint && <span className="stat-card-hint">{hint}</span>}
    </>
  );

  if (onClick) {
    return (
      <button
        type="button"
        className="ui-stat-card is-interactive"
        onClick={onClick}
        aria-label={actionLabel ? `${label}: ${value}. ${actionLabel}` : undefined}
      >
        {content}
      </button>
    );
  }

  return <div className="ui-stat-card">{content}</div>;
}

export default StatCard;

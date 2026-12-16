// A friendly "nothing here yet" (or error) message with an optional
// next step. tone="error" is announced to screen readers.
function EmptyState({ icon: Icon, title, description, action, tone = "neutral", compact = false }) {
  return (
    <div
      className={`empty-state tone-${tone}${compact ? " is-compact" : ""}`}
      role={tone === "error" ? "alert" : undefined}
    >
      {Icon && (
        <span className="empty-state-icon" aria-hidden="true">
          <Icon size={compact ? 20 : 24} />
        </span>
      )}
      <p className="empty-state-title">{title}</p>
      {description && <p className="empty-state-description">{description}</p>}
      {action && <div className="empty-state-action">{action}</div>}
    </div>
  );
}

export default EmptyState;

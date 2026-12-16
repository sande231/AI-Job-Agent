import { statusTone } from "../../ui";

// A status label with a colored dot. The text is always shown, so the
// meaning never depends on color alone.
function StatusBadge({ status, className = "" }) {
  const label = status || "Unknown";

  return (
    <span className={`status-badge tone-${statusTone(status)} ${className}`.trim()}>
      <span className="status-badge-dot" aria-hidden="true" />
      {label}
    </span>
  );
}

export default StatusBadge;

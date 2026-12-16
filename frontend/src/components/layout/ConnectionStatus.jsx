import { CONNECTION } from "../../api";
import { useConnectionState } from "./useConnectionState";

const CONNECTION_TEXT = {
  [CONNECTION.CHECKING]: "Checking backend...",
  [CONNECTION.CONNECTED]: "Backend connected",
  [CONNECTION.DISCONNECTED]: "Backend not reachable",
};

// variant="sidebar" (dark background) or "light" (header / drawer).
// compact hides the text visually but keeps it for screen readers.
export function ConnectionStatus({ state, variant = "sidebar", compact = false }) {
  const text = CONNECTION_TEXT[state] || CONNECTION_TEXT[CONNECTION.CHECKING];

  return (
    <div
      className={`connection-status connection-${state} is-${variant}${compact ? " is-compact" : ""}`}
      role="status"
      aria-live="polite"
      title={compact ? text : undefined}
    >
      <span className="connection-dot" aria-hidden="true" />
      <span className={compact ? "sr-only" : "connection-text"}>{text}</span>
    </div>
  );
}

function LiveConnectionStatus(props) {
  return <ConnectionStatus state={useConnectionState()} {...props} />;
}

export default LiveConnectionStatus;

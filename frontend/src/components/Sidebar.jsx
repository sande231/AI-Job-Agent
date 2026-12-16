import { useEffect, useSyncExternalStore } from "react";

import {
  CONNECTION,
  checkConnection,
  getConnectionState,
  onConnectionChange,
} from "../api";

// Re-check this often while the app is open.
const CONNECTION_CHECK_INTERVAL_MS = 30000;

const CONNECTION_TEXT = {
  [CONNECTION.CHECKING]: "Checking backend...",
  [CONNECTION.CONNECTED]: "Backend connected",
  [CONNECTION.DISCONNECTED]: "Backend not reachable",
};

export function ConnectionStatus({ state }) {
  return (
    <div
      className={`sidebar-footer connection-${state}`}
      role="status"
      aria-live="polite"
    >
      <span className="connection-dot" aria-hidden="true"></span>
      {CONNECTION_TEXT[state] || CONNECTION_TEXT[CONNECTION.CHECKING]}
    </div>
  );
}

function Sidebar({ activePage, setActivePage }) {
  const menuItems = [
    {
      id: "dashboard",
      label: "Dashboard",
    },
    {
      id: "discover",
      label: "Discover Jobs",
    },
    {
      id: "applications",
      label: "Applications",
    },
    {
      id: "interviews",
      label: "Interviews",
    },
    {
      id: "profile",
      label: "Profile & Resume",
    },
  ];

  // Updated by every request, plus a light check on start, every
  // 30 seconds, and when the window regains focus or the network
  // comes back.
  const connection = useSyncExternalStore(
    onConnectionChange,
    getConnectionState,
    getConnectionState
  );

  useEffect(() => {
    const check = () => {
      checkConnection();
    };

    check();

    const timer = setInterval(check, CONNECTION_CHECK_INTERVAL_MS);
    window.addEventListener("focus", check);
    window.addEventListener("online", check);
    window.addEventListener("offline", check);

    return () => {
      clearInterval(timer);
      window.removeEventListener("focus", check);
      window.removeEventListener("online", check);
      window.removeEventListener("offline", check);
    };
  }, []);

  return (
    <aside className="sidebar">
      <div className="sidebar-brand">
        <div className="brand-icon">AI</div>

        <div>
          <h2>Job Agent</h2>
          <p>Career Assistant</p>
        </div>
      </div>

      <nav className="sidebar-nav">
        {menuItems.map((item) => (
          <button
            key={item.id}
            className={
              activePage === item.id
                ? "sidebar-link active"
                : "sidebar-link"
            }
            onClick={() => setActivePage(item.id)}
          >
            {item.label}
          </button>
        ))}
      </nav>

      <ConnectionStatus state={connection} />
    </aside>
  );
}

export default Sidebar;

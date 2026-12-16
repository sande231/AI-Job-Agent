import { useCallback, useEffect, useRef, useState } from "react";

import { checkConnection } from "../../api";
import { BottomNavigation, MobileDrawer } from "./MobileNavigation";
import { readSidebarCollapsed, writeSidebarCollapsed } from "./navigation";
import Sidebar from "./Sidebar";
import TopHeader from "./TopHeader";

// Re-check the backend this often while the app is open.
const CONNECTION_CHECK_INTERVAL_MS = 30000;

const browserStorage = () => (typeof window === "undefined" ? null : window.localStorage);

// The page frame: desktop sidebar, top header, phone/tablet drawer and
// bottom navigation, and the main content area.
function AppLayout({
  activeItem,
  title,
  actions,
  onNavigate,
  onRefresh,
  profileName,
  children,
}) {
  const [collapsed, setCollapsed] = useState(() => readSidebarCollapsed(browserStorage()));
  const [menuOpen, setMenuOpen] = useState(false);
  const menuButtonRef = useRef(null);

  const toggleCollapsed = () => {
    setCollapsed((value) => {
      writeSidebarCollapsed(browserStorage(), !value);
      return !value;
    });
  };

  const closeMenu = useCallback(() => setMenuOpen(false), []);

  // The connection indicator: every request updates it; this adds a
  // light check on start, every 30 seconds, and when the window regains
  // focus or the network changes.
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

  useEffect(() => {
    document.title = `${title} · AI Job Agent`;
  }, [title]);

  return (
    <div className={`app-shell${collapsed ? " sidebar-collapsed" : ""}`}>
      <a className="skip-link" href="#main-content">
        Skip to content
      </a>

      <Sidebar
        activeItem={activeItem}
        onNavigate={onNavigate}
        collapsed={collapsed}
        onToggleCollapsed={toggleCollapsed}
        profileName={profileName}
      />

      <div className="app-body">
        <TopHeader
          title={title}
          actions={actions}
          onRefresh={onRefresh}
          onOpenProfile={() => onNavigate("profile")}
          onOpenMenu={() => setMenuOpen(true)}
          menuOpen={menuOpen}
          menuButtonRef={menuButtonRef}
          profileName={profileName}
        />

        <main className="app-main" id="main-content" tabIndex={-1}>
          {children}
        </main>
      </div>

      <MobileDrawer
        open={menuOpen}
        onClose={closeMenu}
        activeItem={activeItem}
        onNavigate={onNavigate}
        profileName={profileName}
        returnFocusRef={menuButtonRef}
      />

      <BottomNavigation activeItem={activeItem} onNavigate={onNavigate} />
    </div>
  );
}

export default AppLayout;

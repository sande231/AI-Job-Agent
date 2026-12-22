import { lazy } from "react";

import { DrawerUnavailable } from "./DrawerLoader";

// Phase 4D.1: how the Discover drawers are loaded (see DrawerLoader.jsx).

// The drawer's code, or - if it cannot be loaded - a stand-in that says so.
export function loadOrUnavailable(load, name) {
  return Promise.resolve()
    .then(load)
    .catch(() => ({
      default: function Unavailable({ onClose, onRetry }) {
        return <DrawerUnavailable name={name} onClose={onClose} onRetry={onRetry || onClose} />;
      },
    }));
}

// A lazy drawer whose failed load shows DrawerUnavailable. Each call makes a
// new one, so "Try again" (or opening it again) loads the code again.
export function lazyDrawer(load, name) {
  return lazy(() => loadOrUnavailable(load, name));
}

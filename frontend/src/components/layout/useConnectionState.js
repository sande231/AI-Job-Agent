import { useSyncExternalStore } from "react";

import { getConnectionState, onConnectionChange } from "../../api";

// The live backend connection state (updated by every request and by the
// checks AppLayout schedules).
export function useConnectionState() {
  return useSyncExternalStore(onConnectionChange, getConnectionState, getConnectionState);
}

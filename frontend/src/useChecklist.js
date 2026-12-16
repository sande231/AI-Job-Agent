import { useCallback, useEffect, useRef, useState } from "react";

import { apiRequest, getErrorMessage } from "./api";
import { withItemState } from "./preparation.js";

// The preparation checklist of one application: loaded once (GET), saved
// item by item when the user ticks something (PUT with the revision it
// started from, so two tabs never silently overwrite each other).
export function useChecklist(applicationId, api = apiRequest) {
  const [state, setState] = useState({ status: "loading", items: [], values: {}, revision: 0, editable: false, error: "", saving: null, saveError: "", savedAt: null });
  const revision = useRef(0);

  const load = useCallback(() => {
    let cancelled = false;
    api(`/applications/${applicationId}/preparation`)
      .then((data) => {
        if (cancelled) return;
        revision.current = data.revision;
        setState((current) => ({
          ...current,
          status: "ready",
          items: data.items || [],
          values: data.checklist || {},
          revision: data.revision,
          editable: Boolean(data.editable),
          savedAt: data.updated_at || null,
          error: "",
        }));
      })
      .catch((error) => {
        if (!cancelled) setState((current) => ({ ...current, status: "error", error: getErrorMessage(error) }));
      });
    return () => {
      cancelled = true;
    };
  }, [api, applicationId]);

  useEffect(() => load(), [load]);

  const reload = () => {
    setState((current) => ({ ...current, status: "loading", error: "" }));
    load();
  };

  const setItem = async (id, itemState) => {
    const before = state.values;
    const next = withItemState(before, id, itemState);
    // Shown at once; put back if the save fails.
    setState((current) => ({ ...current, values: next, saving: id, saveError: "" }));
    try {
      const data = await api(`/applications/${applicationId}/preparation`, {
        method: "PUT",
        body: { expected_revision: revision.current, checklist: next },
      });
      revision.current = data.revision;
      setState((current) => ({ ...current, values: data.checklist || {}, revision: data.revision, saving: null, savedAt: data.updated_at || null }));
    } catch (error) {
      const conflict = error?.code === "checklist_conflict";
      setState((current) => ({
        ...current,
        values: before,
        saving: null,
        saveError: conflict ? "The checklist was changed in another tab. It has been reloaded - check it and try again." : getErrorMessage(error),
      }));
      if (conflict) load();
    }
  };

  return { ...state, setItem, reload };
}

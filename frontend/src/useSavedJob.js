// One saved (discovered) job in the details panel: its latest saved
// analysis, "Get AI analysis" / "Reanalyze" (after the panel's consent dialog), and "Save to Applications".
//
// - Opening a job only reads GET /discovered-jobs/{id} (never the AI).
// - The AI runs only when the user presses the reanalyze button; the
//   backend reuses the saved analysis when it is already up to date.
// - Saving creates a "Saved" application with no applied date
//   (POST /discovered-jobs/{id}/apply). It never marks a job Applied.
//
// Render the component that uses this hook with key={job id}: a new job
// starts with fresh state, and a response for a job that is no longer
// shown is ignored (see acceptsResponse).

import { useEffect, useRef, useState } from "react";

import { apiRequest, getErrorMessage, isHttpStatus } from "./api.js";

// True when a GET /discovered-jobs/{id} response still belongs on screen.
export function acceptsResponse(requestedId, isActive, data) {
  return Boolean(isActive) && data?.job != null && String(data.job.id) === String(requestedId);
}

export function useSavedJob(job, { onUpdated, onSaved, onRemoved } = {}) {
  const id = job?.id ?? null;
  const [latest, setLatest] = useState(null);
  const [loadState, setLoadState] = useState({ loading: id !== null, error: "" });
  const [reanalyze, setReanalyze] = useState({ busy: false, message: "", error: "", kept: false });
  const [save, setSave] = useState({ busy: false, result: null, error: "" });
  const callbacks = useRef({ onUpdated, onSaved, onRemoved });

  useEffect(() => {
    callbacks.current = { onUpdated, onSaved, onRemoved };
  });

  useEffect(() => {
    if (id === null) {
      return undefined;
    }

    let active = true;

    apiRequest(`/discovered-jobs/${id}`)
      .then((data) => {
        if (acceptsResponse(id, active, data)) {
          setLatest(data.job);
          setLoadState({ loading: false, error: "" });
          callbacks.current.onUpdated?.(data.job);
        }
      })
      .catch((error) => {
        if (active) {
          setLoadState({ loading: false, error: getErrorMessage(error) });
        }
      });

    return () => {
      active = false;
    };
  }, [id]);

  const current = latest || job;

  const runReanalyze = async () => {
    if (id === null || reanalyze.busy) {
      return;
    }

    setReanalyze({ busy: true, message: "", error: "", kept: false });

    try {
      const result = await apiRequest(`/discovered-jobs/${id}/reanalyze`, { method: "POST" });

      if (result?.job) {
        setLatest(result.job);
        callbacks.current.onUpdated?.(result.job);
      }

      setReanalyze({
        busy: false,
        error: "",
        kept: false,
        message: result?.reused_saved_analysis
          ? result.message
          : "Job analysis refreshed successfully.",
      });
    } catch (error) {
      // Failed, unverified (502) or conflicting (409) answers never change
      // the saved analysis on the server.
      const kept = isHttpStatus(error, 502) || isHttpStatus(error, 409);
      setReanalyze({ busy: false, message: "", error: getErrorMessage(error), kept });
    }
  };

  const saveToApplications = async () => {
    if (id === null || save.busy || save.result) {
      return;
    }

    setSave({ busy: true, result: null, error: "" });

    try {
      const result = await apiRequest(`/discovered-jobs/${id}/apply`, { method: "POST" });
      const saved = { ...current, status: "Saved" };

      setLatest(saved);
      setSave({ busy: false, error: "", result: { applicationId: result?.application_id ?? null, already: false } });
      callbacks.current.onSaved?.(saved, result);
    } catch (error) {
      if (isHttpStatus(error, 409)) {
        // Already in Applications (other tab, double click, earlier save).
        const saved = { ...current, status: "Saved" };

        setLatest(saved);
        setSave({ busy: false, error: "", result: { applicationId: null, already: true, message: getErrorMessage(error) } });
        callbacks.current.onSaved?.(saved, null);
        return;
      }

      if (isHttpStatus(error, 404)) {
        callbacks.current.onRemoved?.(current);
      }

      setSave({ busy: false, result: null, error: getErrorMessage(error) });
    }
  };

  return {
    job: current,
    loading: loadState.loading && !latest,
    loadError: loadState.error,
    reanalyze: { ...reanalyze, run: runReanalyze },
    save: { ...save, run: saveToApplications },
  };
}

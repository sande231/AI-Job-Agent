// Data for the Interviews page: one read (GET /interviews) and every
// change to an interview round. The backend decides (it refuses what the
// lifecycle does not allow); after a change the data is read again so the
// page shows exactly what was stored.
//
// - One change per round/application at a time (double clicks are ignored).
// - A failed change leaves everything on screen as it was; the caller keeps
//   the user's text and shows the error.
// - Nothing here calls the AI, sends email or contacts anyone.
// - Nothing is stored in the browser.

import { useCallback, useEffect, useRef, useState } from "react";

import { apiRequest, getErrorMessage, isHttpStatus } from "./api.js";

export function useInterviews(api = apiRequest) {
  const [state, setState] = useState({ status: "loading", data: null, error: "" });
  const [pending, setPending] = useState(() => new Set());
  const pendingRef = useRef(new Set());
  const [message, setMessage] = useState(null);
  const messageId = useRef(0);

  const announce = useCallback((tone, text) => {
    messageId.current += 1;
    setMessage(text ? { tone, text, id: messageId.current } : null);
  }, []);

  const load = useCallback(
    async ({ showLoading = false } = {}) => {
      if (showLoading) setState((current) => ({ ...current, status: "loading", error: "" }));
      try {
        const data = await api("/interviews");
        setState({ status: "ready", data, error: "" });
        return true;
      } catch (error) {
        // A failed refresh keeps what is on screen; only an empty page
        // shows the error state.
        setState((current) => ({ ...current, status: current.data ? "ready" : "error", error: getErrorMessage(error) }));
        return false;
      }
    },
    [api]
  );

  useEffect(() => {
    let active = true;
    api("/interviews")
      .then((data) => {
        if (active) setState({ status: "ready", data, error: "" });
      })
      .catch((error) => {
        if (active) setState({ status: "error", data: null, error: getErrorMessage(error) });
      });
    return () => {
      active = false;
    };
  }, [api]);

  const setBusy = (key, busy) => {
    if (busy) pendingRef.current.add(key);
    else pendingRef.current.delete(key);
    setPending(new Set(pendingRef.current));
  };

  // Runs one request. Returns { ok, data, error, code }.
  const run = useCallback(
    async (key, request, success = "") => {
      if (pendingRef.current.has(key)) return { ok: false, duplicate: true, error: "This interview is still saving. Try again in a moment.", code: "duplicate" };
      setBusy(key, true);
      try {
        const data = await request();
        await load();
        if (success) announce("success", success);
        return { ok: true, data, error: "", code: "" };
      } catch (error) {
        if (isHttpStatus(error, 404)) await load();
        return { ok: false, error: getErrorMessage(error), code: error?.code || "" };
      } finally {
        setBusy(key, false);
      }
    },
    [announce, load]
  );

  const createRound = (applicationId, body) =>
    run(`app-${applicationId}`, () => api(`/applications/${applicationId}/interviews`, { method: "POST", body }), "Interview saved. Nothing was sent to the employer.");

  const updateRound = (round, body, success = "Interview updated.") =>
    run(`round-${round.id}`, () => api(`/interviews/${round.id}`, { method: "PUT", body: { expected_revision: round.revision, ...body } }), success);

  const cancelRound = (round) =>
    run(`round-${round.id}`, () => api(`/interviews/${round.id}/cancel`, { method: "POST", body: { expected_revision: round.revision, confirm: true } }), "Interview cancelled. Nobody was contacted.");

  const deleteRound = (round) =>
    run(`round-${round.id}`, () => api(`/interviews/${round.id}?expected_revision=${round.revision}&confirm=true`, { method: "DELETE" }), "Interview deleted.");

  const syncDate = (applicationId) =>
    run(`app-${applicationId}`, () => api(`/applications/${applicationId}/interviews/sync-date`, { method: "POST", body: { confirm: true } }), "The application now shows the interview rounds' date.");

  return {
    status: state.status,
    data: state.data,
    error: state.error,
    reload: load,
    pending,
    isPending: (key) => pending.has(key),
    message,
    announce,
    createRound,
    updateRound,
    cancelRound,
    deleteRound,
    syncDate,
  };
}

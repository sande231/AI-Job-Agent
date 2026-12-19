// Data for the Applications workspace: the list, the read-only status
// review, and every change (status, Mark as Applied, applied date,
// interview, notes, delete, add, materials).
//
// - The backend decides. A move is shown at once (optimistic) and put
//   back exactly as it was if the server refuses it or the request fails.
// - One change per application at a time: a second request while one
//   is running is ignored (no duplicate updates from double clicks or
//   repeated drops).
// - After a change the list is read again, so dates the server cleared
//   or kept are what is shown.
// - AI is used only by generateMaterials, which runs only when called
//   from its button. Loading, filtering and opening never call the AI.
// - Nothing is stored in the browser.

import { withConsent } from "./aiRequest.js";
import { useCallback, useEffect, useRef, useState } from "react";

import { apiRequest, getErrorMessage, isHttpStatus } from "./api.js";
import { NOT_SUBMITTED } from "./lifecycle.js";

const GONE = "This application no longer exists - it may have been deleted in another tab. The list was refreshed.";

export function useApplications() {
  const [list, setList] = useState({ status: "loading", items: [], error: "" });
  const [pending, setPending] = useState(() => new Set());
  const pendingRef = useRef(new Set());
  const [review, setReview] = useState({ status: "idle", data: null, error: "" });
  const [message, setMessage] = useState(null);
  const [materials, setMaterials] = useState({});
  const messageId = useRef(0);

  const announce = useCallback((tone, text) => {
    messageId.current += 1;
    setMessage(text ? { tone, text, id: messageId.current } : null);
  }, []);

  // ------------------------------------------------------------ reading

  const refresh = useCallback(async ({ showLoading = false } = {}) => {
    if (showLoading) {
      setList((current) => ({ ...current, status: "loading", error: "" }));
    }

    try {
      const data = await apiRequest("/applications");
      setList({ status: "ready", items: Array.isArray(data?.applications) ? data.applications : [], error: "" });
      return true;
    } catch (error) {
      // A failed refresh keeps what is on screen; only an empty page
      // shows the error state.
      setList((current) => ({ ...current, status: current.items.length ? "ready" : "error", error: getErrorMessage(error) }));
      return false;
    }
  }, []);

  const loadReview = useCallback(async ({ quiet = false } = {}) => {
    if (!quiet) {
      setReview((current) => ({ ...current, status: "loading", error: "" }));
    }

    try {
      const data = await apiRequest("/applications/status-review");
      setReview({ status: "ready", data, error: "" });
    } catch (error) {
      setReview((current) => ({ ...current, status: quiet && current.data ? "ready" : "error", error: quiet ? current.error : getErrorMessage(error) }));
    }
  }, []);

  useEffect(() => {
    let active = true;

    apiRequest("/applications")
      .then((data) => {
        if (active) setList({ status: "ready", items: Array.isArray(data?.applications) ? data.applications : [], error: "" });
      })
      .catch((error) => {
        if (active) setList({ status: "error", items: [], error: getErrorMessage(error) });
      });

    // Read-only check, for the "Needs review" filter and the button count.
    apiRequest("/applications/status-review")
      .then((data) => {
        if (active) setReview({ status: "ready", data, error: "" });
      })
      .catch(() => {});

    return () => {
      active = false;
    };
  }, []);

  // ------------------------------------------------------------ changing

  const setBusy = (id, busy) => {
    if (busy) pendingRef.current.add(id);
    else pendingRef.current.delete(id);
    setPending(new Set(pendingRef.current));
  };

  const patchItem = (id, patch) =>
    setList((current) => ({ ...current, items: current.items.map((item) => (item.id === id ? { ...item, ...patch } : item)) }));

  // Runs one request for one application. Returns { ok, error, data }.
  const run = useCallback(
    async (application, { request, optimistic = null, success = "", announceErrors = true }) => {
      const id = application.id;

      if (pendingRef.current.has(id)) {
        return { ok: false, duplicate: true, error: "" };
      }

      setBusy(id, true);

      if (optimistic) {
        patchItem(id, optimistic);
      }

      try {
        const data = await request();
        await refresh();
        if (success) announce("success", success);
        return { ok: true, data, error: "" };
      } catch (error) {
        // Put the record back exactly as it was before the attempt.
        if (optimistic) {
          setList((current) => ({ ...current, items: current.items.map((item) => (item.id === id ? application : item)) }));
        }

        if (isHttpStatus(error, 404)) {
          await refresh();
          announce("error", GONE);
          return { ok: false, gone: true, error: GONE };
        }

        const text = getErrorMessage(error);
        if (announceErrors) announce("error", text);
        return { ok: false, error: text };
      } finally {
        setBusy(id, false);
      }
    },
    [announce, refresh]
  );

  const name = (application) => `"${application.title || "Untitled position"}"`;

  const changeStatus = (application, status) =>
    run(application, {
      request: () => apiRequest(`/applications/${application.id}/status`, { method: "PUT", body: { status } }),
      optimistic: { status, ...(NOT_SUBMITTED.includes(status) ? { date_applied: null } : {}) },
      success: `${name(application)} moved to ${status}.`,
    });

  const markApplied = (application, dateApplied) =>
    run(application, {
      request: () => apiRequest(`/applications/${application.id}/mark-applied`, { method: "POST", body: { date_applied: dateApplied } }),
      optimistic: { status: "Applied", date_applied: dateApplied },
      success: `${name(application)} marked as applied on ${dateApplied}.`,
    });

  const correctDate = (application, dateApplied) =>
    run(application, {
      request: () => apiRequest(`/applications/${application.id}/applied-date`, { method: "PUT", body: { date_applied: dateApplied } }),
      success: `Applied date for ${name(application)} changed to ${dateApplied}.`,
      announceErrors: false,
    });

  const saveNotes = (application, notes) =>
    run(application, {
      request: () => apiRequest(`/applications/${application.id}/notes`, { method: "PUT", body: { notes } }),
      announceErrors: false,
    });

  const scheduleInterview = (application, interviewDate) =>
    run(application, {
      request: () => apiRequest(`/applications/${application.id}/interview`, { method: "PUT", body: { interview_date: interviewDate } }),
      success: `Interview saved for ${name(application)}.`,
      announceErrors: false,
    });

  const remove = async (application) => {
    const result = await run(application, {
      request: () => apiRequest(`/applications/${application.id}`, { method: "DELETE" }),
      success: `${name(application)} was deleted.`,
      announceErrors: false,
    });

    if (result.gone) {
      return { ok: true, error: "" };
    }

    return result;
  };

  // Adds a "Saved" application (never Applied, never with a date).
  const create = async (values) => {
    try {
      await apiRequest("/applications", {
        method: "POST",
        body: {
          title: values.title.trim(),
          company: values.company.trim(),
          description: (values.description || "").trim(),
          location: (values.location || "").trim() || null,
          job_url: (values.job_url || "").trim() || null,
          deadline: (values.deadline || "").trim() || null,
          status: "Saved",
          date_applied: null,
        },
      });
      await refresh();
      announce("success", `"${values.title.trim()}" was added as Saved.`);
      return { ok: true, error: "" };
    } catch (error) {
      return { ok: false, error: getErrorMessage(error) };
    }
  };

  // One AI request, only from its button. The result stays in memory
  // for this visit; it is not saved anywhere.
  const generateMaterials = async (application, consent) => {
    const result = await run(application, {
      request: () => apiRequest(withConsent(`/applications/${application.id}/generate-materials?confirm=true`, consent), { method: "POST" }),
      announceErrors: false,
    });

    if (result.ok && result.data?.materials) {
      setMaterials((current) => ({ ...current, [application.id]: result.data.materials }));
    }

    return result;
  };

  return {
    status: list.status,
    applications: list.items,
    error: list.error,
    refresh,
    pending,
    isPending: (id) => pending.has(id),
    review,
    loadReview,
    message,
    announce,
    materials,
    changeStatus,
    markApplied,
    correctDate,
    saveNotes,
    scheduleInterview,
    remove,
    create,
    generateMaterials,
  };
}

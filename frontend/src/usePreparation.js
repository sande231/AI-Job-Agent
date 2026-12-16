import { useCallback, useEffect, useState } from "react";

import { apiRequest, getErrorMessage, isHttpStatus } from "./api";

// Loads what the preparation workspace shows. Read-only requests only
// (GET): opening the workspace never changes the application and never
// calls the AI.
export function usePreparation(applicationId, api = apiRequest) {
  const [state, setState] = useState({ status: "loading", application: null, profile: null, analysis: { status: "none", job: null }, error: "" });

  const load = useCallback(() => {
    let cancelled = false;

    Promise.all([
      api("/applications"),
      api("/profile").catch((error) => {
        if (isHttpStatus(error, 404)) return null; // no profile yet
        throw error;
      }),
    ])
      .then(([list, profile]) => {
        if (cancelled) return;
        const application = (list?.applications || []).find((item) => item.id === applicationId) || null;

        if (!application) {
          setState({ status: "missing", application: null, profile, analysis: { status: "none", job: null }, error: "" });
          return;
        }

        const linked = Boolean(application.analysis_job_id);
        setState({ status: "ready", application, profile, analysis: { status: linked ? "loading" : "none", job: null }, error: "" });

        if (linked) {
          api(`/applications/${applicationId}/analysis`)
            .then((data) => {
              if (!cancelled) setState((current) => ({ ...current, analysis: { status: "ready", job: data?.job || null } }));
            })
            .catch((error) => {
              if (cancelled) return;
              setState((current) => ({
                ...current,
                analysis: isHttpStatus(error, 404) ? { status: "none", job: null } : { status: "error", job: null, error: getErrorMessage(error) },
              }));
            });
        }
      })
      .catch((error) => {
        if (!cancelled) setState((current) => ({ ...current, status: "error", error: getErrorMessage(error) }));
      });

    return () => {
      cancelled = true;
    };
  }, [api, applicationId]);

  useEffect(() => load(), [load]);

  const retry = () => {
    setState((current) => ({ ...current, status: "loading", error: "" }));
    load();
  };

  // After an explicit status change in the workspace.
  const replaceApplication = (application) => setState((current) => ({ ...current, application: { ...current.application, ...application } }));

  return { ...state, retry, replaceApplication };
}

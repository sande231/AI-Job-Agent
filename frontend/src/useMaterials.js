import { withConsent } from "./aiRequest.js";
import { useCallback, useEffect, useState } from "react";

import { apiRequest, getErrorMessage } from "./api";

// Saved materials of one application (cover letter, resume suggestions,
// professional answers). Loading and saving are free; only
// generateCoverLetter calls the AI, and only when the user asks.
export function useMaterials(applicationId, api = apiRequest) {
  const [state, setState] = useState({ status: "loading", documents: [], editable: false, error: "" });
  const base = `/applications/${applicationId}/documents`;

  const load = useCallback(() => {
    let cancelled = false;
    api(`/applications/${applicationId}/documents`)
      .then((data) => {
        if (!cancelled) setState({ status: "ready", documents: data.documents || [], editable: Boolean(data.editable), error: "" });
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
    setState((current) => ({ ...current, status: current.status === "ready" ? "ready" : "loading", error: "" }));
    load();
  };

  const put = (doc) =>
    setState((current) => {
      const summary = { ...doc };
      delete summary.versions; // the list keeps summaries only
      const others = current.documents.filter((item) => item.id !== doc.id);
      return { ...current, documents: [...others, summary] };
    });

  const drop = (documentId) => setState((current) => ({ ...current, documents: current.documents.filter((item) => item.id !== documentId) }));

  // Each action throws on failure (the caller shows the error and keeps
  // the user's text); on success the list is updated.
  const create = async (body) => {
    const doc = await api(base, { method: "POST", body });
    put(doc);
    return doc;
  };

  const update = async (documentId, body) => {
    const doc = await api(`${base}/${documentId}`, { method: "PUT", body });
    put(doc);
    return doc;
  };

  const restore = async (documentId, version, expectedRevision) => {
    const doc = await api(`${base}/${documentId}/restore`, { method: "POST", body: { version, expected_revision: expectedRevision } });
    put(doc);
    return doc;
  };

  const remove = async (documentId) => {
    await api(`${base}/${documentId}?confirm=true`, { method: "DELETE" });
    drop(documentId);
  };

  const getDocument = (documentId) => api(`${base}/${documentId}`);

  // Uses AI credits: only with the confirmation dialog's consent key.
  const generateCoverLetter = async (expectedRevision, consent) => {
    const data = await api(withConsent(`${base}/generate-cover-letter?confirm=true`, consent), {
      method: "POST",
      body: expectedRevision ? { expected_revision: expectedRevision } : {},
    });
    (data.documents || []).forEach(put);
    return data;
  };

  return { ...state, applicationId, reload, create, update, restore, remove, getDocument, generateCoverLetter };
}

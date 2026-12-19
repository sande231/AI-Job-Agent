// Data for the interview preparation workspace of one application:
// rounds, checklist and practice questions (GET /applications/{id}/interview-prep)
// and every change to them.
//
// - Opening the workspace only reads. The AI runs only from generate(),
//   which the page calls after the user confirmed.
// - A failed save changes nothing on screen; the caller keeps the text.
// - Checklist ticks show at once and are undone if saving fails.
// - Nothing is stored in the browser.

import { useCallback, useEffect, useRef, useState } from "react";

import { withConsent } from "./aiRequest.js";
import { apiRequest, getErrorMessage, isHttpStatus } from "./api.js";

const fail = (error) => ({ ok: false, error: getErrorMessage(error), code: error?.code || "" });

export function useInterviewPrep(applicationId, api = apiRequest) {
  const [state, setState] = useState({ status: "loading", data: null, error: "" });
  const busy = useRef(new Set());
  const [pending, setPending] = useState(() => new Set());
  const checklistQueue = useRef(Promise.resolve());

  const load = useCallback(
    async ({ quiet = false } = {}) => {
      if (!quiet) setState((current) => ({ ...current, status: current.data ? current.status : "loading", error: "" }));
      try {
        const data = await api(`/applications/${applicationId}/interview-prep`);
        setState({ status: "ready", data, error: "" });
        return true;
      } catch (error) {
        setState((current) => ({
          ...current,
          status: isHttpStatus(error, 404) ? "missing" : current.data ? "ready" : "error",
          error: getErrorMessage(error),
        }));
        return false;
      }
    },
    [api, applicationId]
  );

  useEffect(() => {
    let active = true;
    api(`/applications/${applicationId}/interview-prep`)
      .then((data) => active && setState({ status: "ready", data, error: "" }))
      .catch((error) => active && setState({ status: isHttpStatus(error, 404) ? "missing" : "error", data: null, error: getErrorMessage(error) }));
    return () => {
      active = false;
    };
  }, [api, applicationId]);

  const mark = (key, on) => {
    if (on) busy.current.add(key);
    else busy.current.delete(key);
    setPending(new Set(busy.current));
  };

  // One request per key at a time.
  const once = useCallback(async (key, task) => {
    if (busy.current.has(key)) return { ok: false, duplicate: true, error: "Still saving. Try again in a moment.", code: "duplicate" };
    mark(key, true);
    try {
      return await task();
    } catch (error) {
      return fail(error);
    } finally {
      mark(key, false);
    }
  }, []);

  const replaceQuestion = (question) =>
    setState((current) => ({ ...current, data: { ...current.data, questions: current.data.questions.map((item) => (item.id === question.id ? question : item)) } }));

  const replaceQuestions = (questions) => setState((current) => ({ ...current, data: { ...current.data, questions } }));

  // ---------------------------------------------------------------- checklist

  // The latest checklist values and revision, so quick ticks in a row are
  // saved one after another, each with the newest revision.
  const checklistRef = useRef(null);
  useEffect(() => {
    const checklist = state.data?.checklist;
    if (checklist && (!checklistRef.current || checklistRef.current.revision < checklist.revision || !checklistRef.current.queued)) {
      checklistRef.current = { values: { ...checklist.checklist }, revision: checklist.revision, queued: 0 };
    }
  }, [state.data?.checklist]);

  const setChecklistItem = (id, value) => {
    const ref = checklistRef.current;
    if (!ref) return Promise.resolve({ ok: false, error: "The checklist is not loaded." });
    const values = { ...ref.values };
    if (value === "todo") delete values[id];
    else values[id] = value;
    ref.values = values;
    ref.queued += 1;
    setState((current) => ({ ...current, data: { ...current.data, checklist: { ...current.data.checklist, checklist: values } } }));

    const run = async () => {
      try {
        const saved = await api(`/applications/${applicationId}/interview-prep/checklist`, { method: "PUT", body: { expected_revision: ref.revision, checklist: ref.values } });
        ref.revision = saved.revision;
        ref.queued -= 1;
        if (ref.queued === 0) setState((current) => ({ ...current, data: { ...current.data, checklist: saved } }));
        return { ok: true };
      } catch (error) {
        ref.queued = 0;
        checklistRef.current = null;
        await load({ quiet: true });
        return fail(error);
      }
    };
    const next = checklistQueue.current.then(run, run);
    checklistQueue.current = next;
    return next;
  };

  // ---------------------------------------------------------------- questions

  const addQuestion = (category, question) =>
    once(`add-${category}`, async () => {
      const created = await api(`/applications/${applicationId}/interview-questions`, { method: "POST", body: { category, question } });
      setState((current) => ({ ...current, data: { ...current.data, questions: [...current.data.questions, created] } }));
      return { ok: true, data: created };
    });

  const addStarter = (categories) =>
    once("starter", async () => {
      const result = await api(`/applications/${applicationId}/interview-questions/starter`, { method: "POST", body: { categories } });
      replaceQuestions(result.questions);
      return { ok: true, data: result };
    });

  const updateQuestion = (question, changes) =>
    once(`q-${question.id}`, async () => {
      try {
        const saved = await api(`/interview-questions/${question.id}`, { method: "PUT", body: { expected_revision: question.revision, ...changes } });
        replaceQuestion(saved);
        return { ok: true, data: saved };
      } catch (error) {
        if (isHttpStatus(error, 404)) await load({ quiet: true });
        return fail(error);
      }
    });

  const deleteQuestion = (question) =>
    once(`q-${question.id}`, async () => {
      await api(`/interview-questions/${question.id}?expected_revision=${question.revision}&confirm=true`, { method: "DELETE" });
      setState((current) => ({ ...current, data: { ...current.data, questions: current.data.questions.filter((item) => item.id !== question.id) } }));
      return { ok: true };
    });

  // Uses AI credits - call only after the user confirmed, with the
  // dialog's consent key (Phase 3G.1).
  const generate = (categories, roundId, consent) =>
    once("generate", async () => {
      const result = await api(withConsent(`/applications/${applicationId}/interview-questions/generate?confirm=true`, consent), { method: "POST", body: { categories, round_id: roundId || null } });
      replaceQuestions(result.questions);
      return { ok: true, data: result };
    });

  // ---------------------------------------------------------------- rounds

  const updateRound = (round, changes) =>
    once(`round-${round.id}`, async () => {
      try {
        const result = await api(`/interviews/${round.id}`, { method: "PUT", body: { expected_revision: round.revision, ...changes } });
        setState((current) => ({ ...current, data: { ...current.data, rounds: current.data.rounds.map((item) => (item.id === round.id ? result.round : item)) } }));
        return { ok: true, data: result.round };
      } catch (error) {
        if (isHttpStatus(error, 404)) await load({ quiet: true });
        return fail(error);
      }
    });

  // Uses AI credits - call only after the user confirmed. Not stored.
  const draftThankYou = (round, consent) =>
    once(`thanks-${round.id}`, async () => {
      const result = await api(withConsent(`/interviews/${round.id}/thank-you/generate?confirm=true`, consent), { method: "POST" });
      return { ok: true, data: result };
    });

  return {
    status: state.status,
    data: state.data,
    error: state.error,
    reload: load,
    isPending: (key) => pending.has(key),
    setChecklistItem,
    addQuestion,
    addStarter,
    updateQuestion,
    deleteQuestion,
    generate,
    updateRound,
    draftThankYou,
  };
}

// Per-application working memory for the preparation workspace:
// temporary personal-information changes and the open section.
//
// Memory only (a Map in this browser tab): never localStorage,
// sessionStorage, cookies or the backend. Gone when the tab is closed or
// reloaded - by design, since some of it is personal.

const store = new Map();

function entry(applicationId) {
  const key = String(applicationId);

  if (!store.has(key)) {
    store.set(key, { personal: {}, section: "overview", private: {} });
  }

  return store.get(key);
}

export function readPrepMemory(applicationId, field) {
  return entry(applicationId)[field];
}

export function writePrepMemory(applicationId, field, value) {
  entry(applicationId)[field] = value;
  return value;
}

export function clearPrepMemory(applicationId) {
  store.delete(String(applicationId));
}

// Private answers (work authorization, visa, salary...): typed by the
// user, kept only here, never sent anywhere.
export function clearPrivateAnswers(applicationId) {
  entry(applicationId).private = {};
}

export function hasPrivateAnswers(applicationId) {
  return Object.values(entry(applicationId).private || {}).some((value) => String(value ?? "").trim());
}

// Any application with private answers typed in this tab (for the
// "leave the page?" warning: they are lost on reload or close).
export function anyPrivateAnswers() {
  return [...store.keys()].some((key) => hasPrivateAnswers(key));
}

// Private answers are lost when the tab is closed or reloaded (by
// design): ask first. Installed once; checks at the moment of leaving.
let unloadInstalled = false;

export function installPrivateUnloadWarning(target = globalThis.window) {
  if (unloadInstalled || !target?.addEventListener) return false;
  target.addEventListener("beforeunload", (event) => {
    if (anyPrivateAnswers()) {
      event.preventDefault();
      event.returnValue = "";
    }
  });
  unloadInstalled = true;
  return true;
}

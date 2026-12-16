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
    store.set(key, { personal: {}, section: "overview" });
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

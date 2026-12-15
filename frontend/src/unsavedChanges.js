// Pages register "do I have unsaved edits?" checks here, so leaving
// the page (sidebar) or the tab asks first. Memory only.

const checks = new Map();

export function registerUnsaved(key, hasChanges) {
  checks.set(key, hasChanges);
  return () => checks.delete(key);
}

export function hasUnsavedChanges() {
  return [...checks.values()].some((check) => {
    try {
      return Boolean(check());
    } catch {
      return false;
    }
  });
}

export const LEAVE_MESSAGE =
  "You have unsaved profile changes. Leave this page and discard them?";

// true = OK to leave.
export function confirmLeave(confirm = globalThis.window?.confirm?.bind(globalThis.window)) {
  if (!hasUnsavedChanges()) {
    return true;
  }
  return confirm ? confirm(LEAVE_MESSAGE) : false;
}

let installed = false;

export function installBeforeUnload(target = globalThis.window) {
  if (installed || !target?.addEventListener) {
    return false;
  }
  target.addEventListener("beforeunload", (event) => {
    if (hasUnsavedChanges()) {
      event.preventDefault();
      event.returnValue = "";
    }
  });
  installed = true;
  return true;
}

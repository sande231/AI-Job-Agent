// Small in-memory notes that let "Back" return a page to where the user
// left it: a filter choice, or the window scroll position. Nothing is
// stored in the browser; a reload starts fresh.

const notes = new Map();

export function remember(key, value) {
  notes.set(key, value);
  return value;
}

export function recall(key, fallback) {
  return notes.has(key) ? notes.get(key) : fallback;
}

// Scroll the window to y once the page is tall enough (pages load their
// data after mounting). Gives up after `timeout` ms at the furthest point.
export function restoreScroll(y, { timeout = 3000, win = typeof window === "undefined" ? null : window } = {}) {
  if (!win || !(y > 0)) {
    return;
  }

  const started = Date.now();

  const attempt = () => {
    const max = win.document.documentElement.scrollHeight - win.innerHeight;

    if (max >= y || Date.now() - started > timeout) {
      win.scrollTo(0, Math.min(y, Math.max(max, 0)));
      return;
    }

    win.requestAnimationFrame(attempt);
  };

  win.requestAnimationFrame(attempt);
}

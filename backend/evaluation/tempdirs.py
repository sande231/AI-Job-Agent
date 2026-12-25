"""
Scoped temporary folders for the offline evaluations, benchmarks and legacy
recorders (Phase 4D release preparation).

Until now these scripts made folders with tempfile.mkdtemp() and never removed
them; about 9 GB had accumulated by Phase 4D FINAL. Every folder made here is
removed by the process that made it:

- at normal exit and after an uncaught exception (atexit);
- after Ctrl-C (KeyboardInterrupt ends the interpreter normally, so atexit runs);
- on SIGTERM and SIGHUP (the folders are removed, then the process ends by the
  same signal, as it would have without this module);
- at the end of a `with scoped(...)` block, whatever happens inside it.

Only folders this process made are removed: never a parent folder, never a
folder made by another process (a forked child does not remove its parent's
folders), never anything found by a pattern. A process killed with SIGKILL, or
a power cut, cannot clean up; its folders keep their prefix and can be removed
by hand.

To keep the folders of a run (for debugging), set JOB_AGENT_KEEP_TEMP=1: they
are then left in place and their paths are printed to stderr at exit. Results
written to a path the run was given (OUT.json, evaluation/results/) are never
in these folders and are never touched.
"""

import atexit
import contextlib
import os
import shutil
import signal
import sys
import tempfile
import threading

_made = []  # (pid, real path) of every folder made and not yet removed
_lock = threading.Lock()
_installed = []


def make(prefix, dir=None):
    """A new empty folder (tempfile.mkdtemp), removed when this process ends."""
    path = os.path.realpath(tempfile.mkdtemp(prefix=prefix, dir=dir))
    with _lock:
        _made.append((os.getpid(), path))
    _install()
    return path


def enter(prefix):
    """make(prefix), and make it the working folder."""
    path = make(prefix)
    os.chdir(path)
    return path


def made():
    """The folders this process made and has not removed yet."""
    pid = os.getpid()
    with _lock:
        return [path for owner, path in _made if owner == pid]


def remove(path):
    """Remove one folder this process made (refused for any other folder)."""
    path = os.path.realpath(path)
    with _lock:
        if (os.getpid(), path) not in _made:
            raise ValueError(f"not a folder made by this process: {path}")
        _made.remove((os.getpid(), path))
    _remove(path)


def cleanup():
    """Remove every folder this process made (newest first); kept, and listed, with JOB_AGENT_KEEP_TEMP=1."""
    pid = os.getpid()
    with _lock:
        mine = [path for owner, path in _made if owner == pid]
        _made[:] = [(owner, path) for owner, path in _made if owner != pid]
    if os.environ.get("JOB_AGENT_KEEP_TEMP") == "1":
        for path in mine:
            sys.stderr.write(f"kept temporary folder (JOB_AGENT_KEEP_TEMP=1): {path}\n")
        return
    for path in reversed(mine):
        _remove(path)


@contextlib.contextmanager
def scoped(prefix, dir=None, chdir=False):
    """A folder for the length of a with-block (the working folder too when chdir), then removed."""
    path = make(prefix, dir)
    previous = os.getcwd() if chdir else None
    if chdir:
        os.chdir(path)
    try:
        yield path
    finally:
        if chdir:
            with contextlib.suppress(OSError):
                os.chdir(previous)
        with contextlib.suppress(ValueError):
            remove(path)


def _remove(path):
    try:
        cwd = os.path.realpath(os.getcwd())
    except OSError:
        cwd = None
    if cwd and (cwd == path or cwd.startswith(path + os.sep)):
        os.chdir(os.path.dirname(path))  # never stay inside a folder being removed
    shutil.rmtree(path, ignore_errors=True)


def _on_signal(signum, frame):
    cleanup()
    signal.signal(signum, signal.SIG_DFL)
    os.kill(os.getpid(), signum)


def _install():
    with _lock:
        if _installed:
            return
        _installed.append(True)
    atexit.register(cleanup)
    if threading.current_thread() is threading.main_thread():
        for signum in (signal.SIGTERM, signal.SIGHUP):
            if signal.getsignal(signum) in (signal.SIG_DFL, None):
                signal.signal(signum, _on_signal)

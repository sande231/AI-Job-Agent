"""
Phase 4D release preparation: the offline evaluations, benchmarks and legacy
recorders remove the temporary folders they make (evaluation/tempdirs.py), on
normal completion, after an exception, after Ctrl-C and on SIGTERM or SIGHUP,
and never a folder they did not make. Every run here uses its own TMPDIR
(a pytest folder), synthetic files only.
"""

import json
import os
import signal
import subprocess
import sys
from pathlib import Path

import pytest

from evaluation import tempdirs

BACKEND = Path(__file__).resolve().parent

CHILD = r"""
import os, sys, time
sys.path.insert(0, {backend!r})
from evaluation import tempdirs
mode = sys.argv[1]
path = tempdirs.enter("t4dr-")
open("applications.db", "w").write("synthetic")
other = tempdirs.make("t4dr-other-")
os.makedirs(os.path.join(other, "nested", "deeper"))
print(path, flush=True)
print(other, flush=True)
if mode == "error":
    raise RuntimeError("synthetic failure")
if mode == "exit":
    sys.exit(3)
if mode == "fork":
    pid = os.fork()
    if pid == 0:
        sys.exit(0)  # the child runs the inherited atexit hooks: it must not remove the parent's folders
    os.waitpid(pid, 0)
    print("PARENT_STILL_HAS_FOLDERS", os.path.isdir(path) and os.path.isdir(other), flush=True)
if mode == "wait":
    print("READY", flush=True)
    time.sleep(120)
"""


def _env(tmp):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("OPENAI", "ADZUNA"))}
    env.update({"TMPDIR": str(tmp), "JOB_AGENT_TESTING": "1", "PYTHONDONTWRITEBYTECODE": "1",
                "PYTHONPATH": str(BACKEND)})
    return env


def _left(tmp, prefix="t4dr-"):
    return sorted(p.name for p in Path(tmp).iterdir() if p.name.startswith(prefix))


@pytest.fixture
def tmp(tmp_path):
    folder = tmp_path / "tmpdir"
    folder.mkdir()
    # Unrelated things in the same temporary folder: never touched.
    (folder / "t4dr-unrelated").mkdir()
    (folder / "t4dr-unrelated" / "keep.txt").write_text("not made by the run")
    (folder / "someone-elses-file.txt").write_text("keep")
    return folder


def _run(tmp, mode):
    return subprocess.run([sys.executable, "-c", CHILD.format(backend=str(BACKEND)), mode], cwd=tmp.parent,
                          env=_env(tmp), capture_output=True, text=True, timeout=60)


def _unrelated_kept(tmp):
    assert (tmp / "t4dr-unrelated" / "keep.txt").read_text() == "not made by the run"
    assert (tmp / "someone-elses-file.txt").read_text() == "keep"


@pytest.mark.parametrize("mode, code", [("ok", 0), ("error", 1), ("exit", 3)])
def test_folders_are_removed_on_success_failure_and_exit(tmp, mode, code):
    result = _run(tmp, mode)
    assert result.returncode == code, result.stderr
    made = result.stdout.split()[:2]
    assert all(Path(p).name.startswith("t4dr-") for p in made)
    assert not any(Path(p).exists() for p in made)
    assert _left(tmp) == ["t4dr-unrelated"]
    _unrelated_kept(tmp)
    if mode == "error":
        assert "synthetic failure" in result.stderr


@pytest.mark.parametrize("signum", [signal.SIGINT, signal.SIGTERM, signal.SIGHUP])
def test_folders_are_removed_when_the_run_is_interrupted(tmp, signum):
    process = subprocess.Popen([sys.executable, "-c", CHILD.format(backend=str(BACKEND)), "wait"], cwd=tmp.parent,
                               env=_env(tmp), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        made = [process.stdout.readline().strip(), process.stdout.readline().strip()]
        assert process.stdout.readline().strip() == "READY"
        assert all(Path(p).is_dir() for p in made)
        process.send_signal(signum)
        process.wait(timeout=30)
    finally:
        if process.poll() is None:
            process.kill()
    if signum == signal.SIGINT:
        assert process.returncode == -signal.SIGINT  # KeyboardInterrupt: Python exits by SIGINT after atexit
    else:
        assert process.returncode == -signum  # ends by the same signal, as without the module
    assert not any(Path(p).exists() for p in made)
    assert _left(tmp) == ["t4dr-unrelated"]
    _unrelated_kept(tmp)


def test_a_killed_run_cannot_clean_up_and_keeps_its_prefix(tmp):
    """SIGKILL cannot be caught: the documented limitation (the folders keep their prefix for removal by hand)."""
    process = subprocess.Popen([sys.executable, "-c", CHILD.format(backend=str(BACKEND)), "wait"], cwd=tmp.parent,
                               env=_env(tmp), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    made = [process.stdout.readline().strip(), process.stdout.readline().strip()]
    assert process.stdout.readline().strip() == "READY"
    process.kill()
    process.wait(timeout=30)
    assert all(Path(p).is_dir() and Path(p).name.startswith("t4dr-") for p in made)


def test_folders_are_kept_and_listed_only_when_asked(tmp):
    env = dict(_env(tmp), JOB_AGENT_KEEP_TEMP="1")
    result = subprocess.run([sys.executable, "-c", CHILD.format(backend=str(BACKEND)), "error"], cwd=tmp.parent, env=env,
                            capture_output=True, text=True, timeout=60)
    made = result.stdout.split()[:2]
    assert all(Path(p).is_dir() for p in made)
    assert all(f"kept temporary folder (JOB_AGENT_KEEP_TEMP=1): {p}" in result.stderr for p in made)


def test_a_forked_child_never_removes_its_parents_folders(tmp):
    result = _run(tmp, "fork")
    assert result.returncode == 0, result.stderr
    assert "PARENT_STILL_HAS_FOLDERS True" in result.stdout
    assert _left(tmp) == ["t4dr-unrelated"]


def test_scoped_folder_is_removed_after_the_block_even_after_an_error(tmp_path, monkeypatch):
    monkeypatch.setattr(tempdirs.tempfile, "tempdir", str(tmp_path))
    start = os.getcwd()
    with pytest.raises(RuntimeError):
        with tempdirs.scoped("t4dr-scoped-", chdir=True) as path:
            assert os.path.realpath(os.getcwd()) == path
            Path("applications.db").write_text("synthetic")
            raise RuntimeError("synthetic")
    assert not Path(path).exists()
    assert os.getcwd() == start
    assert path not in tempdirs.made()


def test_only_folders_made_by_this_process_can_be_removed(tmp_path, monkeypatch):
    monkeypatch.setattr(tempdirs.tempfile, "tempdir", str(tmp_path))
    other = tmp_path / "t4dr-not-mine"
    other.mkdir()
    with pytest.raises(ValueError):
        tempdirs.remove(str(other))
    assert other.is_dir()
    mine = tempdirs.make("t4dr-mine-")
    assert mine in tempdirs.made()
    tempdirs.remove(mine)
    assert not Path(mine).exists() and mine not in tempdirs.made()


def test_the_scripts_no_longer_call_mkdtemp_for_their_own_folders():
    """Every evaluation, benchmark and legacy recorder makes its top folder with evaluation/tempdirs.py; folders inside
    such a folder (tempfile.mkdtemp(dir=scratch)) go with it."""
    import re
    found = []
    for path in list((BACKEND / "evaluation").glob("*.py")) + list((BACKEND / "test_data").rglob("*.py")):
        if path.name == "tempdirs.py":
            continue
        for call in re.findall(r"tempfile\.mkdtemp\([^)]*\)", path.read_text(encoding="utf-8")):
            if "dir=" not in call:
                found.append(f"{path.name}: {call}")
    assert found == []


def _run_script(tmp, code):
    return subprocess.run([sys.executable, "-c", code], cwd=tmp.parent, env=_env(tmp), capture_output=True, text=True,
                          timeout=300)


def test_the_baseline_runner_leaves_no_folder(tmp):
    result = _run_script(tmp, "from evaluation import run_baseline\nrun_baseline._make_safe()\n"
                              "import os\nopen('marker', 'w').write('synthetic')\nprint(os.getcwd())")
    assert result.returncode == 0, result.stderr
    assert Path(result.stdout.split()[-1]).name.startswith("job-agent-eval-")
    assert [p.name for p in tmp.iterdir() if p.name.startswith("job-agent-eval-")] == []


def test_the_reliability_runner_leaves_no_folder_also_after_a_failure(tmp):
    code = ("import json\nfrom evaluation import phase4d_reliability as r\n"
            "first = json.loads(r.DATASET.read_text())['scenarios'][0]['id']\n"
            "out = r.evaluate(only={first})\nprint('SCENARIOS', out['scenarios'])\n"
            "raise SystemExit('synthetic failure after the run')")
    result = _run_script(tmp, code)
    assert "SCENARIOS 1" in result.stdout, result.stderr[-2000:]
    assert result.returncode == 1
    assert [p.name for p in tmp.iterdir() if p.name.startswith("phase4d-")] == []
    _unrelated_kept(tmp)

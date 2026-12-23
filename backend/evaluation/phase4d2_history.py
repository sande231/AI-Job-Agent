"""
Phase 4D.2: what the experience attribution changes (posting reader rules
4d2.1, matching rules 4d2.1) do to the historical evaluations they change,
recorded apart from them.

The original results files are never rewritten: each still reproduces exactly
with the version that made it (Phase 4D.1, commit 2a64a9c, for the matching
evaluations; see docs/PHASE4D2_EXPERIENCE_ATTRIBUTION.md). This writes the
current results next to them, with every difference listed:

    results/phase4d2_current/<name>.json
    results/phase4d2_current/differences.json

The Phase 4D.1 current record (results/phase4d1_current/, reader 4d1.2) is
the predecessor of the 3C.1, 4C freshness and 4D salary files here; the
differences for those are listed against it.

    cd <an empty temporary folder>
    JOB_AGENT_TESTING=1 PYTHONPATH=<repo>/backend <repo>/backend/venv/bin/python -m evaluation.phase4d2_history [--check]
"""

import argparse
import json
import logging
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
HERE = BACKEND / "evaluation"
RESULTS = HERE / "results"
OUT = RESULTS / "phase4d2_current"


def _runs():
    from evaluation import phase3c1, phase3e, phase3f, phase3g, phase3g1, phase3g2, phase4c_freshness, phase4d_salary
    previous = RESULTS / "phase4d1_current"
    return {
        "phase3e_dev": (phase3e.RESULTS_PATH, phase3e.dev_results),
        "phase3e_set3a": (phase3e.SET3A_PATH, phase3e.run_set3a),
        "phase3f_dev": (phase3f.RESULTS_PATH, phase3f.dev_results),
        "phase3g_dev": (phase3g.RESULTS_PATH, phase3g.dev_results),
        "phase3g1_dev": (phase3g1.RESULTS_PATH, phase3g1.dev_results),
        "phase3g2_dev": (phase3g2.RESULTS_PATH, phase3g2.dev_results),
        "phase3c1_evaluation": (previous / "phase3c1_evaluation.json", phase3c1.current),
        "phase4c_freshness": (previous / "phase4c_freshness.json", lambda: phase4c_freshness.evaluate(phase4c_freshness.DATASET)),
        "phase4c_freshness_variants": (previous / "phase4c_freshness_variants.json",
                                       lambda: phase4c_freshness.evaluate(phase4c_freshness.VARIANTS)),
        "phase4d_salary": (previous / "phase4d_salary.json", phase4d_salary.evaluate),
    }


def differences(old, new, path=""):
    """Every leaf that differs, as [path, before, current]."""
    out = []
    if type(old) is not type(new):
        return [[path, old, new]]
    if isinstance(old, dict):
        for key in sorted(set(old) | set(new)):
            if key not in old or key not in new:
                out.append([f"{path}/{key}", old.get(key), new.get(key)])
            else:
                out.extend(differences(old[key], new[key], f"{path}/{key}"))
    elif isinstance(old, list):
        if len(old) != len(new):
            out.append([f"{path} (length)", len(old), len(new)])
        for index, (a, b) in enumerate(zip(old, new)):
            out.extend(differences(a, b, f"{path}[{index}]"))
    elif old != new:
        out.append([path, old, new])
    return out


def _version_only(diff):
    """A difference that is only a rules version string."""
    _, old, new = diff
    return isinstance(old, str) and isinstance(new, str) and {old, new} <= {"3g.3", "4d2.1", "4d1.2", "4d1.1"}


def build():
    from services import job_matching, job_understanding
    files, diffs = {}, {}
    for name, (before_path, run) in _runs().items():
        current = json.loads(json.dumps(run(), ensure_ascii=False))
        files[name] = json.dumps(current, indent=1, ensure_ascii=False) + "\n"
        before = json.loads(before_path.read_text(encoding="utf-8"))
        found = differences(before, current)
        diffs[name] = {"compared_with": str(before_path.relative_to(HERE)),
                       "version_strings_only": all(_version_only(d) for d in found),
                       "count": len(found), "differences": found}
    files["differences"] = json.dumps({"reader_rules": job_understanding.RULES_VERSION,
                                       "matching_rules": job_matching.MATCHING_RULES_VERSION, "files": diffs},
                                      indent=1, ensure_ascii=False) + "\n"
    return files


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    if Path.cwd().resolve() == BACKEND.resolve():
        sys.exit("Run from an empty temporary folder, not from backend/.")
    logging.disable(logging.WARNING)
    sys.path.insert(0, str(BACKEND))
    files = build()
    if args.check:
        same = all((OUT / f"{name}.json").exists() and (OUT / f"{name}.json").read_text(encoding="utf-8") == text
                   for name, text in files.items())
        print("phase4d2 current results reproduced exactly" if same else "phase4d2 current results DIFFERENT")
        return 0 if same else 1
    OUT.mkdir(exist_ok=True)
    for name, text in files.items():
        (OUT / f"{name}.json").write_text(text, encoding="utf-8")
    summary = json.loads(files["differences"])["files"]
    for name, item in summary.items():
        print(f"{name}: {item['count']} differences" + (" (version strings only)" if item["version_strings_only"] else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

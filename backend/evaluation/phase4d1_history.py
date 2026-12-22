"""
Phase 4D.1: what the corrected salary reader (rules 4d1.1) does to the
historical evaluations it changes, recorded apart from them.

The original results files are never rewritten: each still reproduces
exactly with the version that made it (rules 4c.1, commit 9a4c9a7; see
docs/PHASE4D1_SALARY_AND_RESILIENCE.md). This writes the current reader's
results next to them, with every difference listed:

    results/phase4d1_current/phase3c1_evaluation.json
    results/phase4d1_current/phase4c_freshness.json
    results/phase4d1_current/phase4c_freshness_variants.json
    results/phase4d1_current/phase4d_salary.json
    results/phase4d1_current/differences.json

    cd <an empty temporary folder>
    JOB_AGENT_TESTING=1 PYTHONPATH=<repo>/backend <repo>/backend/venv/bin/python -m evaluation.phase4d1_history [--check]
"""

import argparse
import json
import logging
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
HERE = BACKEND / "evaluation"
OUT = HERE / "results" / "phase4d1_current"


def _runs():
    from evaluation import phase3c1, phase4c_freshness, phase4d_salary
    return {
        "phase3c1_evaluation": (phase3c1.RESULTS_PATH, phase3c1.current),
        "phase4c_freshness": (phase4c_freshness.RESULTS, lambda: phase4c_freshness.evaluate(phase4c_freshness.DATASET)),
        "phase4c_freshness_variants": (phase4c_freshness.VARIANT_RESULTS,
                                       lambda: phase4c_freshness.evaluate(phase4c_freshness.VARIANTS)),
        "phase4d_salary": (phase4d_salary.RESULTS, phase4d_salary.evaluate),
    }


def differences(old, new, path=""):
    """Every leaf that differs, as [path, original, current]."""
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


def build():
    files, diffs = {}, {}
    for name, (original_path, run) in _runs().items():
        current = json.loads(json.dumps(run(), ensure_ascii=False))
        files[name] = json.dumps(current, indent=1, ensure_ascii=False) + "\n"
        original = json.loads(original_path.read_text(encoding="utf-8"))
        diffs[name] = {"original": f"results/{original_path.name}", "differences": differences(original, current)}
    files["differences"] = json.dumps({"reader_rules": "4d1.1", "files": diffs}, indent=1, ensure_ascii=False) + "\n"
    return files


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    if Path.cwd().resolve() == BACKEND.resolve():
        sys.exit("Run from an empty temporary folder, not from backend/.")
    logging.disable(logging.WARNING)
    files = build()
    if args.check:
        same = all((OUT / f"{name}.json").exists() and (OUT / f"{name}.json").read_text(encoding="utf-8") == text
                   for name, text in files.items())
        print("phase4d1 current results reproduced exactly" if same else "DIFFERENT")
        return 0 if same else 1
    OUT.mkdir(exist_ok=True)
    for name, text in files.items():
        (OUT / f"{name}.json").write_text(text, encoding="utf-8")
    for name, entry in json.loads(files["differences"])["files"].items():
        print(f"{name}: {len(entry['differences'])} differences from {entry['original']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

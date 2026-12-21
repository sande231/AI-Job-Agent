"""
Phase 4C: every value of the Phase 3C.1 "current" results that changed
when the salary reading stopped guessing (rules 3c1.2 -> 4c.1).

    venv/bin/python -m evaluation.phase4c_salary_changes [--check]

Compares results/phase3c1_results_rules_3c1_2.json with
results/phase3c1_results.json, and results/phase3c1_evaluation_rules_3c1_2.json
with results/phase3c1_evaluation.json, and writes
results/phase4c_salary_changes.json: each changed path, before, after.
The frozen first runs and the old current files are never rewritten.
"""

import json
import sys

from evaluation import dataset

RESULTS = dataset.HERE / "results"
PAIRS = (("phase3c1_results_rules_3c1_2.json", "phase3c1_results.json"),
         ("phase3c1_evaluation_rules_3c1_2.json", "phase3c1_evaluation.json"))
OUT = RESULTS / "phase4c_salary_changes.json"


def differences(before, after, path=""):
    if isinstance(before, dict) and isinstance(after, dict):
        for key in sorted(set(before) | set(after), key=str):
            yield from differences(before.get(key, "<absent>"), after.get(key, "<absent>"), f"{path}/{key}")
    elif isinstance(before, list) and isinstance(after, list) and len(before) == len(after):
        for index, (a, b) in enumerate(zip(before, after)):
            yield from differences(a, b, f"{path}[{index}]")
    elif before != after:
        yield {"path": path, "before": before, "after": after}


def classify_error(error):
    """
    Why one compensation reading no longer matches its frozen label: the
    labels (unchanged) record the Phase 3C convention - "USD" for "$" and
    "year" for large amounts - so each difference is named.
    """
    expected, got = error.get("expected") or [], error.get("got") or []
    if len(expected) != len(got):
        return "other"
    kinds = set()
    for want, have in zip(expected, got):
        for key in ("kind", "min", "max"):
            if want.get(key) != have.get(key):
                return "other"
        if want.get("currency") != have.get("currency"):
            kinds.add("currency_not_stated" if have.get("currency") is None and want.get("currency") == "USD"
                      else "other")
        if want.get("period") != have.get("period"):
            kinds.add("period_not_stated" if have.get("period") is None and want.get("period") == "year"
                      else "other")
    if "other" in kinds:
        return "other"
    return "+".join(sorted(kinds)) or "same"


def explain(report_file):
    """Counts of the reasons behind every compensation error (Phase 3C.1 evaluation)."""
    counts = {}

    def walk(node, path):
        if isinstance(node, dict):
            if path.endswith("/compensation") and isinstance(node.get("errors"), list):
                reasons = {}
                for error in node["errors"]:
                    reason = classify_error(error)
                    reasons[reason] = reasons.get(reason, 0) + 1
                counts[path] = reasons
            for key, value in node.items():
                walk(value, f"{path}/{key}")

    walk(report_file, "")
    return counts


def report():
    files = {}
    for old, new in PAIRS:
        changes = list(differences(json.loads((RESULTS / old).read_text(encoding="utf-8")),
                                   json.loads((RESULTS / new).read_text(encoding="utf-8"))))
        files[new] = {"compared_with": old, "changed_values": len(changes), "changes": changes}
        reasons = explain(json.loads((RESULTS / new).read_text(encoding="utf-8")))
        if reasons:
            files[new]["compensation_error_reasons"] = reasons
    return {
        "about": "Phase 4C salary reading (rules 4c.1): '$' alone is no longer read as US dollars, amounts of "
                 "1,000 or more (or 'k') are no longer read as per year, the job board's amounts get no currency "
                 "or period, 'per day' is read. Matching and ranking do not use salary.",
        "files": files,
    }


def main():
    text = json.dumps(report(), indent=1, ensure_ascii=False) + "\n"
    if "--check" in sys.argv:
        same = OUT.exists() and OUT.read_text(encoding="utf-8") == text
        print("same" if same else "DIFFERENT")
        return 0 if same else 1
    OUT.write_text(text, encoding="utf-8")
    data = json.loads(text)
    for name, entry in data["files"].items():
        print(f"{name}: {entry['changed_values']} changed values")
        for path, reasons in (entry.get("compensation_error_reasons") or {}).items():
            print(f"  {path}: {reasons}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

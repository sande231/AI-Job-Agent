"""
Phase 4D.2.4: the qualification evaluation (labels 4d24.1,
ground_truth/phase4d24_qualification_policy.md).

    cd <an empty temporary folder>
    JOB_AGENT_TESTING=1 PYTHONPATH=<repo>/backend <repo>/backend/venv/bin/python -m evaluation.phase4d24_qualification [option]

Sets:
- Development: postings_dev, e2e_dev (labels 4d24.1).
- Regression (development use; every earlier set, read from its own file,
  labels as frozen): postings_4d23_dev, e2e_4d23_dev, postings_4d22_dev,
  postings_4d22_regression, postings_4d21_dev, e2e_4d22_dev, and the exposed
  held-out sets postings_exposed_4d21, postings_exposed_4d22,
  e2e_exposed_4d22, postings_exposed_4d23, e2e_exposed_4d23 (reported apart;
  never fresh validation).
- Fresh held-out: postings_heldout, e2e_heldout (labels 4d24.1).

Options:
- (no option): development and regression -> results/phase4d24_qualification.json.
  Refused once the held-out sets have been run.
- --before: the same with the code before Phase 4D.2.4 (rules 4d21.3), recorded
  first -> results/phase4d24_qualification_before.json.
- --heldout-once: the fresh held-out sets, ONE time after the code is frozen
  -> results/phase4d24_qualification_heldout.json. Refuses to run again.
- --heldout-original: the held-out sets with the 4d21.3 code, AFTER the
  held-out run -> results/phase4d24_qualification_heldout_original.json.
- --after-freeze: development sets for code changed after the held-out run.
- --check: every recorded file is reproduced exactly (a file made with another
  version says so).

The held-out files are named only in HELDOUT; load() refuses them outside
--heldout-once and --heldout-original, and development output never prints
held-out examples, labels or predictions.

Nothing is fetched; no AI; no database.
"""

import argparse
import json
import sys
from pathlib import Path

from evaluation import phase4d22_qualification as base
from evaluation import phase4d23_qualification as previous

BACKEND = Path(__file__).resolve().parent.parent
HERE = BACKEND / "evaluation"
DATA = HERE / "dataset"
DEV = {
    "postings_dev": DATA / "qualification_phase4d24_dev.json",
    "e2e_dev": DATA / "qualification_phase4d24_e2e_dev.json",
    "postings_4d23_dev": DATA / "qualification_phase4d23_dev.json",
    "e2e_4d23_dev": DATA / "qualification_phase4d23_e2e_dev.json",
    "postings_4d22_dev": DATA / "qualification_phase4d22_dev.json",
    "postings_4d22_regression": DATA / "qualification_phase4d22_regression.json",
    "postings_4d21_dev": DATA / "qualification_phase4d21_dev.json",
    "e2e_4d22_dev": DATA / "qualification_phase4d22_e2e_dev.json",
    "postings_exposed_4d21": DATA / "qualification_phase4d21_heldout.json",
    "postings_exposed_4d22": DATA / "qualification_phase4d22_heldout.json",
    "e2e_exposed_4d22": DATA / "qualification_phase4d22_e2e_heldout.json",
    "postings_exposed_4d23": DATA / "qualification_phase4d23_heldout.json",
    "e2e_exposed_4d23": DATA / "qualification_phase4d23_e2e_heldout.json",
}
HELDOUT = {"postings_heldout": DATA / "qualification_phase4d24_heldout.json",
           "e2e_heldout": DATA / "qualification_phase4d24_e2e_heldout.json"}
RESULTS = HERE / "results" / "phase4d24_qualification.json"
BEFORE = HERE / "results" / "phase4d24_qualification_before.json"
HELDOUT_RESULTS = HERE / "results" / "phase4d24_qualification_heldout.json"
HELDOUT_ORIGINAL = HERE / "results" / "phase4d24_qualification_heldout_original.json"
AFTER_FREEZE = HERE / "results" / "phase4d24_qualification_after_freeze.json"
REPORTED_ONLY = {"postings_exposed_4d21", "postings_exposed_4d22", "e2e_exposed_4d22", "postings_exposed_4d23",
                 "e2e_exposed_4d23"}
RELATED_TEXT = "Related experience — needs confirmation."
# Applicant categories (policy section 4); earlier sets are grouped by the same table from their kinds.
CATEGORIES = {
    "student": ("degree_in_progress", "student_with_experience"),
    "recent_graduate": ("degree_no_experience", "different_discipline", "related_field", "field_not_shown"),
    "experienced": ("experience_no_degree", "both", "experience_same_kind", "comparable_duties", "incomplete_employment"),
    "career_changer": ("transferable", "experience_unrelated", "same_area_other_occupation", "insufficient_duration",
                       "changer_new_degree"),
    "incomplete_profile": ("neither_complete", "incomplete_education"),
}
CATEGORY_OF = {kind: cat for cat, kinds in CATEGORIES.items() for kind in kinds}
_ALLOW_HELDOUT = False


def versions():
    from services import career_areas
    return dict(base.versions(), career_areas=career_areas.RULES_VERSION)


def load(name):
    if name in HELDOUT:
        if not _ALLOW_HELDOUT:
            raise SystemExit(f"refused: {name} is held out (only --heldout-once and --heldout-original read it)")
        path = HELDOUT[name]
    else:
        path = DEV[name]
    return json.loads(path.read_text(encoding="utf-8"))["cases"]


# ------------------------------------------------------------------ postings

def predict_posting(case):
    return previous.predict_posting(case)


def score_postings(cases, predictions):
    return previous.score_postings(cases, predictions)


# ---------------------------------------------------------------- end to end

def predict_e2e(case):
    return base.predict_e2e(case)


def _shows_related(p):
    return any(RELATED_TEXT in (p.get(k) or "") for k in ("degree_outcome_text", "experience_text"))


def score_e2e(cases, predictions):
    result = previous.score_e2e(cases, predictions)
    by_id = {r["id"]: r for r in result["rows"]}
    cats = {}
    t = {"related_expected": 0, "related_shown": 0, "related_shown_unexpected": 0}
    for case in cases:
        e, p, row = case["expected"], predictions[case["id"]], by_id[case["id"]]
        kind = case["candidate"]["kind"]
        cat = e.get("category") or CATEGORY_OF.get(kind, "other")
        entry = cats.setdefault(cat, {"cases": 0, "correct": 0, "claims": 0, "false_gaps": 0, "missed_gaps": 0,
                                      "decidable": 0, "decided": 0, "shown_needs_information": 0})
        ok = e["outcome"] == p["outcome"] and (e["outcome"] != "met" or e["path"] is None or e["path"] == p["path"])
        entry["cases"] += 1
        entry["correct"] += ok
        entry["claims"] += p["outcome"] == "met" and e["outcome"] != "met"
        entry["false_gaps"] += p["outcome"] == "not_met" and e["outcome"] != "not_met"
        entry["missed_gaps"] += e["outcome"] == "not_met" and p["outcome"] != "not_met"
        entry["shown_needs_information"] += p["outcome"] == "needs_information"
        if e["outcome"] in ("met", "not_met"):
            entry["decidable"] += 1
            entry["decided"] += p["outcome"] in ("met", "not_met")
        shown = _shows_related(p)
        if e.get("related_shown"):
            t["related_expected"] += 1
            t["related_shown"] += shown
            if not shown:
                row["problems"].append("related experience not shown as needing confirmation")
        elif "related_shown" in e and shown and e["outcome"] != "needs_information":
            t["related_shown_unexpected"] += 1

    def ratio(a, b):
        return round(a / b, 3) if b else None

    result["metrics"]["by_category"] = {
        cat: {"accuracy": ratio(v["correct"], v["cases"]), "correct": f"{v['correct']}/{v['cases']}", "unsupported_claims": v["claims"],
              "false_gaps": v["false_gaps"], "missed_gaps": v["missed_gaps"], "coverage": ratio(v["decided"], v["decidable"]),
              "uncertainty_rate": ratio(v["shown_needs_information"], v["cases"])}
        for cat, v in sorted(cats.items())}
    if t["related_expected"] or any("related_shown" in c["expected"] for c in cases):
        result["metrics"]["related_shown"] = f"{t['related_shown']}/{t['related_expected']}"
    result["counts"].update(t)
    result["cases_with_problems"] = sum(1 for r in result["rows"] if r["problems"])
    return result


# ------------------------------------------------------------------ the runs

def evaluate(names):
    report = {"versions": versions(), "sets": {}}
    for name in names:
        cases = load(name)
        if name.startswith("postings"):
            report["sets"][name] = score_postings(cases, {c["id"]: predict_posting(c) for c in cases})
        else:
            report["sets"][name] = score_e2e(cases, {c["id"]: predict_e2e(c) for c in cases})
    return report


def targets(report):
    """Policy section 7, T1-T8 (T9 is evaluation/phase4d24_ranking.py)."""
    out = {}
    for name, result in report["sets"].items():
        m = result["metrics"]
        if name in REPORTED_ONLY:
            out[name] = {"reported_only": True}
            continue
        checks = {}
        if name.startswith("postings"):
            checks["T1_clear_alternative_accuracy"] = m["clear_alternative_accuracy"] is None or m["clear_alternative_accuracy"] >= 0.95
            checks["T2_required_years_precision"] = m["required_years_precision"] is None or m["required_years_precision"] >= 0.98
            checks["T3_required_years_recall"] = m["required_years_recall"] is None or m["required_years_recall"] >= 0.95
            checks["T4_invented_mandatory_years"] = m["invented_years"] == 0
            checks["T5_preferred_as_mandatory"] = m["preferred_as_required"] == 0
        else:
            checks["T6_unsupported_claims"] = m["unsupported_claims"] == 0
            checks["T7_false_gaps"] = m["false_gaps"] == 0
            checks["T8_unsupported_strong"] = m["unsupported_strong"] == 0
        out[name] = checks
    return out


def dump(report):
    return json.dumps(report, indent=1, ensure_ascii=False, default=str) + "\n"


def _summary(report):
    for name, result in report["sets"].items():
        if name in HELDOUT and not _ALLOW_HELDOUT:
            continue
        m = {k: v for k, v in result["metrics"].items() if k not in ("by_kind", "by_category")}
        print(name, json.dumps(m, ensure_ascii=False), "problems:", result["cases_with_problems"])
        if "by_category" in result["metrics"]:
            print("   by category", json.dumps({k: v["correct"] for k, v in result["metrics"]["by_category"].items()}))
            print("   by kind", json.dumps(result["metrics"]["by_kind"]))
    print("targets", json.dumps(report["targets"]))


def main(argv=None):
    global _ALLOW_HELDOUT
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    for flag in ("--before", "--heldout-once", "--heldout-original", "--after-freeze", "--check"):
        group.add_argument(flag, action="store_true")
    args = parser.parse_args(argv)
    if Path.cwd().resolve() == BACKEND.resolve():
        sys.exit("Run from an empty temporary folder, not from backend/.")
    import logging
    logging.disable(logging.WARNING)
    if args.before and BEFORE.exists():
        sys.exit("The before-results are recorded once, with the code before Phase 4D.2.4.")
    dev_names = list(DEV)
    if args.check:
        same = True
        for path, names, held in ((BEFORE, dev_names, False), (RESULTS, dev_names, False), (AFTER_FREEZE, dev_names, False),
                                  (HELDOUT_RESULTS, list(HELDOUT), True), (HELDOUT_ORIGINAL, list(HELDOUT), True)):
            if not path.exists():
                continue
            saved = json.loads(path.read_text(encoding="utf-8"))
            if saved["versions"] != versions():
                print(f"{path.name}: made with {saved['versions']}; reproduce it with that version")
                continue
            _ALLOW_HELDOUT = held
            report = evaluate(names)
            report["targets"] = targets(report)
            if "heldout_run" in saved:
                report["heldout_run"] = saved["heldout_run"]
            ok = dump(report) == path.read_text(encoding="utf-8")
            same &= ok
            print(f"{path.name}: {'same' if ok else 'DIFFERENT'}")
        return 0 if same else 1
    if args.heldout_once or args.heldout_original:
        out = HELDOUT_RESULTS if args.heldout_once else HELDOUT_ORIGINAL
        if out.exists():
            raise SystemExit(f"refused: {out.name} exists (the held-out sets are run once)")
        if args.heldout_original and not HELDOUT_RESULTS.exists():
            raise SystemExit("refused: run --heldout-once first")
        _ALLOW_HELDOUT = True
        report = evaluate(list(HELDOUT))
        report["targets"] = targets(report)
        report["heldout_run"] = {"once": True, "original_code": bool(args.heldout_original)}
    else:
        if HELDOUT_RESULTS.exists() and not (args.before or args.after_freeze):
            raise SystemExit("refused: the held-out sets have been run; use --after-freeze")
        out = BEFORE if args.before else AFTER_FREEZE if args.after_freeze else RESULTS
        report = evaluate(dev_names)
        report["targets"] = targets(report)
    out.write_text(dump(report), encoding="utf-8")
    _summary(report)
    print("wrote", out.name)
    return 0


if __name__ == "__main__":
    sys.exit(main())

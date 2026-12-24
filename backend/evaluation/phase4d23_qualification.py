"""
Phase 4D.2.3: the qualification evaluation (labels 4d23.1,
ground_truth/phase4d23_qualification_policy.md).

    cd <an empty temporary folder>
    JOB_AGENT_TESTING=1 PYTHONPATH=<repo>/backend <repo>/backend/venv/bin/python -m evaluation.phase4d23_qualification [option]

Sets:
- Development: postings_dev, e2e_dev (labels 4d23.1).
- Regression (development use; every earlier set, read from its own file,
  labels as frozen): postings_4d22_dev, postings_4d22_regression,
  postings_4d21_dev, postings_exposed_4d21, postings_exposed_4d22,
  e2e_4d22_dev, e2e_exposed_4d22. The exposed 4D.2.2 held-out sets are
  reported apart; they are never fresh validation.
- Fresh held-out: postings_heldout, e2e_heldout (labels 4d23.1).

Options:
- (no option): development and regression -> results/phase4d23_qualification.json.
  Refused once the held-out sets have been run.
- --before: the same with the code before Phase 4D.2.3 (rules 4d21.2), recorded
  first -> results/phase4d23_qualification_before.json.
- --heldout-once: the fresh held-out sets, ONE time after the code is frozen
  -> results/phase4d23_qualification_heldout.json. Refuses to run again.
- --heldout-original: the held-out sets with the 4d21.2 code, AFTER the
  held-out run -> results/phase4d23_qualification_heldout_original.json.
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

BACKEND = Path(__file__).resolve().parent.parent
HERE = BACKEND / "evaluation"
DATA = HERE / "dataset"
DEV = {
    "postings_dev": DATA / "qualification_phase4d23_dev.json",
    "e2e_dev": DATA / "qualification_phase4d23_e2e_dev.json",
    "postings_4d22_dev": DATA / "qualification_phase4d22_dev.json",
    "postings_4d22_regression": DATA / "qualification_phase4d22_regression.json",
    "postings_4d21_dev": DATA / "qualification_phase4d21_dev.json",
    "postings_exposed_4d21": DATA / "qualification_phase4d21_heldout.json",
    "postings_exposed_4d22": DATA / "qualification_phase4d22_heldout.json",
    "e2e_4d22_dev": DATA / "qualification_phase4d22_e2e_dev.json",
    "e2e_exposed_4d22": DATA / "qualification_phase4d22_e2e_heldout.json",
}
HELDOUT = {"postings_heldout": DATA / "qualification_phase4d23_heldout.json",
           "e2e_heldout": DATA / "qualification_phase4d23_e2e_heldout.json"}
RESULTS = HERE / "results" / "phase4d23_qualification.json"
BEFORE = HERE / "results" / "phase4d23_qualification_before.json"
HELDOUT_RESULTS = HERE / "results" / "phase4d23_qualification_heldout.json"
HELDOUT_ORIGINAL = HERE / "results" / "phase4d23_qualification_heldout_original.json"
AFTER_FREEZE = HERE / "results" / "phase4d23_qualification_after_freeze.json"
REPORTED_ONLY = {"postings_exposed_4d21", "postings_exposed_4d22", "e2e_exposed_4d22"}
_ALLOW_HELDOUT = False


def versions():
    return base.versions()


def load(name):
    if name in HELDOUT:
        if not _ALLOW_HELDOUT:
            raise SystemExit(f"refused: {name} is held out (only --heldout-once and --heldout-original read it)")
        path = HELDOUT[name]
    else:
        path = DEV[name]
    return json.loads(path.read_text(encoding="utf-8"))["cases"]


# ------------------------------------------------------------------ postings

def read_more(title, description, search_details=None, location=None):
    """The 4D.2.2 reading plus fields, completed and unconfirmed years (policy section 4)."""
    from services.job_requirements import extract_requirements
    out = base.read_structure(title, description, search_details, location)
    reading = extract_requirements(title, description, search_details, location)
    edu = reading.get("education") or {}
    fields = set(m.lower() for m in edu.get("majors") or [])
    completed = edu.get("status") == "completed"
    for group in reading.get("groups") or []:
        if group.get("type") != "alternative":
            continue
        for detail in group.get("option_details") or []:
            fields.update(f.lower() for f in (detail or {}).get("fields") or [])
        completed = completed or bool(group.get("completed_required"))
    exp = reading.get("experience") or {}
    out.update(fields=sorted(fields) or None, completed=completed, unconfirmed_years=exp.get("unconfirmed_min_years"))
    return out


def predict_posting(case):
    return read_more(case["title"], case["description"], case.get("search_details"), case.get("location"))


def score_postings(cases, predictions):
    result = base.score_postings(cases, predictions)
    t = {k: 0 for k in ("fields_expected", "fields_correct", "completed_expected", "completed_correct", "unconfirmed_expected",
                        "unconfirmed_correct", "unconfirmed_predicted", "unresolved_predicted")}
    by_id = {r["id"]: r for r in result["rows"]}
    for case in cases:
        e, p, row = case["expected"], predictions[case["id"]], by_id[case["id"]]
        t["unconfirmed_predicted"] += p.get("unconfirmed_years") is not None
        t["unresolved_predicted"] += bool(p.get("unresolved"))
        if "fields" not in e:
            continue  # labels 4d22.1 and earlier: the 4D.2.2 measures only
        if e["fields"]:
            t["fields_expected"] += 1
            ok = set(e["fields"]) <= set(p.get("fields") or [])
            t["fields_correct"] += ok
            if not ok:
                row["problems"].append(f"fields {p.get('fields')} (expected {e['fields']})")
        if e["completed"]:
            t["completed_expected"] += 1
            t["completed_correct"] += bool(p.get("completed"))
            if not p.get("completed"):
                row["problems"].append("completed degree not recognised")
        if e.get("unconfirmed_years") is not None:
            t["unconfirmed_expected"] += 1
            ok = base._years_equal(p.get("unconfirmed_years"), e["unconfirmed_years"])
            t["unconfirmed_correct"] += ok
            if not ok:
                row["problems"].append(f"unconfirmed years {p.get('unconfirmed_years')} (expected {e['unconfirmed_years']:g})")

    def ratio(a, b):
        return round(a / b, 3) if b else None

    n = len(cases)
    result["metrics"].update({
        "field_accuracy": ratio(t["fields_correct"], t["fields_expected"]),
        "completed_recall": ratio(t["completed_correct"], t["completed_expected"]),
        "unconfirmed_recall": ratio(t["unconfirmed_correct"], t["unconfirmed_expected"]),
        "uncertainty_postings": ratio(t["unconfirmed_predicted"] + t["unresolved_predicted"], n),
    })
    result["counts"].update(t)
    result["cases_with_problems"] = sum(1 for r in result["rows"] if r["problems"])
    return result


# ---------------------------------------------------------------- end to end

def predict_e2e(case):
    return base.predict_e2e(case)


def score_e2e(cases, predictions):
    result = base.score_e2e(cases, predictions)
    t = {k: 0 for k in ("decidable", "decided", "shown_needs_information", "completed_expected", "completed_shown")}
    by_id = {r["id"]: r for r in result["rows"]}
    for case in cases:
        e, p, row = case["expected"], predictions[case["id"]], by_id[case["id"]]
        if e["outcome"] in ("met", "not_met"):
            t["decidable"] += 1
            t["decided"] += p["outcome"] in ("met", "not_met")
        t["shown_needs_information"] += p["outcome"] == "needs_information"
        if e.get("completed_shown"):
            t["completed_expected"] += 1
            shown = "completed" in (p.get("degree_text") or "").lower()
            t["completed_shown"] += shown
            if not shown:
                row["problems"].append("the requirement shown does not say a completed degree")

    def ratio(a, b):
        return round(a / b, 3) if b else None

    result["metrics"].update({
        "coverage": ratio(t["decided"], t["decidable"]),
        "uncertainty_rate": ratio(t["shown_needs_information"], len(cases)),
        "completed_display": f"{t['completed_shown']}/{t['completed_expected']}",
    })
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
    """Policy section 7, T1-T8 (T9 is evaluation/phase4d23_ranking.py)."""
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
        m = {k: v for k, v in result["metrics"].items() if k != "by_kind"}
        print(name, json.dumps(m), "problems:", result["cases_with_problems"])
        if "by_kind" in result["metrics"]:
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
        sys.exit("The before-results are recorded once, with the code before Phase 4D.2.3.")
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

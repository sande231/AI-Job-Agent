"""
Phase 4D.2: the experience attribution evaluation (labels 4d2.1,
ground_truth/phase4d2_experience_policy.md) of the posting reader's
experience facts (services/job_understanding.py, read through
services/job_requirements.extract_requirements) and of the job level
matching takes from them (services/job_matching._job_level).

    cd <an empty temporary folder>
    JOB_AGENT_TESTING=1 PYTHONPATH=<repo>/backend <repo>/backend/venv/bin/python -m evaluation.phase4d2_experience [option]

- (no option): dev and regression -> results/phase4d2_experience.json.
  Refused once the held-out set has been run (the reader is frozen then).
- --before: dev and regression with the reader as it was before Phase 4D.2
  (rules 4d1.2) -> results/phase4d2_experience_before.json. Run once, first.
- --heldout-once: the fresh held-out set, run ONE time after the reader is
  frozen. It refuses to run again.
- --heldout-original: the held-out set with the reader as it was before Phase
  4D.2, run AFTER the held-out run (nothing can be tuned by then), with that
  version's code -> results/phase4d2_experience_heldout_original.json.
- --after-freeze: dev and regression for a reader changed after the held-out
  run -> results/phase4d2_experience_after_freeze.json (no held-out score).
- --check: every recorded file is reproduced exactly. A file made with
  another reader version says so: reproduce it with that version's code.

Every case also records the salary reader's statements, so the salary
readings can be compared between reader versions (criterion A8).

Nothing is fetched; no AI; no database.
"""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
HERE = BACKEND / "evaluation"
SETS = {"dev": HERE / "dataset" / "experience_phase4d2_dev.json",
        "heldout": HERE / "dataset" / "experience_phase4d2_heldout.json",
        "regression": HERE / "dataset" / "experience_phase4d2_regression.json"}
RESULTS = HERE / "results" / "phase4d2_experience.json"
BEFORE = HERE / "results" / "phase4d2_experience_before.json"
HELDOUT_ORIGINAL = HERE / "results" / "phase4d2_experience_heldout_original.json"
AFTER_FREEZE = HERE / "results" / "phase4d2_experience_after_freeze.json"

MATCHING_LEVEL = {"intern": 0, "apprentice": 0, "new_grad": 1, "entry": 1, "junior": 1, "mid": 2, "senior": 3,
                  "staff": 4, "lead": 4, "manager": 5, "director": 5}
SENIOR_OR_ABOVE = {"senior", "staff", "lead", "manager", "director"}
TARGETS = {"level_accuracy_clear": 0.95, "required_years_precision": 0.98, "required_years_recall": 0.90,
           "false_seniority_targeted": 0, "invented_required_years": 0, "senior_lost_targeted": 0}


def reader_version():
    from services import job_understanding
    return job_understanding.RULES_VERSION


def _hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]


def predict(case):
    """What the reader says about one posting."""
    from services import job_matching
    from services.job_requirements import extract_requirements
    reading = extract_requirements(case["title"], case["description"], case.get("search_details"), case.get("location"))
    exp = reading["experience"]
    level_number, level_source = job_matching._job_level(case["title"], reading)
    conflicts = [c["detail"] for c in reading.get("conflicts") or [] if c.get("kind") == "experience_level"]
    pay = {key: reading.get(key) for key in ("compensation", "supplementary_compensation", "compensation_not_pay")}
    return {
        "level": exp.get("level"),
        "level_conflicts": conflicts,
        "min_years": exp.get("min_years"), "max_years": exp.get("max_years"),
        "preferred_min_years": exp.get("preferred_min_years"), "preferred_max_years": exp.get("preferred_max_years"),
        # "No experience required" as stated. The Phase 4D.1 reader has no key of its own for it: its
        # "optional" also means "only preferred years", so that is what it is scored with.
        "optional": exp["no_experience_required"] if "no_experience_required" in exp else exp.get("optional"),
        "matching_level": level_number, "matching_level_source": level_source,
        "salary_hash": _hash(pay),
    }


def _years_ok(expected, low, high):
    if expected is None:
        return low is None
    return low == expected["min"] and (expected["max"] is None or high == expected["max"])


def score(cases, predictions):
    rows = []
    t = {k: 0 for k in (
        "clear", "clear_correct", "stated", "stated_correct", "stated_answered", "stated_null", "not_stated",
        "not_stated_false_level", "ambiguous", "conflicts_expected", "conflicts_found", "false_conflicts",
        "targeted_negative", "false_seniority", "false_seniority_matching", "targeted_positive", "senior_lost",
        "req_expected", "req_predicted", "req_correct", "req_invented", "req_wrong_value", "req_max_expected",
        "req_max_correct", "pref_expected", "pref_predicted", "pref_correct", "noexp_expected", "noexp_correct",
        "noexp_false", "not_applicant_numbers", "not_applicant_used", "matching_clear", "matching_correct")}
    for case in cases:
        e, p = case["expected"], predictions[case["id"]]
        row = {"id": case["id"], "title": case["title"], "kinds": case["kinds"], "expected": e, "predicted": p,
               "problems": []}
        exp_level, got = e["level"], p["level"]
        # Level.
        if e["level_clear"]:
            t["clear"] += 1
            ok = got == exp_level
            t["clear_correct"] += ok
            if exp_level is None:
                t["not_stated"] += 1
                if got is not None:
                    t["not_stated_false_level"] += 1
                    row["problems"].append(f"level {got} where none is stated")
            else:
                t["stated"] += 1
                t["stated_correct"] += ok
                t["stated_answered"] += got is not None
                t["stated_null"] += got is None
                if not ok:
                    row["problems"].append(f"level {got}, expected {exp_level}")
            # The level matching uses, when it comes from the title or the posting's words.
            if p["matching_level_source"] in ("title", "posting") or exp_level is not None:
                t["matching_clear"] += 1
                want = MATCHING_LEVEL.get(exp_level) if exp_level else None
                have = p["matching_level"] if p["matching_level_source"] in ("title", "posting") else None
                t["matching_correct"] += want == have
        else:
            t["ambiguous"] += 1
        # Conflicts.
        if e["level_conflict"]:
            t["conflicts_expected"] += 1
            t["conflicts_found"] += bool(p["level_conflicts"])
            if not p["level_conflicts"]:
                row["problems"].append("conflict not reported")
        elif p["level_conflicts"]:
            t["false_conflicts"] += 1
            row["problems"].append("conflict reported where none is expected")
        # Targeted cases.
        expected_rank = MATCHING_LEVEL.get(exp_level) if exp_level else None
        if e["targeted"] == "negative":
            t["targeted_negative"] += 1
            if got in SENIOR_OR_ABOVE and (expected_rank is None or expected_rank < 3):
                t["false_seniority"] += 1
                row["problems"].append(f"FALSE SENIORITY: {got}")
            if p["matching_level_source"] in ("title", "posting") and (p["matching_level"] or 0) >= 3 and (
                    expected_rank is None or expected_rank < 3):
                t["false_seniority_matching"] += 1
                row["problems"].append(f"matching level {p['matching_level']} from {p['matching_level_source']}")
        if e["targeted"] == "positive":
            t["targeted_positive"] += 1
            if got not in SENIOR_OR_ABOVE:
                t["senior_lost"] += 1
                row["problems"].append(f"SENIOR LOST: {got}")
        # Required years.
        req = e["required_years"]
        if req is not None:
            t["req_expected"] += 1
        if p["min_years"] is not None:
            t["req_predicted"] += 1
        if req is not None and p["min_years"] is not None:
            if p["min_years"] == req["min"]:
                t["req_correct"] += 1
            else:
                t["req_wrong_value"] += 1
                row["problems"].append(f"required years {p['min_years']}, expected {req['min']}")
        elif req is None and p["min_years"] is not None:
            t["req_invented"] += 1
            row["problems"].append(f"INVENTED required years {p['min_years']}")
        elif req is not None:
            row["problems"].append(f"required years missed ({req['min']})")
        if req is not None and req["max"] is not None:
            t["req_max_expected"] += 1
            t["req_max_correct"] += p["max_years"] == req["max"]
        # Preferred years.
        pref = e["preferred_years"]
        if pref is not None:
            t["pref_expected"] += 1
        if p["preferred_min_years"] is not None:
            t["pref_predicted"] += 1
        if pref is not None and p["preferred_min_years"] == pref["min"]:
            t["pref_correct"] += 1
        elif pref is not None:
            row["problems"].append(f"preferred years {p['preferred_min_years']}, expected {pref['min']}")
        elif p["preferred_min_years"] is not None:
            row["problems"].append(f"preferred years {p['preferred_min_years']} where none are stated")
        # No experience required.
        if e["no_experience_required"]:
            t["noexp_expected"] += 1
            t["noexp_correct"] += p["optional"] is True
            if p["optional"] is not True:
                row["problems"].append("'no experience required' not read")
        elif p["optional"] is True:
            t["noexp_false"] += 1
            row["problems"].append("'no experience required' read where it is not stated")
        # Other people's or the organisation's years.
        used = {v for v in (p["min_years"], p["max_years"], p["preferred_min_years"], p["preferred_max_years"]) if v is not None}
        own = set()
        for item in (req, pref):
            if item:
                own |= {v for v in (item["min"], item["max"]) if v is not None}
        for number in e["not_applicant_years"]:
            t["not_applicant_numbers"] += 1
            if number in used and number not in own:
                t["not_applicant_used"] += 1
                row["problems"].append(f"OTHER PEOPLE'S OR THE COMPANY'S YEARS USED: {number}")
        rows.append(row)

    def ratio(a, b):
        return round(a / b, 4) if b else None

    metrics = {
        "cases": len(cases),
        "level_accuracy_clear": ratio(t["clear_correct"], t["clear"]),
        "level_accuracy_stated": ratio(t["stated_correct"], t["stated"]),
        "level_coverage_stated": ratio(t["stated_answered"], t["stated"]),
        "matching_level_agreement": ratio(t["matching_correct"], t["matching_clear"]),
        "required_years_precision": ratio(t["req_correct"], t["req_predicted"]),
        "required_years_recall": ratio(t["req_correct"], t["req_expected"]),
        "required_max_years_correct": ratio(t["req_max_correct"], t["req_max_expected"]),
        "preferred_years_recall": ratio(t["pref_correct"], t["pref_expected"]),
        "no_experience_recall": ratio(t["noexp_correct"], t["noexp_expected"]),
        "false_seniority_targeted": t["false_seniority"],
        "false_seniority_matching_targeted": t["false_seniority_matching"],
        "invented_required_years": t["req_invented"],
        "senior_lost_targeted": t["senior_lost"],
        "other_peoples_years_used": t["not_applicant_used"],
    }
    return {"metrics": metrics, "counts": t, "cases_with_problems": sum(1 for r in rows if r["problems"]), "rows": rows}


def targets(metrics):
    out = {}
    for key, target in TARGETS.items():
        value = metrics[key]
        out[key] = {"value": value, "target": target,
                    "pass": value is not None and (value >= target if isinstance(target, float) else value <= target)}
    return out


def overlap(dev, held, size=8):
    """The most 8-word sequences any dev posting shares with any held-out posting."""
    def grams(text):
        words = re.findall(r"[a-z0-9$+%-]+", text.lower())
        return {" ".join(words[i:i + size]) for i in range(len(words) - size + 1)}
    d = [(c["id"], grams(c["title"] + " " + c["description"])) for c in dev]
    h = [(c["id"], grams(c["title"] + " " + c["description"])) for c in held]
    best = (0, None, None)
    shared = set()
    for a, ga in d:
        for b, gb in h:
            common = ga & gb
            shared |= common
            if len(common) > best[0]:
                best = (len(common), a, b)
    return {"words": size, "most_shared_by_one_pair": best[0], "pair": [best[1], best[2]] if best[0] else None,
            "shared_sequences": sorted(shared)}


def load(name):
    return json.loads(SETS[name].read_text(encoding="utf-8"))


def evaluate(names):
    report = {"reader_rules": reader_version(), "labels": "4d2.1", "sets": {}}
    for name in names:
        data = load(name)
        predictions = {case["id"]: predict(case) for case in data["cases"]}
        result = score(data["cases"], predictions)
        result["targets"] = targets(result["metrics"])
        report["sets"][name] = result
    if "dev" in names and "heldout" in names:
        report["split_overlap"] = overlap(load("dev")["cases"], load("heldout")["cases"])
    return report


def dump(report):
    return json.dumps(report, indent=1, ensure_ascii=False) + "\n"


def summary(name, result):
    m = result["metrics"]
    return (f"{name}: {m['cases']} cases; level accuracy (clear) {m['level_accuracy_clear']}, stated "
            f"{m['level_accuracy_stated']} (coverage {m['level_coverage_stated']}); matching level agreement "
            f"{m['matching_level_agreement']}; required years P {m['required_years_precision']} R "
            f"{m['required_years_recall']}; preferred R {m['preferred_years_recall']}; false seniority "
            f"{m['false_seniority_targeted']} (matching {m['false_seniority_matching_targeted']}); invented years "
            f"{m['invented_required_years']}; senior lost {m['senior_lost_targeted']}; other people's years used "
            f"{m['other_peoples_years_used']}; cases with problems {result['cases_with_problems']}")


def main(argv=None):
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    for flag in ("--check", "--before", "--heldout-once", "--heldout-original", "--after-freeze"):
        group.add_argument(flag, action="store_true")
    args = parser.parse_args(argv)
    if Path.cwd().resolve() == BACKEND.resolve():
        sys.exit("Run from an empty temporary folder, not from backend/.")
    sys.path.insert(0, str(BACKEND))
    recorded = json.loads(RESULTS.read_text(encoding="utf-8")) if RESULTS.exists() else None

    if args.check:
        ok = True
        for path in (BEFORE, RESULTS, HELDOUT_ORIGINAL, AFTER_FREEZE):
            if not path.exists():
                continue
            saved = json.loads(path.read_text(encoding="utf-8"))
            if saved["reader_rules"] != reader_version():
                print(f"{path.name}: made with reader {saved['reader_rules']}; reproduce it with that version")
                continue
            report = evaluate(list(saved["sets"]))
            for note in ("heldout_run", "after_freeze", "heldout_original"):
                if note in saved:
                    report[note] = saved[note]
            same = dump(report) == path.read_text(encoding="utf-8")
            print(f"{path.name}: " + ("same" if same else "DIFFERENT"))
            ok = ok and same
        return 0 if ok else 1

    if args.before:
        if BEFORE.exists():
            sys.exit("The before-results are recorded once.")
        report = evaluate(["dev", "regression"])
        for name, result in report["sets"].items():
            print(summary(name, result))
        BEFORE.write_text(dump(report), encoding="utf-8")
        return 0

    if args.heldout_original:
        if recorded is None or "heldout_run" not in recorded:
            sys.exit("Only after the held-out run.")
        before = json.loads(BEFORE.read_text(encoding="utf-8"))
        if reader_version() != before["reader_rules"]:
            sys.exit(f"Run this with the original reader ({before['reader_rules']}).")
        if HELDOUT_ORIGINAL.exists():
            sys.exit("Already recorded.")
        report = evaluate(["heldout"])
        report["heldout_original"] = {"note": "the reader as it was before Phase 4D.2, on the held-out set, run after the "
                                              "frozen reader's held-out run (nothing could be tuned on it)"}
        print(summary("heldout (original reader)", report["sets"]["heldout"]))
        HELDOUT_ORIGINAL.write_text(dump(report), encoding="utf-8")
        return 0

    if args.after_freeze:
        if recorded is None or "heldout_run" not in recorded:
            sys.exit("Only for a reader changed after the held-out run.")
        if recorded["heldout_run"]["reader_rules"] == reader_version():
            sys.exit("The reader has not changed since the held-out run.")
        report = evaluate(["dev", "regression"])
        report["after_freeze"] = {
            "frozen_reader": recorded["heldout_run"]["reader_rules"],
            "note": "dev and regression only: the held-out set was run once, with the frozen reader, and is not run again"}
        for name, result in report["sets"].items():
            print(summary(name, result))
        AFTER_FREEZE.write_text(dump(report), encoding="utf-8")
        return 0

    if args.heldout_once:
        if recorded is None or "dev" not in recorded["sets"]:
            sys.exit("Record the frozen reader's dev results first.")
        if "heldout" in recorded["sets"] or "heldout_run" in recorded:
            sys.exit("The held-out set has already been run once; it is not run again.")
        if recorded["reader_rules"] != reader_version():
            sys.exit("The reader changed after the dev results were recorded.")
        report = evaluate(["dev", "regression", "heldout"])
        if {k: report["sets"][k] for k in ("dev", "regression")} != {k: recorded["sets"][k] for k in ("dev", "regression")}:
            sys.exit("The dev or regression results differ from the recorded ones: the reader is not frozen.")
        report["heldout_run"] = {"runs": 1, "reader_rules": reader_version(),
                                 "note": "run once after the reader was frozen; nothing was changed after it"}
        print(summary("heldout", report["sets"]["heldout"]))
        print("split overlap:", report["split_overlap"]["most_shared_by_one_pair"], report["split_overlap"]["pair"])
        RESULTS.write_text(dump(report), encoding="utf-8")
        return 0

    if recorded is not None and ("heldout" in recorded["sets"] or "heldout_run" in recorded):
        sys.exit("The held-out set has been run: the reader is frozen and its results are not rewritten.")
    report = evaluate(["dev", "regression"])
    for name, result in report["sets"].items():
        print(summary(name, result))
    RESULTS.write_text(dump(report), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

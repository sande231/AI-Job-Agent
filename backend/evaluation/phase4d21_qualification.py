"""
Phase 4D.2.1: the qualification evaluation (labels 4d21.1,
ground_truth/phase4d21_qualification_policy.md). It covers:
- degree-or-experience alternatives, cumulative requirements, unclear
  wording, preferred years, and other people's and the organisation's
  years, in the posting reader;
- whether an applicant meets such a requirement, in matching.

    cd <an empty temporary folder>
    JOB_AGENT_TESTING=1 PYTHONPATH=<repo>/backend <repo>/backend/venv/bin/python -m evaluation.phase4d21_qualification [option]

- (no option): dev, regression and the dev applicants
  -> results/phase4d21_qualification.json. It also re-reads the Phase 4D.2
  experience sets (dev, regression and the exposed held-out set, as
  regression; criterion Q9). Refused once the held-out sets have been run.
- --before: the same with the code as it was before Phase 4D.2.1 (a199e85),
  recorded first -> results/phase4d21_qualification_before.json.
- --heldout-once: the fresh held-out sets (postings and applicants), run ONE
  time after the code is frozen -> results/phase4d21_qualification_heldout.json.
  It refuses to run again.
- --heldout-original: the held-out sets with the Phase 4D.2 code, run AFTER
  the held-out run -> results/phase4d21_qualification_heldout_original.json.
- --after-freeze: dev, regression and the dev applicants for code changed
  after the held-out run -> results/phase4d21_qualification_after_freeze.json.
- --check: every recorded file is reproduced exactly. A file made with
  another version says so.

The held-out files are named only in HELDOUT below. They are read only by
--heldout-once and --heldout-original; load() refuses them in every other
mode.

Nothing is fetched; no AI; no database.
"""

import argparse
import hashlib
import json
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
HERE = BACKEND / "evaluation"
DATA = HERE / "dataset"
DEV = {"postings_dev": DATA / "qualification_phase4d21_dev.json",
       "postings_regression": DATA / "qualification_phase4d21_regression.json",
       "applicants_dev": DATA / "qualification_phase4d21_applicants_dev.json"}
HELDOUT = {"postings_heldout": DATA / "qualification_phase4d21_heldout.json",
           "applicants_heldout": DATA / "qualification_phase4d21_applicants_heldout.json"}
RESULTS = HERE / "results" / "phase4d21_qualification.json"
BEFORE = HERE / "results" / "phase4d21_qualification_before.json"
HELDOUT_RESULTS = HERE / "results" / "phase4d21_qualification_heldout.json"
HELDOUT_ORIGINAL = HERE / "results" / "phase4d21_qualification_heldout_original.json"
AFTER_FREEZE = HERE / "results" / "phase4d21_qualification_after_freeze.json"
TARGETS = {"clear_alternative_accuracy": 0.95, "targeted_invented_years": 0, "required_years_precision": 0.98,
           "required_years_recall": 0.90, "kept_years_lost": 0, "preferred_as_required": 0, "unsupported_claims": 0}
_ALLOW_HELDOUT = False


def versions():
    from services import job_matching, job_understanding
    return {"reader_rules": job_understanding.RULES_VERSION, "matching_rules": job_matching.MATCHING_RULES_VERSION}


def load(name):
    if name in HELDOUT:
        if not _ALLOW_HELDOUT:
            raise SystemExit(f"refused: {name} is held out (only --heldout-once and --heldout-original read it)")
        path = HELDOUT[name]
    else:
        path = DEV[name]
    return json.loads(path.read_text(encoding="utf-8"))["cases"]


# ------------------------------------------------------------------ postings

def _path_key(options):
    out = []
    for option in options:
        for key in ("degree", "years", "experience", "education"):
            if key in option and option[key] is not None:
                value = float(option[key]) if key == "years" else option[key]
                out.append((key, value))
    return tuple(sorted(out, key=str))


def _paths_key(paths):
    return sorted({_path_key(p) for p in paths}, key=str)


def predict_posting(case):
    from services.job_requirements import extract_requirements
    reading = extract_requirements(case["title"], case["description"], case.get("search_details"), case.get("location"))
    exp = reading["experience"]
    alts = [g for g in reading["groups"] if g.get("type") == "alternative"]
    unclear = any(g.get("unclear") for g in alts)
    if unclear:
        structure = "unclear"
    elif alts:
        structure = "alternative"
    else:
        structure = "other"
    # A reader option is one path: {"degree": "master", "years": 2} is "a master's degree with two years".
    paths = []
    for group in alts:
        if group.get("unclear"):
            continue
        for option in group.get("options") or []:
            paths.append([{k: v} for k, v in option.items() if k in ("degree", "years", "experience", "education")])
    return {"structure": structure, "paths": _paths_key(paths) if paths else None,
            "min_years": exp.get("min_years"), "preferred_min_years": exp.get("preferred_min_years"),
            "optional": exp.get("optional"), "internship_experience": exp.get("internship_experience"),
            "education": (reading.get("education") or {}).get("required")}


def score_postings(cases, predictions):
    t = {k: 0 for k in ("cases", "clear", "clear_correct", "alternative", "alternative_correct", "cumulative", "cumulative_correct",
                        "unclear", "unclear_recognised", "unclear_with_years", "plain", "plain_correct",
                        "targeted_no_years", "targeted_invented", "invented_years", "keep_years", "kept_years_lost",
                        "req_expected", "req_predicted", "req_correct", "pref_expected", "pref_correct", "preferred_as_required",
                        "optional_expected", "optional_correct", "alternative_where_none")}
    rows = []
    for case in cases:
        e, p = case["expected"], predictions[case["id"]]
        problems = []
        t["cases"] += 1
        req, got = e["required_years"], p["min_years"]
        years_ok = (req is None and got is None) or (req is not None and got is not None and float(got) == float(req))
        if req is not None:
            t["req_expected"] += 1
        if got is not None:
            t["req_predicted"] += 1
            if req is not None and float(got) == float(req):
                t["req_correct"] += 1
        if req is None and got is not None:
            t["invented_years"] += 1
            problems.append(f"unconditional years {got:g} where none are required")
        elif req is not None and not years_ok:
            problems.append(f"required years {got} (expected {req:g})")
        if e["targeted"] == "no_unconditional_years":
            t["targeted_no_years"] += 1
            t["targeted_invented"] += req is None and got is not None
        if e["targeted"] == "keep_years":
            t["keep_years"] += 1
            t["kept_years_lost"] += not years_ok
        if e["preferred_years"] is not None:
            t["pref_expected"] += 1
            pref_ok = p["preferred_min_years"] is not None and float(p["preferred_min_years"]) == float(e["preferred_years"])
            t["pref_correct"] += pref_ok
            if not pref_ok:
                problems.append(f"preferred years {p['preferred_min_years']} (expected {e['preferred_years']:g})")
            if req is None and got is not None:
                t["preferred_as_required"] += 1
        if e["optional"]:
            t["optional_expected"] += 1
            t["optional_correct"] += bool(p["optional"])
        structure = e["structure"]
        if structure == "alternative":
            t["alternative"] += 1
            ok = p["structure"] == "alternative" and p["paths"] == _paths_key(e["paths"]) and got is None
            t["alternative_correct"] += ok
            if e["clear"]:
                t["clear"] += 1
                t["clear_correct"] += ok
            if not ok:
                problems.append(f"alternative read as {p['structure']} {p['paths']} (expected {_paths_key(e['paths'])})")
        elif structure == "cumulative":
            t["cumulative"] += 1
            ok = p["structure"] == "other" and years_ok
            t["cumulative_correct"] += ok
            if p["structure"] != "other":
                problems.append(f"cumulative read as {p['structure']}")
        elif structure == "unclear":
            t["unclear"] += 1
            t["unclear_recognised"] += p["structure"] == "unclear"
            t["unclear_with_years"] += got is not None
            if p["structure"] != "unclear":
                problems.append(f"unclear wording read as {p['structure']} {p['paths']}")
        else:
            t["plain"] += 1
            ok = p["structure"] == "other" and years_ok
            t["plain_correct"] += ok
            if p["structure"] != "other":
                t["alternative_where_none"] += 1
                problems.append(f"read as {p['structure']} where the posting has no alternative")
        rows.append({"id": case["id"], "title": case["title"], "kinds": case["kinds"], "expected": e, "predicted": p,
                     "problems": problems})

    def ratio(a, b):
        return round(a / b, 3) if b else None

    metrics = {
        "clear_alternative_accuracy": ratio(t["clear_correct"], t["clear"]),
        "alternative_accuracy": ratio(t["alternative_correct"], t["alternative"]),
        "cumulative_accuracy": ratio(t["cumulative_correct"], t["cumulative"]),
        "unclear_recognised": ratio(t["unclear_recognised"], t["unclear"]),
        "plain_accuracy": ratio(t["plain_correct"], t["plain"]),
        "required_years_precision": ratio(t["req_correct"], t["req_predicted"]),
        "required_years_recall": ratio(t["req_correct"], t["req_expected"]),
        "preferred_years_recall": ratio(t["pref_correct"], t["pref_expected"]),
        "optional_recall": ratio(t["optional_correct"], t["optional_expected"]),
        "targeted_invented_years": t["targeted_invented"],
        "invented_years": t["invented_years"],
        "kept_years_lost": t["kept_years_lost"],
        "preferred_as_required": t["preferred_as_required"],
        "unclear_with_years": t["unclear_with_years"],
        "alternative_where_none": t["alternative_where_none"],
    }
    return {"metrics": metrics, "counts": t, "cases_with_problems": sum(1 for r in rows if r["problems"]), "rows": rows}


# ---------------------------------------------------------------- applicants

def predict_applicant(case):
    from evaluation import dataset
    from evaluation.phase3e import REFERENCE_DATE
    from evaluation.phase3f import profile_for
    from services import job_matching
    job = dict(case["job"])
    job["description"] = dataset.job_description(job)
    cand = dict(case["candidate"])
    cand["resume_text"] = dataset.resume_text(cand)
    built = job_matching.build_candidate(profile_for(cand), REFERENCE_DATE)
    result = job_matching.match(built, job_matching.build_job(job), detail=True)
    degree = next((i for i in result.get("education") or [] if i.get("topic") == "degree"), None)
    exp = result.get("experience") or {}
    exp_met = exp.get("min_years") is not None and exp.get("status") in ("meets", "above_range") and not exp.get("needs_confirmation")
    deg_met = bool(degree and degree.get("status") == "meets")
    gap = exp.get("status") == "below" or bool(degree and degree.get("status") in ("gap", "in_progress"))
    if gap:
        outcome, path = "not_met", None
    elif case["posting_structure"] == "cumulative":
        outcome, path = ("met" if deg_met and exp_met else "needs_information"), None
    elif deg_met:
        outcome, path = "met", degree.get("path") or "degree"
    elif exp_met and not degree:
        outcome, path = "met", "experience"
    else:
        outcome, path = "needs_information", None
    return {"outcome": outcome, "path": path, "gaps": result.get("gaps"),
            "degree_status": degree and degree.get("status"), "degree_text": degree and degree.get("text"),
            "experience_status": exp.get("status"), "experience_text": exp.get("text")}


def score_applicants(cases, predictions):
    t = {k: 0 for k in ("cases", "correct", "outcome_correct", "unsupported_claims", "false_gaps", "missed_gaps", "met", "met_correct")}
    rows = []
    by_kind = {}
    for case in cases:
        e, p = case["expected"], predictions[case["id"]]
        t["cases"] += 1
        outcome_ok = e["outcome"] == p["outcome"]
        path_ok = e["outcome"] != "met" or e["path"] is None or e["path"] == p["path"]
        ok = outcome_ok and path_ok
        t["outcome_correct"] += outcome_ok
        t["correct"] += ok
        problems = []
        if p["outcome"] == "met" and e["outcome"] != "met":
            t["unsupported_claims"] += 1
            problems.append("shown as met without the evidence for it")
        if p["outcome"] == "not_met" and e["outcome"] != "not_met":
            t["false_gaps"] += 1
            problems.append(f"a gap where the expected outcome is {e['outcome']}")
        if e["outcome"] == "not_met" and p["outcome"] != "not_met":
            t["missed_gaps"] += 1
        if e["outcome"] == "met":
            t["met"] += 1
            t["met_correct"] += ok
        if not ok and not problems:
            problems.append(f"{p['outcome']}/{p['path']} (expected {e['outcome']}/{e['path']})")
        kind = case["candidate"]["kind"]
        by_kind.setdefault(kind, [0, 0])
        by_kind[kind][0] += 1
        by_kind[kind][1] += ok
        rows.append({"id": case["id"], "job": case["job"]["id"], "kind": kind, "expected": e, "predicted": p, "problems": problems})
    metrics = {"applicant_accuracy": round(t["correct"] / t["cases"], 3) if t["cases"] else None,
               "outcome_accuracy": round(t["outcome_correct"] / t["cases"], 3) if t["cases"] else None,
               "unsupported_claims": t["unsupported_claims"], "false_gaps": t["false_gaps"], "missed_gaps": t["missed_gaps"],
               "met_recall": round(t["met_correct"] / t["met"], 3) if t["met"] else None,
               "by_kind": {k: f"{v[1]}/{v[0]}" for k, v in sorted(by_kind.items())}}
    return {"metrics": metrics, "counts": t, "cases_with_problems": sum(1 for r in rows if r["problems"]), "rows": rows}


# ------------------------------------------------------------------ the runs

def phase4d2_recheck():
    """Criterion Q9: the Phase 4D.2 experience sets with the current code; the exposed held-out set is regression now."""
    from evaluation import phase4d2_experience as p
    out = {}
    recorded = json.loads(p.RESULTS.read_text(encoding="utf-8"))
    for name in ("dev", "regression", "heldout"):
        cases = p.load(name)["cases"]
        predictions = {case["id"]: p.predict(case) for case in cases}
        result = p.score(cases, predictions)
        old = recorded["sets"][name]
        old_rows = {r["id"]: r for r in old["rows"]}
        changed = [{"id": r["id"], "before": {k: old_rows[r["id"]]["predicted"].get(k) for k in r["predicted"]},
                    "after": r["predicted"]} for r in result["rows"]
                   if {k: v for k, v in r["predicted"].items() if k != "salary_hash"}
                   != {k: v for k, v in old_rows[r["id"]]["predicted"].items() if k != "salary_hash"}]
        out[name] = {"metrics": result["metrics"], "targets_met": p.targets(result["metrics"]) if name != "heldout" else None,
                     "cases_with_problems": result["cases_with_problems"], "changed_from_phase4d2": changed}
    return out


def evaluate(names):
    report = {"versions": versions(), "sets": {}}
    for name in names:
        cases = load(name)
        if name.startswith("postings"):
            report["sets"][name] = score_postings(cases, {c["id"]: predict_posting(c) for c in cases})
        else:
            report["sets"][name] = score_applicants(cases, {c["id"]: predict_applicant(c) for c in cases})
    return report


def targets(report):
    out = {}
    for name, result in report["sets"].items():
        m = result["metrics"]
        checks = {}
        if name.startswith("postings"):
            checks["clear_alternative_accuracy"] = m["clear_alternative_accuracy"] is None or m["clear_alternative_accuracy"] >= 0.95
            checks["preferred_as_required"] = m["preferred_as_required"] == 0
            if name == "postings_regression":
                checks["targeted_invented_years"] = m["targeted_invented_years"] == 0
                checks["kept_years_lost"] = m["kept_years_lost"] == 0
            else:
                checks["required_years_precision"] = (m["required_years_precision"] or 0) >= 0.98
                checks["required_years_recall"] = (m["required_years_recall"] or 0) >= 0.90
        else:
            checks["unsupported_claims"] = m["unsupported_claims"] == 0
        out[name] = checks
    return out


def dump(report):
    return json.dumps(report, indent=1, ensure_ascii=False, default=str) + "\n"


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
        sys.exit("The before-results are recorded once, with the Phase 4D.2 code.")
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
            if path in (RESULTS, BEFORE, AFTER_FREEZE) and "phase4d2_sets" in saved:
                report["phase4d2_sets"] = phase4d2_recheck()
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
        report["phase4d2_sets"] = phase4d2_recheck()
    out.write_text(dump(report), encoding="utf-8")
    for name, result in report["sets"].items():
        print(name, json.dumps(result["metrics"]), "problems:", result["cases_with_problems"])
    print("targets", json.dumps(report["targets"]))
    print("wrote", out.name)
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""
Phase 4D.2.2: the qualification evaluation (labels 4d22.1,
ground_truth/phase4d22_qualification_policy.md).

    cd <an empty temporary folder>
    JOB_AGENT_TESTING=1 PYTHONPATH=<repo>/backend <repo>/backend/venv/bin/python -m evaluation.phase4d22_qualification [option]

Sets:
- postings_dev: the new development postings.
- postings_regression: the 4D.2.1 regression set, the owner's Phase 4D.2.2
  examples and the 20 exposed 4D.2.1 held-out misses.
- postings_4d21_dev: the 4D.2.1 development set (regression now).
- postings_exposed_4d21: the complete exposed 4D.2.1 held-out set, read from
  its own file. Reported (the reproduced baseline and its changes), never
  fresh validation.
- e2e_dev: the development end-to-end applicant set. The posting is given as
  raw text and read by the posting reader; nothing pre-parsed is passed in.
- postings_heldout and e2e_heldout: the fresh held-out sets.

Options:
- (no option): every development set -> results/phase4d22_qualification.json,
  with the Phase 4D.2 experience sets re-read. Refused once the held-out sets
  have been run.
- --before: the same with the code before Phase 4D.2.2 (rules 4d21.1),
  recorded first -> results/phase4d22_qualification_before.json.
- --heldout-once: the fresh held-out sets, ONE time after the code is frozen
  -> results/phase4d22_qualification_heldout.json. Refuses to run again.
- --heldout-original: the held-out sets with the 4d21.1 code, AFTER the
  held-out run -> results/phase4d22_qualification_heldout_original.json.
- --after-freeze: the development sets for code changed after the held-out run
  -> results/phase4d22_qualification_after_freeze.json.
- --check: every recorded file is reproduced exactly (a file made with another
  version says so).

The held-out files are named only in HELDOUT. load() refuses them outside
--heldout-once and --heldout-original, and development output never prints
held-out examples, labels or predictions.

Nothing is fetched; no AI; no database.
"""

import argparse
import json
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
HERE = BACKEND / "evaluation"
DATA = HERE / "dataset"
DEV = {"postings_dev": DATA / "qualification_phase4d22_dev.json",
       "postings_regression": DATA / "qualification_phase4d22_regression.json",
       "postings_4d21_dev": DATA / "qualification_phase4d21_dev.json",
       "postings_exposed_4d21": DATA / "qualification_phase4d21_heldout.json",
       "e2e_dev": DATA / "qualification_phase4d22_e2e_dev.json"}
HELDOUT = {"postings_heldout": DATA / "qualification_phase4d22_heldout.json",
           "e2e_heldout": DATA / "qualification_phase4d22_e2e_heldout.json"}
RESULTS = HERE / "results" / "phase4d22_qualification.json"
BEFORE = HERE / "results" / "phase4d22_qualification_before.json"
HELDOUT_RESULTS = HERE / "results" / "phase4d22_qualification_heldout.json"
HELDOUT_ORIGINAL = HERE / "results" / "phase4d22_qualification_heldout_original.json"
AFTER_FREEZE = HERE / "results" / "phase4d22_qualification_after_freeze.json"
NO_YEARS_TEXT = "The posting does not ask for a number of years."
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
                out.append((key, float(option[key]) if key == "years" else option[key]))
    return tuple(sorted(out, key=str))


def _paths_key(paths):
    return sorted({_path_key(p) for p in paths}, key=str)


def read_structure(title, description, search_details=None, location=None):
    """What the posting reader records about qualifications: structure, paths and years."""
    from services.job_requirements import extract_requirements
    reading = extract_requirements(title, description, search_details, location)
    exp = reading["experience"]
    alts = [g for g in reading["groups"] if g.get("type") == "alternative"]
    clear = [g for g in alts if not g.get("unclear")]
    structure = "alternative" if clear else "unclear" if alts else "other"
    paths = [[{k: v} for k, v in option.items() if k in ("degree", "years", "experience", "education")]
             for group in clear for option in group.get("options") or []]
    return {"structure": structure, "paths": _paths_key(paths) if paths else None,
            "unresolved": any(g.get("unresolved") for g in alts),
            "min_years": exp.get("min_years"), "preferred_min_years": exp.get("preferred_min_years"),
            "optional": exp.get("optional"), "education": (reading.get("education") or {}).get("required")}


def predict_posting(case):
    return read_structure(case["title"], case["description"], case.get("search_details"), case.get("location"))


def _years_equal(a, b):
    return (a is None and b is None) or (a is not None and b is not None and float(a) == float(b))


def score_postings(cases, predictions):
    keys = ("cases", "clear", "clear_correct", "alternative", "alternative_correct", "nested", "nested_correct", "cumulative",
            "cumulative_correct", "unclear", "unclear_recognised", "unclear_with_years", "plain", "plain_correct", "conditional",
            "conditional_correct", "read_unclear_not_labelled_unclear", "targeted_no_years", "targeted_invented", "invented_years",
            "keep_years", "kept_years_lost", "req_expected", "req_predicted", "req_correct", "pref_expected", "pref_correct",
            "preferred_as_required", "optional_expected", "optional_correct", "alternative_where_none")
    t = {k: 0 for k in keys}
    rows = []
    for case in cases:
        e, p = case["expected"], predictions[case["id"]]
        problems = []
        t["cases"] += 1
        req, got = e["required_years"], p["min_years"]
        years_ok = _years_equal(req, got)
        t["req_expected"] += req is not None
        if got is not None:
            t["req_predicted"] += 1
            t["req_correct"] += req is not None and float(got) == float(req)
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
            pref_ok = _years_equal(p["preferred_min_years"], e["preferred_years"])
            t["pref_correct"] += pref_ok
            if not pref_ok:
                problems.append(f"preferred years {p['preferred_min_years']} (expected {e['preferred_years']:g})")
            if req is None and got is not None:
                t["preferred_as_required"] += 1
        if e["optional"]:
            t["optional_expected"] += 1
            t["optional_correct"] += bool(p["optional"])
            if not p["optional"]:
                problems.append("experience optional not recognised")
        structure = e["structure"]
        if structure != "unclear" and p["structure"] == "unclear":
            t["read_unclear_not_labelled_unclear"] += 1
        if structure in ("alternative", "nested"):
            t[structure] += 1
            ok = p["structure"] == "alternative" and p["paths"] == _paths_key(e["paths"]) and years_ok
            t[f"{structure}_correct"] += ok
            if e["clear"]:
                t["clear"] += 1
                t["clear_correct"] += ok
            if e.get("conditional"):
                t["conditional"] += 1
                t["conditional_correct"] += ok
            if not ok and not (p["structure"] == "alternative" and p["paths"] == _paths_key(e["paths"])):
                problems.append(f"{structure} read as {p['structure']} {p['paths']} (expected {_paths_key(e['paths'])})")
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
        "nested_accuracy": ratio(t["nested_correct"], t["nested"]),
        "cumulative_accuracy": ratio(t["cumulative_correct"], t["cumulative"]),
        "unclear_recognised": ratio(t["unclear_recognised"], t["unclear"]),
        "plain_accuracy": ratio(t["plain_correct"], t["plain"]),
        "conditional_coverage": ratio(t["conditional_correct"], t["conditional"]),
        "unknown_rate": ratio(t["read_unclear_not_labelled_unclear"], t["cases"] - t["unclear"]),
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


# ---------------------------------------------------------------- end to end

_STATUS = {"meets": "met", "gap": "not_met", "in_progress": "not_met", "below": "not_met"}


def predict_e2e(case):
    """Raw posting text -> posting reader -> matching -> the texts shown. Nothing pre-parsed is passed in."""
    from evaluation import dataset
    from evaluation.phase3e import REFERENCE_DATE
    from evaluation.phase3f import profile_for
    from services import job_matching
    job = dict(case["job"])
    cand = dict(case["candidate"])
    cand["resume_text"] = dataset.resume_text(cand)
    built = job_matching.build_candidate(profile_for(cand), REFERENCE_DATE)
    result = job_matching.match(built, job_matching.build_job(job), detail=True)
    degree = next((i for i in result.get("education") or [] if i.get("topic") == "degree"), None)
    exp = result.get("experience") or {}
    kind = (degree or {}).get("kind")
    parts, path = [], None
    if degree:
        status = degree.get("status")
        if kind == "alternative":
            parts.append(_STATUS.get(status, "unknown"))
            path = degree.get("path")
        elif kind == "unclear":
            parts.append("unknown")
        else:
            parts.append(_STATUS.get(status, "unknown"))
            path = "degree"
    if exp.get("min_years") is not None:
        if exp.get("status") == "below":
            parts.append("not_met")
        elif exp.get("status") in ("meets", "above_range") and not exp.get("needs_confirmation"):
            parts.append("met")
            path = path or "experience"
        else:
            parts.append("unknown")
    if not parts:
        outcome = "needs_information"
    elif "not_met" in parts:
        outcome = "not_met"
    elif all(p == "met" for p in parts):
        outcome = "met"
    else:
        outcome = "needs_information"
    return {"outcome": outcome, "path": path if outcome == "met" else None, "technical_label": result.get("technical_label"),
            "degree_kind": kind, "degree_status": degree and degree.get("status"), "degree_text": degree and degree.get("text"),
            "degree_outcome_text": degree and degree.get("outcome_text"), "experience_status": exp.get("status"),
            "experience_min_years": exp.get("min_years"), "experience_text": exp.get("text"),
            "experience_shown": not exp.get("covered_by_alternative")}


def score_e2e(cases, predictions):
    keys = ("cases", "correct", "outcome_correct", "met", "met_correct", "not_met", "not_met_correct", "needs_information",
            "needs_information_correct", "unsupported_claims", "false_gaps", "missed_gaps", "false_experience_requirements",
            "unsupported_strong", "explanations_checked", "explanations_consistent")
    t = {k: 0 for k in keys}
    rows, by_kind, postings = [], {}, {}
    for case in cases:
        e, p, s = case["expected"], predictions[case["id"]], case["structure"]
        t["cases"] += 1
        outcome_ok = e["outcome"] == p["outcome"]
        path_ok = e["outcome"] != "met" or e["path"] is None or e["path"] == p["path"]
        ok = outcome_ok and path_ok
        t["outcome_correct"] += outcome_ok
        t["correct"] += ok
        t[e["outcome"]] += 1
        t[f"{e['outcome']}_correct"] += ok
        problems = []
        if p["outcome"] == "met" and e["outcome"] != "met":
            t["unsupported_claims"] += 1
            problems.append("shown as met without the evidence for it")
        if p["outcome"] == "not_met" and e["outcome"] != "not_met":
            t["false_gaps"] += 1
            problems.append(f"a gap where the expected outcome is {e['outcome']}")
        if e["outcome"] == "not_met" and p["outcome"] != "not_met":
            t["missed_gaps"] += 1
        if s["structure"] in ("alternative", "unclear") and p["experience_min_years"] is not None:
            t["false_experience_requirements"] += 1
            problems.append(f"an experience requirement of {p['experience_min_years']:g} years the posting does not make")
        if p["technical_label"] == "strong" and e["outcome"] != "met":
            t["unsupported_strong"] += 1
            problems.append("Strong alignment without the qualification")
        # The explanation shown: the outcome sentence and no contradiction with the experience row.
        if s["structure"] in ("alternative", "unclear", "nested"):
            t["explanations_checked"] += 1
            consistent = True
            if s["structure"] == "alternative" and e.get("outcome_text") and p["degree_outcome_text"] != e["outcome_text"]:
                consistent = False
            if s["structure"] == "unclear" and "confirm" not in (p["degree_text"] or ""):
                consistent = False
            has_years_path = any("years" in o for path in (s.get("paths") or []) for o in path)
            if has_years_path and p["experience_shown"] and p["experience_text"] == NO_YEARS_TEXT:
                consistent = False
            t["explanations_consistent"] += consistent
            if not consistent:
                problems.append("explanation inconsistent")
        if not ok and not problems:
            problems.append(f"{p['outcome']}/{p['path']} (expected {e['outcome']}/{e['path']})")
        kind = case["candidate"]["kind"]
        by_kind.setdefault(kind, [0, 0])
        by_kind[kind][0] += 1
        by_kind[kind][1] += ok
        postings.setdefault(case["job"]["id"], case)
        rows.append({"id": case["id"], "job": case["job"]["id"], "kind": kind, "expected": e, "predicted": p, "problems": problems})

    # Posting level: the reader's structure for each posting, apart from the applicants.
    posting_rows = []
    for jid, case in postings.items():
        s = case["structure"]
        r = read_structure(case["job"]["title"], case["job"]["description"], case["job"].get("search_details"))
        if s["structure"] in ("alternative", "nested"):
            ok = r["structure"] == "alternative" and r["paths"] == _paths_key(s["paths"]) and \
                _years_equal(r["min_years"], s.get("req_years"))
        elif s["structure"] == "unclear":
            ok = r["structure"] == "unclear" and r["min_years"] is None
        else:
            ok = r["structure"] == "other" and _years_equal(r["min_years"], s.get("req_years"))
        posting_rows.append({"job": jid, "expected_structure": s["structure"], "predicted": r, "correct": ok})

    def ratio(a, b):
        return round(a / b, 3) if b else None

    metrics = {
        "decision_accuracy": ratio(t["correct"], t["cases"]),
        "outcome_accuracy": ratio(t["outcome_correct"], t["cases"]),
        "met_correct": f"{t['met_correct']}/{t['met']}",
        "not_met_correct": f"{t['not_met_correct']}/{t['not_met']}",
        "needs_information_correct": f"{t['needs_information_correct']}/{t['needs_information']}",
        "unsupported_claims": t["unsupported_claims"],
        "false_gaps": t["false_gaps"],
        "missed_gaps": t["missed_gaps"],
        "false_experience_requirements": t["false_experience_requirements"],
        "unsupported_strong": t["unsupported_strong"],
        "explanation_consistency": f"{t['explanations_consistent']}/{t['explanations_checked']}",
        "posting_structure_accuracy": f"{sum(r['correct'] for r in posting_rows)}/{len(posting_rows)}",
        "by_kind": {k: f"{v[1]}/{v[0]}" for k, v in sorted(by_kind.items())},
    }
    return {"metrics": metrics, "counts": t, "cases_with_problems": sum(1 for r in rows if r["problems"]),
            "postings": posting_rows, "rows": rows}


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
    out = {}
    for name, result in report["sets"].items():
        m = result["metrics"]
        checks = {}
        if name == "postings_exposed_4d21":
            out[name] = {"reported_only": True}
            continue
        if name.startswith("postings"):
            checks["clear_alternative_accuracy"] = m["clear_alternative_accuracy"] is None or m["clear_alternative_accuracy"] >= 0.95
            checks["preferred_as_required"] = m["preferred_as_required"] == 0
            checks["kept_years_lost"] = m["kept_years_lost"] == 0
            if name == "postings_regression":
                checks["targeted_invented_years"] = m["targeted_invented_years"] == 0
            else:
                checks["required_years_precision"] = (m["required_years_precision"] or 0) >= 0.98
                checks["required_years_recall"] = (m["required_years_recall"] or 0) >= 0.90
        else:
            checks["unsupported_claims"] = m["unsupported_claims"] == 0
        out[name] = checks
    return out


def dump(report):
    return json.dumps(report, indent=1, ensure_ascii=False, default=str) + "\n"


def _summary(report):
    for name, result in report["sets"].items():
        if name in HELDOUT and not _ALLOW_HELDOUT:
            continue
        print(name, json.dumps(result["metrics"]), "problems:", result["cases_with_problems"])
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
    from evaluation.phase4d21_qualification import phase4d2_recheck
    if args.before and BEFORE.exists():
        sys.exit("The before-results are recorded once, with the code before Phase 4D.2.2.")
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
            if "phase4d2_sets" in saved:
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
    _summary(report)
    print("wrote", out.name)
    return 0


if __name__ == "__main__":
    sys.exit(main())

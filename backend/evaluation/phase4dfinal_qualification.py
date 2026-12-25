"""
Phase 4D FINAL (qualification safety containment): the qualification
evaluation (labels 4d24.1; ground_truth/phase4dfinal_containment_policy.md).

    cd <an empty temporary folder>
    JOB_AGENT_TESTING=1 PYTHONPATH=<repo>/backend <repo>/backend/venv/bin/python -m evaluation.phase4dfinal_qualification [option]

Sets:
- Development and regression: every set of evaluation/phase4d24_qualification.py
  (read from its own file, labels as frozen) and the EXPOSED Phase 4D.2.4
  held-out sets (postings_exposed_4d24, e2e_exposed_4d24): regression now,
  reported apart, never fresh validation.
- Challenge (same author, written before the safeguards): postings_challenge,
  e2e_challenge. Read only by --challenge-once and --challenge-original.

Options:
- --before: development and regression with the Phase 4D.2.4 code (89a3a62,
  rules 4d21.4), recorded first -> results/phase4dfinal_qualification_before.json.
- (no option): development and regression with the frozen code
  -> results/phase4dfinal_qualification.json. Refused once the challenge run exists.
- --challenge-once: the challenge sets, ONE time, after the freeze
  -> results/phase4dfinal_qualification_challenge.json. Refuses to run again.
- --challenge-original: the challenge sets with the 89a3a62 code, after
  --challenge-once -> results/phase4dfinal_qualification_challenge_original.json.
- --compare: the named regression cases and every measure, before and after
  -> results/phase4dfinal_comparison.json (from the recorded files only).
- --check: every recorded file is reproduced exactly (a file made with another
  version says so).

Nothing is fetched; no AI; no database.
"""

import argparse
import json
import sys
from pathlib import Path

from evaluation import phase4d24_qualification as last

BACKEND = Path(__file__).resolve().parent.parent
HERE = BACKEND / "evaluation"
DATA = HERE / "dataset"
DEV = dict(last.DEV, postings_exposed_4d24=DATA / "qualification_phase4d24_heldout.json",
           e2e_exposed_4d24=DATA / "qualification_phase4d24_e2e_heldout.json")
CHALLENGE = {"postings_challenge": DATA / "qualification_phase4dfinal_challenge.json",
             "e2e_challenge": DATA / "qualification_phase4dfinal_e2e_challenge.json"}
RESULTS = HERE / "results" / "phase4dfinal_qualification.json"
BEFORE = HERE / "results" / "phase4dfinal_qualification_before.json"
CHALLENGE_RESULTS = HERE / "results" / "phase4dfinal_qualification_challenge.json"
CHALLENGE_ORIGINAL = HERE / "results" / "phase4dfinal_qualification_challenge_original.json"
COMPARISON = HERE / "results" / "phase4dfinal_comparison.json"
HELDOUT_4D24 = HERE / "results" / "phase4d24_qualification_heldout.json"
REPORTED_ONLY = last.REPORTED_ONLY | {"postings_exposed_4d24", "e2e_exposed_4d24"}
_ALLOW_CHALLENGE = False

# The named regression cases (policy section 3).
NAMED_POSTINGS = {"invented_mandatory_years": ["QW005", "QW006", "QW007", "QW008", "QW066", "QW071", "QW077", "QW125"],
                  "preferred_as_required": ["QW071", "QW077"]}
NAMED_JOBS = ["EW02", "EW11", "EW12", "EW22", "EW28"]
NAMED_CLAIMS = ["EW12-09", "EW22-02", "EW22-16", "EW22-17"]


def versions():
    return last.versions()


def load(name):
    if name in CHALLENGE:
        if not _ALLOW_CHALLENGE:
            raise SystemExit(f"refused: {name} is the challenge set (only --challenge-once and --challenge-original read it)")
        path = CHALLENGE[name]
    else:
        path = DEV[name]
    return json.loads(path.read_text(encoding="utf-8"))["cases"]


def evaluate(names):
    report = {"versions": versions(), "sets": {}}
    for name in names:
        cases = load(name)
        if name.startswith("postings"):
            report["sets"][name] = last.score_postings(cases, {c["id"]: last.predict_posting(c) for c in cases})
        else:
            report["sets"][name] = last.score_e2e(cases, {c["id"]: last.predict_e2e(c) for c in cases})
    return report


def targets(report):
    out = last.targets(report)
    for name in report["sets"]:
        if name in REPORTED_ONLY:
            out[name] = {"reported_only": True}
    return out


def dump(report):
    return json.dumps(report, indent=1, ensure_ascii=False, default=str) + "\n"


# ------------------------------------------------------------------ comparison

def _rows(report, name):
    return {r["id"]: r for r in report["sets"][name]["rows"]}


def _e2e_brief(row):
    p = row["predicted"]
    return {"outcome": p["outcome"], "path": p["path"], "label": row["expected"]["outcome"],
            "technical_label": p["technical_label"], "degree_text": p["degree_text"], "experience_text": p["experience_text"],
            "problems": row["problems"]}


def _posting_brief(row):
    p = row["predicted"]
    return {"structure": p["structure"], "paths": p["paths"], "min_years": p["min_years"],
            "preferred_min_years": p["preferred_min_years"], "unresolved": p["unresolved"],
            "label": {k: row["expected"][k] for k in ("structure", "required_years", "preferred_years")}, "problems": row["problems"]}


def _problem_ids(rows, needle):
    return sorted(i for i, r in rows.items() if any(needle in p for p in r["problems"]))


def compare(before, after, heldout_record):
    """The named cases and every measure, before (89a3a62) and after (the frozen code)."""
    out = {"before_versions": before["versions"], "after_versions": after["versions"], "named": {}, "sets": {}}
    for name in after["sets"]:
        mb, ma = before["sets"][name]["metrics"], after["sets"][name]["metrics"]
        out["sets"][name] = {k: {"before": mb.get(k), "after": ma.get(k)} for k in ma
                             if k not in ("by_kind", "by_category") and mb.get(k) != ma.get(k)}
        out["sets"][name]["cases_with_problems"] = {"before": before["sets"][name]["cases_with_problems"],
                                                    "after": after["sets"][name]["cases_with_problems"]}
    # Named postings (the 4D.2.4 held-out record lists them; the ids are pinned above).
    pb, pa = _rows(before, "postings_exposed_4d24"), _rows(after, "postings_exposed_4d24")
    out["named"]["postings"] = {cid: {"before": _posting_brief(pb[cid]), "after": _posting_brief(pa[cid])}
                                for cid in sorted(set(sum(NAMED_POSTINGS.values(), [])))}
    eb, ea = _rows(before, "e2e_exposed_4d24"), _rows(after, "e2e_exposed_4d24")
    out["named"]["claims"] = {cid: {"before": _e2e_brief(eb[cid]), "after": _e2e_brief(ea[cid])} for cid in NAMED_CLAIMS}
    held = {r["id"]: r for r in heldout_record["sets"]["e2e_heldout"]["rows"]}
    false_gaps = _problem_ids(held, "a gap where")
    out["named"]["false_gaps_4d24_record"] = len(false_gaps)
    out["named"]["false_gaps"] = {cid: {"before": _e2e_brief(eb[cid]), "after": _e2e_brief(ea[cid])} for cid in false_gaps}
    out["named"]["jobs"] = {}
    for job in NAMED_JOBS:
        ids = sorted(i for i in ea if ea[i]["job"] == job)
        out["named"]["jobs"][job] = {
            "cases": len(ids),
            "correct_before": sum(1 for i in ids if eb[i]["predicted"]["outcome"] == eb[i]["expected"]["outcome"]),
            "correct_after": sum(1 for i in ids if ea[i]["predicted"]["outcome"] == ea[i]["expected"]["outcome"]),
            "outcome_before": {i: eb[i]["predicted"]["outcome"] for i in ids},
            "outcome_after": {i: ea[i]["predicted"]["outcome"] for i in ids},
            "label": {i: ea[i]["expected"]["outcome"] for i in ids},
            "problems_before": {i: eb[i]["problems"] for i in ids if eb[i]["problems"]},
            "problems_after": {i: ea[i]["problems"] for i in ids if ea[i]["problems"]},
        }
    totals = {}
    for key, needle in (("unsupported_claims", "shown as met"), ("false_gaps", "a gap where"),
                        ("unsupported_strong", "Strong alignment"), ("false_experience_requirements", "an experience requirement")):
        totals[key] = {"before": _problem_ids(eb, needle), "after": _problem_ids(ea, needle)}
    out["named"]["e2e_exposed_4d24_problem_ids"] = totals
    out["named"]["postings_exposed_4d24_problem_ids"] = {
        "invented_years": {"before": _problem_ids(pb, "unconditional years"), "after": _problem_ids(pa, "unconditional years")}}
    return out


def _summary(report):
    for name, result in report["sets"].items():
        m = {k: v for k, v in result["metrics"].items() if k not in ("by_kind", "by_category")}
        print(name, json.dumps(m, ensure_ascii=False), "problems:", result["cases_with_problems"])
        if "by_category" in result["metrics"]:
            print("   by category", json.dumps({k: v["correct"] for k, v in result["metrics"]["by_category"].items()}))
    print("targets", json.dumps(report["targets"]))


def main(argv=None):
    global _ALLOW_CHALLENGE
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    for flag in ("--before", "--challenge-once", "--challenge-original", "--compare", "--check"):
        group.add_argument(flag, action="store_true")
    args = parser.parse_args(argv)
    if Path.cwd().resolve() == BACKEND.resolve():
        sys.exit("Run from an empty temporary folder, not from backend/.")
    import logging
    logging.disable(logging.WARNING)
    if args.before and BEFORE.exists():
        sys.exit("The before-results are recorded once, with the Phase 4D.2.4 code (89a3a62).")
    dev_names = list(DEV)
    if args.compare:
        before = json.loads(BEFORE.read_text(encoding="utf-8"))
        after = json.loads(RESULTS.read_text(encoding="utf-8"))
        out = compare(before, after, json.loads(HELDOUT_4D24.read_text(encoding="utf-8")))
        if CHALLENGE_RESULTS.exists() and CHALLENGE_ORIGINAL.exists():
            cb = json.loads(CHALLENGE_ORIGINAL.read_text(encoding="utf-8"))
            ca = json.loads(CHALLENGE_RESULTS.read_text(encoding="utf-8"))
            out["challenge"] = {name: {k: {"before": cb["sets"][name]["metrics"].get(k), "after": v}
                                       for k, v in ca["sets"][name]["metrics"].items() if k not in ("by_kind", "by_category")}
                                for name in ca["sets"]}
        COMPARISON.write_text(dump(out), encoding="utf-8")
        print("wrote", COMPARISON.name)
        return 0
    if args.check:
        same = True
        for path, names, held in ((BEFORE, dev_names, False), (RESULTS, dev_names, False),
                                  (CHALLENGE_RESULTS, list(CHALLENGE), True), (CHALLENGE_ORIGINAL, list(CHALLENGE), True)):
            if not path.exists():
                continue
            saved = json.loads(path.read_text(encoding="utf-8"))
            if saved["versions"] != versions():
                print(f"{path.name}: made with {saved['versions']}; reproduce it with that version")
                continue
            _ALLOW_CHALLENGE = held
            report = evaluate(names)
            report["targets"] = targets(report)
            if "challenge_run" in saved:
                report["challenge_run"] = saved["challenge_run"]
            ok = dump(report) == path.read_text(encoding="utf-8")
            same &= ok
            print(f"{path.name}: {'same' if ok else 'DIFFERENT'}")
        return 0 if same else 1
    if args.challenge_once or args.challenge_original:
        out = CHALLENGE_RESULTS if args.challenge_once else CHALLENGE_ORIGINAL
        if out.exists():
            raise SystemExit(f"refused: {out.name} exists (the challenge sets are run once)")
        if args.challenge_original and not CHALLENGE_RESULTS.exists():
            raise SystemExit("refused: run --challenge-once first")
        _ALLOW_CHALLENGE = True
        report = evaluate(list(CHALLENGE))
        report["targets"] = targets(report)
        report["challenge_run"] = {"once": True, "original_code": bool(args.challenge_original)}
    else:
        if CHALLENGE_RESULTS.exists() and not args.before:
            raise SystemExit("refused: the challenge sets have been run; the frozen record stays as it is")
        out = BEFORE if args.before else RESULTS
        report = evaluate(dev_names)
        report["targets"] = targets(report)
    out.write_text(dump(report), encoding="utf-8")
    _summary(report)
    print("wrote", out.name)
    return 0


if __name__ == "__main__":
    sys.exit(main())

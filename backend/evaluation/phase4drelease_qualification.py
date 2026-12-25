"""
Phase 4D release preparation (F1, the conservative fallback): the qualification
sets of Phase 4D FINAL, run again with the F1 code and compared case by case
with the Phase 4D FINAL records (65f5739, rules 4d21.5). Labels unchanged (4d24.1).

    cd <an empty temporary folder>
    JOB_AGENT_TESTING=1 PYTHONPATH=<repo>/backend <repo>/backend/venv/bin/python -m evaluation.phase4drelease_qualification [option]

Sets: every development and regression set of evaluation/phase4dfinal_qualification.py,
and the Phase 4D FINAL challenge sets. The challenge sets were examined in Phase 4D
FINAL (run once there, results published), so here they are regression sets,
reported apart (postings_exposed_challenge, e2e_exposed_challenge), never fresh
validation. Nothing here was tuned on them: F1 is the fallback proposed in the
Phase 4D closure report, implemented as proposed.

Options:
- (no option): every set with the current code -> results/phase4drelease_qualification.json.
  Refused once that record exists.
- --compare: every measure and every changed case, Phase 4D FINAL record against
  this record -> results/phase4drelease_comparison.json (from the recorded files only).
- --check: the record is reproduced exactly (a record made with another version says so).

Nothing is fetched; no AI; no database.
"""

import argparse
import json
import sys
from pathlib import Path

from evaluation import phase4d24_qualification as scoring
from evaluation import phase4dfinal_qualification as final

BACKEND = Path(__file__).resolve().parent.parent
HERE = BACKEND / "evaluation"
SETS = dict(final.DEV, postings_exposed_challenge=final.CHALLENGE["postings_challenge"],
            e2e_exposed_challenge=final.CHALLENGE["e2e_challenge"])
RENAMED = {"postings_exposed_challenge": "postings_challenge", "e2e_exposed_challenge": "e2e_challenge"}
REPORTED_ONLY = final.REPORTED_ONLY | set(RENAMED)
RESULTS = HERE / "results" / "phase4drelease_qualification.json"
COMPARISON = HERE / "results" / "phase4drelease_comparison.json"
BEFORE = final.RESULTS  # Phase 4D FINAL, development and regression (rules 4d21.5)
BEFORE_CHALLENGE = final.CHALLENGE_RESULTS  # Phase 4D FINAL, the challenge run (rules 4d21.5)

PROBLEMS = {"unsupported_claims": "shown as met", "false_gaps": "a gap where", "unsupported_strong": "Strong alignment",
            "false_experience_requirements": "an experience requirement", "invented_years": "unconditional years",
            "related_not_shown": "related experience not shown"}


def versions():
    return final.versions()


def load(name):
    return json.loads(SETS[name].read_text(encoding="utf-8"))["cases"]


def evaluate(names):
    report = {"versions": versions(), "sets": {}}
    for name in names:
        cases = load(name)
        if name.startswith("postings"):
            report["sets"][name] = scoring.score_postings(cases, {c["id"]: scoring.predict_posting(c) for c in cases})
        else:
            report["sets"][name] = scoring.score_e2e(cases, {c["id"]: scoring.predict_e2e(c) for c in cases})
    return report


def targets(report):
    out = scoring.targets(report)
    for name in report["sets"]:
        if name in REPORTED_ONLY:
            out[name] = {"reported_only": True}
    return out


def dump(report):
    return json.dumps(report, indent=1, ensure_ascii=False, default=str) + "\n"


# ------------------------------------------------------------------ comparison

def _rows(result):
    return {r["id"]: r for r in result["rows"]}


def _ids(rows, needle):
    return sorted(i for i, r in rows.items() if any(needle in p for p in r["problems"]))


def _strong_without_met(rows):
    """Strong shown for a case whose qualification is not met (shown or expected): never allowed."""
    return sorted(i for i, r in rows.items() if r["predicted"].get("technical_label") == "strong"
                  and (r["predicted"]["outcome"] != "met" or r["expected"]["outcome"] != "met"))


def _brief(row):
    p = row["predicted"]
    return {"outcome": p["outcome"], "path": p["path"], "technical_label": p["technical_label"],
            "label": row["expected"]["outcome"], "experience_text": p["experience_text"],
            "degree_outcome_text": p.get("degree_outcome_text"), "problems": row["problems"]}


def compare(before_sets, after):
    """Every measure, and every case whose shown result changed, Phase 4D FINAL (before) against F1 (after)."""
    out = {"before_versions": before_sets["versions"], "after_versions": after["versions"], "sets": {}, "totals": {}}
    totals = {"cases": 0, "changed": 0, "legitimate_met_now_needs_confirmation": [], "legitimate_met_now_other": [],
              "claims_removed": [], "new_problems": []}
    for name, result in after["sets"].items():
        before = before_sets["sets"][name]
        mb, ma = before["metrics"], result["metrics"]
        entry = {"metrics_changed": {k: {"before": mb.get(k), "after": ma.get(k)} for k in ma
                                     if k not in ("by_kind", "by_category") and mb.get(k) != ma.get(k)},
                 "cases_with_problems": {"before": before["cases_with_problems"], "after": result["cases_with_problems"]}}
        rb, ra = _rows(before), _rows(result)
        if name.startswith("postings"):
            changed = sorted(i for i in ra if ra[i]["predicted"] != rb[i]["predicted"])
            entry["changed_cases"] = changed
        else:
            changed = sorted(i for i in ra if ra[i]["predicted"] != rb[i]["predicted"])
            entry["changed_cases"] = {i: {"before": _brief(rb[i]), "after": _brief(ra[i])} for i in changed}
            entry["problem_ids"] = {key: {"before": _ids(rb, needle), "after": _ids(ra, needle)} for key, needle in PROBLEMS.items()}
            entry["strong_without_met"] = {"before": _strong_without_met(rb), "after": _strong_without_met(ra)}
            for i in changed:
                b, a = rb[i], ra[i]
                label = a["expected"]["outcome"]
                if b["predicted"]["outcome"] == "met" and label == "met" and a["predicted"]["outcome"] != "met":
                    key = ("legitimate_met_now_needs_confirmation" if a["predicted"]["outcome"] == "needs_information"
                           else "legitimate_met_now_other")
                    totals[key].append(i)
                if any(PROBLEMS["unsupported_claims"] in p for p in b["problems"]) and \
                        not any(PROBLEMS["unsupported_claims"] in p for p in a["problems"]):
                    totals["claims_removed"].append(i)
                new = sorted(set(a["problems"]) - set(b["problems"]))
                if new:
                    totals["new_problems"].append({"id": i, "set": name, "problems": new})
        totals["cases"] += len(ra)
        totals["changed"] += len(changed)
        out["sets"][name] = entry
    out["totals"] = totals
    return out


def _before_sets():
    """The Phase 4D FINAL records, with the challenge sets under their regression names."""
    dev = json.loads(BEFORE.read_text(encoding="utf-8"))
    challenge = json.loads(BEFORE_CHALLENGE.read_text(encoding="utf-8"))
    if dev["versions"] != challenge["versions"]:
        raise SystemExit("the Phase 4D FINAL records were made with different versions")
    sets = dict(dev["sets"])
    for new, old in RENAMED.items():
        sets[new] = challenge["sets"][old]
    return {"versions": dev["versions"], "sets": sets}


def _summary(report):
    for name, result in report["sets"].items():
        m = {k: v for k, v in result["metrics"].items() if k not in ("by_kind", "by_category")}
        print(name, json.dumps(m, ensure_ascii=False), "problems:", result["cases_with_problems"])
    print("targets", json.dumps(report["targets"]))


def main(argv=None):
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    for flag in ("--compare", "--check"):
        group.add_argument(flag, action="store_true")
    args = parser.parse_args(argv)
    if Path.cwd().resolve() == BACKEND.resolve():
        sys.exit("Run from an empty temporary folder, not from backend/.")
    import logging
    logging.disable(logging.WARNING)
    if args.compare:
        after = json.loads(RESULTS.read_text(encoding="utf-8"))
        COMPARISON.write_text(dump(compare(_before_sets(), after)), encoding="utf-8")
        print("wrote", COMPARISON.name)
        return 0
    if args.check:
        saved = json.loads(RESULTS.read_text(encoding="utf-8"))
        if saved["versions"] != versions():
            print(f"{RESULTS.name}: made with {saved['versions']}; reproduce it with that version")
            return 0
        report = evaluate(list(SETS))
        report["targets"] = targets(report)
        ok = dump(report) == RESULTS.read_text(encoding="utf-8")
        print(f"{RESULTS.name}: {'same' if ok else 'DIFFERENT'}")
        return 0 if ok else 1
    if RESULTS.exists():
        raise SystemExit(f"refused: {RESULTS.name} exists (recorded once; use --check)")
    report = evaluate(list(SETS))
    report["targets"] = targets(report)
    RESULTS.write_text(dump(report), encoding="utf-8")
    _summary(report)
    print("wrote", RESULTS.name)
    return 0


if __name__ == "__main__":
    sys.exit(main())

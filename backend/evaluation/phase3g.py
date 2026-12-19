"""
Phase 3G offline ranking comparison: D4 (the default) against D2 and D5,
A for reference, on identical inputs, under the selection rule written
and committed before any comparison
(evaluation/ground_truth/phase3g_selection_rule.md).

Data
  Phase 3G (fresh, frozen in 670a99e): 12 candidates x 46 jobs, split by
  candidate - dev GC01-GC07, held-out GC08-GC12. Final grades G combine a
  hand qualification grade Q and hand preference judgments (recorded
  separately); a secondary view scores against Q alone.
  Regression sets (unchanged grades): Phase 3F dev, Phase 3E dev, Phase 3A
  (with the C2 and C9 checks).

Same tie-aware metric code as Phase 3E/3F.

    venv/bin/python -m evaluation.phase3g                     dev + regression sets; writes results/phase3g_dev.json
    venv/bin/python -m evaluation.phase3g --check             reproduced exactly
    venv/bin/python -m evaluation.phase3g --decide            applies the rule to dev; writes results/phase3g_decision.json once
    venv/bin/python -m evaluation.phase3g --heldout-first-run  once, after the decision; never rewritten
"""

import json
import sys

from evaluation import dataset
from evaluation.phase3e import _r
from evaluation.phase3f import evaluate, run_regression_sets

RESULTS_PATH = dataset.HERE / "results" / "phase3g_dev.json"
DECISION_PATH = dataset.HERE / "results" / "phase3g_decision.json"
HELDOUT_FIRST_PATH = dataset.HERE / "results" / "phase3g_heldout_first_run.json"
DEFAULT = "D4_flexible_steps"
CHALLENGERS = ("D2_flexible_conflicts_first", "D5_flexible_steps_conflicts_first")
REFERENCE = "A_3e"
SHOWN = (REFERENCE, DEFAULT) + CHALLENGERS
# The limits of the selection rule, as written before the comparison.
MIN_GAIN, MAX_CANDIDATE_DROP, MAX_GROUP_DROP, MAX_P5_DROP, MAX_REGRESSION_DROP = 0.010, 0.050, 0.020, 0.020, 0.010
HELDOUT_WITHDRAW = 0.010


def _qualification_grades():
    data = dataset.relevance_phase3g_document()
    jobs = list(data["job_facts"])
    return {cid: {j: by_job.get(j, 0) for j in jobs} for cid, by_job in data["qualification"].items()}


def run_split(split):
    document = dataset.relevance_phase3g_document()
    candidates, jobs = dataset.candidates_phase3g(split), dataset.jobs_phase3g()
    final = evaluate(candidates, jobs, dataset.relevance_phase3g(), document["strict_violations"],
                     f"Phase 3G {split} candidates x 46 jobs (final grades G)")
    qualification = evaluate(candidates, jobs, _qualification_grades(), document["strict_violations"],
                             f"Phase 3G {split} - qualification grades Q only (secondary view)")
    return {"final": _trim(final), "qualification_only": _trim(qualification)}


def _trim(block):
    """Only the policies this phase compares, and changes against D4 (not A)."""
    keep = {name: block["means"][name] for name in SHOWN}
    per = {name: block["per_candidate"][name] for name in SHOWN}
    changes = {name: {cid: _r(per[name][cid]["tie_aware"]["ndcg_at_10"] - per[DEFAULT][cid]["tie_aware"]["ndcg_at_10"])
                      for cid in block["candidates"]} for name in SHOWN if name != DEFAULT}
    groups = {g: {name: block["by_group"][g][name] for name in SHOWN} for g in block["by_group"]}
    return {"label": block["label"], "candidates": block["candidates"], "jobs": block["jobs"], "means": keep,
            "by_group": groups, "groups": block["groups"], "ndcg10_change_vs_D4": changes, "per_candidate": per}


def dev_results():
    regression = run_regression_sets()
    from evaluation.phase3f import run_phase3f

    regression = {"phase3f_dev": _trim(run_phase3f("dev")), "phase3e_dev": _trim(regression["phase3e_dev"]),
                  "set3a": _trim_set3a(regression["set3a"])}
    return {"phase3g_dev": run_split("dev"), "regression": regression}


def _trim_set3a(block):
    out = _trim(block)
    for name in SHOWN:
        out["means"][name]["C2"] = block["means"][name]["C2"]
        out["means"][name]["C9"] = block["means"][name]["C9"]
    return out


def _checks(dev, regression, name):
    final = dev["final"]
    d4, ch = final["means"][DEFAULT], final["means"][name]
    gain = _r(ch["tie_aware"]["ndcg_at_10"] - d4["tie_aware"]["ndcg_at_10"])
    worst_candidate = min(final["ndcg10_change_vs_D4"][name].values())
    group_drops = {g: _r(v[name]["ndcg_at_10"] - v[DEFAULT]["ndcg_at_10"]) for g, v in final["by_group"].items()}
    p5 = _r(ch["tie_aware"]["precision_at_5"] - d4["tie_aware"]["precision_at_5"])
    regressions = {key: _r(block["means"][name]["tie_aware"]["ndcg_at_10"] - block["means"][DEFAULT]["tie_aware"]["ndcg_at_10"])
                   for key, block in regression.items()}
    c_checks = all(regression["set3a"]["means"][name][c] == regression["set3a"]["means"][DEFAULT][c] for c in ("C2", "C9"))
    checks = {
        "1_ndcg10_gain_at_least_0.010": {"value": gain, "pass": gain >= MIN_GAIN},
        "2_no_candidate_drop_over_0.050": {"value": worst_candidate, "pass": worst_candidate >= -MAX_CANDIDATE_DROP},
        "3_no_group_drop_over_0.020": {"value": group_drops, "pass": all(v >= -MAX_GROUP_DROP for v in group_drops.values())},
        "4_no_strict_violations_and_empty_slots_not_more": {
            "value": {"strict": ch["strict_violations_in_main"], "empty_top5": ch["unfilled_top5"],
                      "empty_top5_D4": d4["unfilled_top5"]},
            "pass": ch["strict_violations_in_main"] == 0 and ch["unfilled_top5"] <= d4["unfilled_top5"]},
        "5_p5_drop_at_most_0.020": {"value": p5, "pass": p5 >= -MAX_P5_DROP},
        "6_regression_sets_and_c2_c9": {"value": {**regressions, "C2_C9_unchanged": c_checks},
                                         "pass": all(v >= -MAX_REGRESSION_DROP for v in regressions.values()) and c_checks},
    }
    return checks, all(c["pass"] for c in checks.values())


def decide(dev):
    regression = dev["regression"]
    results = {name: _checks(dev["phase3g_dev"], regression, name) for name in CHALLENGERS}
    qualifying = [name for name in CHALLENGERS if results[name][1]]
    proposal = None
    if qualifying:
        best = max(qualifying, key=lambda n: dev["phase3g_dev"]["final"]["means"][n]["tie_aware"]["ndcg_at_10"])
        best_ndcg = dev["phase3g_dev"]["final"]["means"][best]["tie_aware"]["ndcg_at_10"]
        if best_ndcg > dev["phase3g_dev"]["final"]["means"][DEFAULT]["tie_aware"]["ndcg_at_10"]:
            proposal = best
    return {
        "rule": "evaluation/ground_truth/phase3g_selection_rule.md (committed in 670a99e, before any comparison)",
        "default": DEFAULT,
        "checks": {name: {"checks": checks, "qualifies": ok} for name, (checks, ok) in results.items()},
        "proposal": proposal,
        "decision": (f"Propose {proposal} for review (not switched; D4 stays the default until approved)"
                     if proposal else "D4 stays the default; nothing is proposed"),
        "note": "Decided on development data only, before the held-out run.",
    }


def heldout(decision):
    held = run_split("heldout")
    out = {"decision_before_heldout": decision["decision"], "heldout": held}
    proposal = decision["proposal"]
    if proposal:
        final = held["final"]
        gap = _r(final["means"][proposal]["tie_aware"]["ndcg_at_10"] - final["means"][DEFAULT]["tie_aware"]["ndcg_at_10"])
        worst = min(final["ndcg10_change_vs_D4"][proposal].values())
        limit4 = (final["means"][proposal]["strict_violations_in_main"] == 0 and
                  final["means"][proposal]["unfilled_top5"] <= final["means"][DEFAULT]["unfilled_top5"])
        withdrawn = gap < -HELDOUT_WITHDRAW or worst < -MAX_CANDIDATE_DROP or not limit4
        out["proposal_check"] = {"ndcg10_vs_D4": gap, "worst_candidate_vs_D4": worst, "limit4": limit4,
                                 "withdrawn": withdrawn,
                                 "result": f"{proposal} proposal {'WITHDRAWN' if withdrawn else 'stands (for review)'}"}
    return out


def _write(path, data):
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def _print_block(block):
    print(f"== {block['label']}")
    for name, m in block["means"].items():
        t = m["tie_aware"]
        extra = f" | C2 nDCG@10 {m['C2']['ndcg_at_10']} C9 MRR {m['C9']['mrr']}" if "C2" in m else ""
        print(f"  {name:36} nDCG@10 {t['ndcg_at_10']} P@5 {t['precision_at_5']} (ceiling {m['precision_ceiling']}) "
              f"MRR {t['mrr']} R@10 {t['recall_at_10']} | empty top5 {m['unfilled_top5']} strict "
              f"{m['strict_violations_in_main']}{extra}")


def main(argv):
    from evaluation.run_baseline import _make_safe

    _make_safe()
    if "--heldout-first-run" in argv:
        if HELDOUT_FIRST_PATH.exists():
            print("The first held-out run is already recorded; it is never rewritten.")
            return 1
        if not DECISION_PATH.exists():
            print("Record the decision on development data first (--decide).")
            return 1
        data = heldout(json.loads(DECISION_PATH.read_text(encoding="utf-8")))
        _write(HELDOUT_FIRST_PATH, data)
        _print_block(data["heldout"]["final"])
        _print_block(data["heldout"]["qualification_only"])
        print(data.get("proposal_check", {}).get("result", data["decision_before_heldout"]))
        return 0
    dev = dev_results()
    if "--check" in argv:
        same = RESULTS_PATH.exists() and json.loads(RESULTS_PATH.read_text(encoding="utf-8")) == json.loads(json.dumps(dev))
        print("phase3g results reproduced exactly" if same else "phase3g results CHANGED")
        return 0 if same else 1
    if "--decide" in argv:
        if DECISION_PATH.exists():
            print("The decision is already recorded; it is never rewritten.")
            return 1
        decision = decide(dev)
        _write(DECISION_PATH, decision)
        print(json.dumps(decision, indent=1))
        return 0
    if "--print" not in argv:
        _write(RESULTS_PATH, dev)
    _print_block(dev["phase3g_dev"]["final"])
    _print_block(dev["phase3g_dev"]["qualification_only"])
    for block in dev["regression"].values():
        _print_block(block)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

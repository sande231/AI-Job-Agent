"""
Phase 3F offline ranking comparison (Decision 1 and Decision 2).

Policies (services/job_ranking.py), all on the same local match:

  A  3e                        the Phase 3E order: a hard preference conflict
                               is the label "Preference conflict", ranked
                               after every "Worth reviewing" job
  B  career_first              A with the career area before gaps and skills
  C  career_level              B with the job level right after the career area
  D  flexible                  Decision 2: the label is the qualifications
                               match; a flexible conflict ranks the job one
                               label step lower; strict ("only") conflicts
                               and excluded keywords leave the main list
     flexible_conflicts_first  D, but flexible conflicts first decide
                               between jobs of the same step
     flexible_last             D, but flexible conflicts only break ties
                               after the skills (never a step lower)
     flexible_steps            D, but one step lower per flexible conflict
                               (never below the step after Worth reviewing)
     flexible_steps_conflicts_first  D4, then fewer flexible conflicts first

Data
  Phase 3F (fresh): 15 candidates x 60 jobs; grades include preferences
  (evaluation/ground_truth/phase3f_relevance_guide.md). Dev FC01-FC10;
  held-out FC11-FC15 (whole candidates).
  Phase 3E dev (14 x 80) and the Phase 3A set (9 x 44): unchanged grades
  that ignore preferences - a regression check only.

Same metric code as Phase 3E (tie-aware and fixed order). Main list =
the jobs a policy recommends (Strong, Good, Worth reviewing, not hidden).

Run: venv/bin/python -m evaluation.phase3f [--check] [--heldout-first-run]
"""

import json
import sys

from evaluation import dataset
from evaluation.phase3e import REFERENCE_DATE, RECOMMENDED_LABELS, _blocks_from_keys, _expected, _fixed, _r
from evaluation.metrics import mean

RESULTS_PATH = dataset.HERE / "results" / "phase3f_dev.json"
HELDOUT_FIRST_PATH = dataset.HERE / "results" / "phase3f_heldout_first_run.json"
POLICIES = ("3e", "career_first", "career_level", "flexible", "flexible_conflicts_first", "flexible_last",
            "flexible_steps", "flexible_steps_conflicts_first")
NAMES = {"3e": "A_3e", "career_first": "B_career_first", "career_level": "C_career_level",
         "flexible": "D_flexible", "flexible_conflicts_first": "D2_flexible_conflicts_first",
         "flexible_last": "D3_flexible_last", "flexible_steps": "D4_flexible_steps",
         "flexible_steps_conflicts_first": "D5_flexible_steps_conflicts_first"}
METRICS = ("precision_at_5", "ndcg_at_5", "ndcg_at_10", "mrr", "recall_at_10")


def profile_for(candidate):
    from evaluation.phase3e import profile_for as base

    profile = base(candidate)
    profile["preference_modes"] = candidate["profile"].get("preference_modes") or {}
    return profile


def _recommended(policy, result):
    if policy.startswith("flexible"):
        return result["technical_label"] in RECOMMENDED_LABELS and not result["_order"]["hidden"]
    return result["label_3e"] in RECOMMENDED_LABELS and not result["_order"]["keyword"]


def rank_all(candidate, jobs):
    from services import job_matching, job_ranking

    built = job_matching.build_candidate(profile_for(candidate), REFERENCE_DATE)
    order = [job["id"] for job in jobs]
    posted = {job["id"]: (job.get("search_details") or {}).get("created") for job in jobs}
    results = {job["id"]: job_matching.match(built, job_matching.build_job(job)) for job in jobs}
    out = {}
    for policy in POLICIES:
        ranked = job_ranking.rank([(j, posted[j], dict(results[j])) for j in order], policy)
        keys = {j: job_ranking.tie_key(results[j], policy) for j in order}
        out[policy] = {"order": ranked, "blocks": _blocks_from_keys([(j, keys[j]) for j in ranked]),
                       "recommended": {j for j in order if _recommended(policy, results[j])}}
    return out, results


def candidate_row(system, grades, results, strict=()):
    order, recommended = system["order"], system["recommended"]
    main = [j for j in order if j in recommended]
    top5 = order[:5]
    relevant = [j for j, g in grades.items() if g >= 2]
    return {
        "fixed": {k: _r(v) for k, v in _fixed(order, grades).items()},
        "tie_aware": {k: _r(v) for k, v in _expected(system["blocks"], grades).items()},
        "top5": [f"{j} (grade {grades[j]})" for j in top5],
        "relevant_total": len(relevant),
        "precision_ceiling": _r(min(5, len(relevant)) / 5),
        "unfilled_top5": sum(1 for j in top5 if j not in recommended),
        "irrelevant_in_top5": sum(1 for j in top5 if grades[j] == 0),
        # Jobs in the top 5 that clearly conflict with a preference (flexible or strict).
        "conflicts_in_top5": sum(1 for j in top5 if results[j]["preference_conflicts"] or results[j]["warned_by"]),
        # A job breaking a strict filter (hand-written facts) inside the main list.
        "strict_violations_in_main": sum(1 for j in main if j in strict),
        "relevant_in_main": sum(1 for j in relevant if j in recommended),
    }


def _means(rows, ids):
    rows = [rows[c] for c in ids]
    out = {kind: {k: _r(mean(r[kind][k] for r in rows if r[kind][k] is not None)) for k in METRICS}
           for kind in ("fixed", "tie_aware")}
    for key in ("unfilled_top5", "irrelevant_in_top5", "conflicts_in_top5", "strict_violations_in_main",
                "relevant_in_main", "relevant_total"):
        out[key] = sum(r[key] for r in rows)
    out["precision_ceiling"] = _r(mean(r["precision_ceiling"] for r in rows))
    return out


def evaluate(candidates, jobs, grades, strict, label):
    per = {NAMES[p]: {} for p in POLICIES}
    groups = {}
    for candidate in candidates:
        cid = candidate["id"]
        groups.setdefault(candidate.get("group") or "set3a", []).append(cid)
        systems, results = rank_all(candidate, jobs)
        for policy in POLICIES:
            per[NAMES[policy]][cid] = candidate_row(systems[policy], grades[cid], results, strict.get(cid, ()))
    ids = [c["id"] for c in candidates]
    means = {name: _means(rows, ids) for name, rows in per.items()}
    by_group = {g: {name: _means(per[name], members)["tie_aware"] for name in per} for g, members in groups.items()}
    changes = {name: {cid: _r(per[name][cid]["tie_aware"]["ndcg_at_10"] - per["A_3e"][cid]["tie_aware"]["ndcg_at_10"])
                      for cid in ids} for name in per if name != "A_3e"}
    return {"label": label, "candidates": ids, "jobs": len(jobs), "means": means, "by_group": by_group,
            "groups": groups, "ndcg10_change_vs_A": changes, "per_candidate": per}


def run_phase3f(split):
    document = dataset.relevance_phase3f_document()
    return evaluate(dataset.candidates_phase3f(split), dataset.jobs_phase3f(), dataset.relevance_phase3f(),
                    document["strict_violations"], f"Phase 3F {split} candidates x 60 jobs")


def run_regression_sets():
    """The unchanged Phase 3E dev set and Phase 3A set (grades ignore preferences)."""
    phase3e = evaluate(dataset.candidates_phase3e("dev"),
                       dataset.jobs_phase3e("dev") + dataset.jobs_phase3e("heldout"),
                       dataset.relevance_phase3e(), {}, "Phase 3E dev 14 x 80 (unchanged grades)")
    set3a_candidates = dataset.candidates()
    set3a = evaluate(set3a_candidates, dataset.jobs(), dataset.relevance(), {},
                     "Phase 3A set 9 x 44 (unchanged grades, C9 kept)")
    for name, rows in set3a["per_candidate"].items():
        set3a["means"][name]["C2"] = rows["C2"]["tie_aware"]
        set3a["means"][name]["C9"] = rows["C9"]["tie_aware"]
    return {"phase3e_dev": phase3e, "set3a": set3a}


def dev_results():
    return {"phase3f_dev": run_phase3f("dev"), **run_regression_sets()}


def _write(path, data):
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def _print(data):
    for key, block in data.items():
        if not isinstance(block, dict) or "means" not in block:
            continue
        print(f"== {block['label']}")
        for name, m in block["means"].items():
            t, f = m["tie_aware"], m["fixed"]
            extra = ""
            if "C2" in m:
                extra = f" | C2 nDCG@10 {m['C2']['ndcg_at_10']} C9 MRR {m['C9']['mrr']}"
            print(f"  {name:30} P@5 {t['precision_at_5']} (ceiling {m['precision_ceiling']}) nDCG@10 {t['ndcg_at_10']} "
                  f"MRR {t['mrr']} R@10 {t['recall_at_10']} | fixed nDCG@10 {f['ndcg_at_10']} | unfilled "
                  f"{m['unfilled_top5']} conflicts {m['conflicts_in_top5']} strict {m['strict_violations_in_main']}"
                  f"{extra}")


def main(argv):
    from evaluation.run_baseline import _make_safe

    _make_safe()
    if "--heldout-first-run" in argv:
        if HELDOUT_FIRST_PATH.exists():
            print("The first held-out run is already recorded; it is never rewritten.")
            return 1
        held = run_phase3f("heldout")
        _write(HELDOUT_FIRST_PATH, held)
        print(f"wrote {HELDOUT_FIRST_PATH.name}")
        _print({"heldout": held})
        return 0
    dev = dev_results()
    if "--check" in argv:
        same = json.loads(RESULTS_PATH.read_text()) == json.loads(json.dumps(dev))
        print("phase3f results reproduced exactly" if same else "phase3f results CHANGED")
        return 0 if same else 1
    if "--print" not in argv:
        _write(RESULTS_PATH, dev)
    _print(dev)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

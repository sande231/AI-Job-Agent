"""
Phase 3G.2 offline comparison of two engines on identical inputs: the
Phase 3G.1 engine (matching rules 3g.2, commit d7905e5) and the Phase 3G.2
engine, under the decision rule written and committed with the data
before any Phase 3G.2 matching change
(evaluation/ground_truth/phase3g2_decision_rule.md).

Data
  Phase 3G.2 (fresh): 18 candidates x 40 jobs, split by candidate - dev
  RC01-RC10, held-out RC11-RC18. Hand requirement labels per job, hand
  skill labels (with ambiguous skills) and months by area per candidate,
  and whether each posting's years are verified.
  Regression sets (unchanged labels): Phase 3G.1 dev, Phase 3G.1 held-out
  (seen in Phase 3G.1), Phase 3G dev, Phase 3F dev, Phase 3E dev, Phase 3A
  (with the C2 and C9 checks).

Ranking policy D4 (the default) for every engine; A (3E) for reference.

    venv/bin/python -m evaluation.phase3g2 --baseline-3g1       once, before any change: results/phase3g2_dev_engine_3g1.json
    venv/bin/python -m evaluation.phase3g2                      the current engine on dev; writes results/phase3g2_dev.json
    venv/bin/python -m evaluation.phase3g2 --check              reproduced exactly
    venv/bin/python -m evaluation.phase3g2 --decide             applies the rule; writes results/phase3g2_decision.json once
    venv/bin/python -m evaluation.phase3g2 --heldout-only PATH  held-out rows for whatever engine runs it (used in a worktree of d7905e5)
    venv/bin/python -m evaluation.phase3g2 --heldout-first-run PATH   once, after the decision; PATH = the 3G.1 engine's held-out rows
"""

import json
import sys

from evaluation import dataset
from evaluation.metrics import mean
from evaluation.phase3e import REFERENCE_DATE, _r
from evaluation.phase3f import METRICS, candidate_row, profile_for, rank_all
from evaluation.phase3g1 import _engine_versions, _key, _unit_names

RESULTS = dataset.HERE / "results"
BASELINE_PATH = RESULTS / "phase3g2_dev_engine_3g1.json"
RESULTS_PATH = RESULTS / "phase3g2_dev.json"
DECISION_PATH = RESULTS / "phase3g2_decision.json"
HELDOUT_FIRST_PATH = RESULTS / "phase3g2_heldout_first_run.json"
POLICIES = {"D4_flexible_steps": "flexible_steps", "A_3e": "3e"}
DEFAULT = "D4_flexible_steps"
# The limits of the decision rule, as written before any change.
MAX_RECALL_LOSS, MAX_NDCG_LOSS, MAX_CANDIDATE_DROP, MAX_REGRESSION_DROP = 0.020, 0.010, 0.100, 0.010
VERIFIED = ("meets", "above_range")


def _doc():
    return dataset.relevance_phase3g2_document()


def _units(detail, kind):
    return [(u, {_key(n) for n in _unit_names(u)}) for u in detail.get(kind) or []]


def missed_requirements(jobs, details):
    """Hand-labelled required groups the engine does not read as required."""
    labels = _doc()["job_labels"]
    total, missed, rows = 0, 0, {}
    for job in jobs:
        jid = job["id"]
        required = set().union(*[keys for _, keys in _units(details[jid], "requirements")] or [set()])
        lost = []
        for group in labels[jid]["required"]:
            total += 1
            if not {_key(n) for n in group} & required:
                lost.append(" or ".join(group))
                missed += 1
        if lost:
            rows[jid] = lost
    return {"required_groups": total, "missed": missed, "per_job": rows}


def skill_claims(candidate, details):
    """
    Over the hand-labelled required groups: true = the candidate has a skill
    of the group; claimed = the engine reads the group and reports it met.
    Groups whose only matching skill is ambiguous are left out.
    """
    from services.job_matching import COVERED

    labels = _doc()
    cl = labels["candidate_labels"][candidate["id"]]
    has = {_key(n) for n in cl["has_skills"]}
    ambiguous = {_key(n) for n in cl["ambiguous_skills"]}
    tp = fp = fn = 0
    wrong, lost = [], []
    for jid, detail in details.items():
        units = _units(detail, "requirements")
        for group in labels["job_labels"][jid]["required"]:
            keys = {_key(n) for n in group}
            true = bool(keys & has)
            if not true and keys & ambiguous:
                continue
            claimed = any(keys & ukeys and u.get("outcome") in COVERED for u, ukeys in units)
            if claimed and true:
                tp += 1
            elif claimed:
                fp += 1
                wrong.append(f"{jid}: {' or '.join(group)}")
            elif true:
                fn += 1
                lost.append(f"{jid}: {' or '.join(group)}")
    return {"tp": tp, "fp": fp, "fn": fn, "wrong": wrong, "not_credited": lost}


def false_matches(candidate, details):
    """Requirements reported as met (or related) through a skill the candidate does not show or list."""
    from services.job_matching import COVERED

    cl = _doc()["candidate_labels"][candidate["id"]]
    has = {_key(n) for n in cl["has_skills"]}
    ambiguous = {_key(n) for n in cl["ambiguous_skills"]}
    found = []
    for jid, detail in details.items():
        for unit in (detail.get("requirements") or []) + (detail.get("preferred_requirements") or []):
            used = list(unit.get("matched") or [])
            if unit.get("outcome") == "related" and unit.get("via"):
                used = [unit["via"]]
            elif unit.get("outcome") not in COVERED + ("partially",):
                continue
            for name in used:
                if _key(name) not in has and _key(name) not in ambiguous:
                    found.append(f"{jid}: {name}")
    return found


def experience_claims(candidate, details):
    """Postings with years: the engine's claim against the hand label."""
    labels = _doc()["experience"][candidate["id"]]
    incorrect, missed, rows = [], [], {}
    for jid, verified in labels.items():
        exp = details[jid].get("experience") or {}
        claimed = details[jid].get("experience_status") in VERIFIED and not details[jid].get("experience_needs_confirmation")
        rows[jid] = {"label_verified": verified, "status": details[jid].get("experience_status"),
                     "needs_confirmation": bool(details[jid].get("experience_needs_confirmation")),
                     "months_counted": exp.get("months")}
        if claimed and not verified:
            incorrect.append(jid)
        if verified and not claimed:
            missed.append(jid)
    return {"incorrect": incorrect, "missed_verified": missed, "per_job": rows}


def run(candidates, jobs, label):
    from services import job_matching

    grades = dataset.relevance_phase3g2()
    document = _doc()
    strict = document["strict_violations"]
    per = {name: {} for name in POLICIES}
    extra, groups, areas, details_any = {}, {}, {}, None
    built_jobs = {job["id"]: job_matching.build_job(job) for job in jobs}
    for candidate in candidates:
        cid = candidate["id"]
        groups.setdefault(candidate["group"], []).append(cid)
        areas.setdefault(candidate["area"], []).append(cid)
        systems, results = rank_all(candidate, jobs)
        for name, policy in POLICIES.items():
            per[name][cid] = candidate_row(systems[policy], grades[cid], results, strict.get(cid, ()))
        built = job_matching.build_candidate(profile_for(candidate), REFERENCE_DATE)
        details = {jid: job_matching.match(built, job, detail=True) for jid, job in built_jobs.items()}
        details_any = details_any or details
        relevant = [j for j, g in grades[cid].items() if g >= 2]
        extra[cid] = {
            "false_skill_matches": false_matches(candidate, details),
            "skills": skill_claims(candidate, details),
            "experience": experience_claims(candidate, details),
            "labels_of_relevant_jobs": {j: results[j]["technical_label"] for j in relevant},
            "strong_labels": sorted(j for j, r in results.items() if r["technical_label"] == "strong"),
            "hints_on_relevant_jobs": {j: len(details[j].get("profile_hints") or []) for j in relevant},
        }
    ids = [c["id"] for c in candidates]

    def means(name, members):
        rows = [per[name][c] for c in members]
        out = {k: _r(mean(r["tie_aware"][k] for r in rows if r["tie_aware"][k] is not None)) for k in METRICS}
        out["precision_ceiling"] = _r(mean(r["precision_ceiling"] for r in rows))
        for key in ("unfilled_top5", "strict_violations_in_main", "irrelevant_in_top5", "relevant_in_main", "relevant_total"):
            out[key] = sum(r[key] for r in rows)
        return out

    def skills_total(members):
        tp = sum(extra[c]["skills"]["tp"] for c in members)
        fp = sum(extra[c]["skills"]["fp"] for c in members)
        fn = sum(extra[c]["skills"]["fn"] for c in members)
        return {"tp": tp, "fp": fp, "fn": fn, "precision": _r(tp / (tp + fp)) if tp + fp else None,
                "recall": _r(tp / (tp + fn)) if tp + fn else None}

    summary = {name: means(name, ids) for name in POLICIES}
    thin = groups.get("incomplete_profile", [])
    incomplete = {
        "candidates": thin,
        "strong_labels": sum(len(extra[c]["strong_labels"]) for c in thin),
        "relevant_in_main": sum(per[DEFAULT][c]["relevant_in_main"] for c in thin),
        "relevant_total": sum(per[DEFAULT][c]["relevant_total"] for c in thin),
        "relevant_jobs_without_hints": sorted(f"{c}: {j}" for c in thin
                                              for j, n in extra[c]["hints_on_relevant_jobs"].items() if not n),
        "ndcg_at_10": _r(mean(per[DEFAULT][c]["tie_aware"]["ndcg_at_10"] for c in thin
                              if per[DEFAULT][c]["tie_aware"]["ndcg_at_10"] is not None)) if thin else None,
    }
    return {
        "label": label, "engine": _engine_versions(), "reference_date": REFERENCE_DATE,
        "candidates": ids, "jobs": len(jobs), "means": summary,
        "false_skill_matches": sum(len(extra[c]["false_skill_matches"]) for c in ids),
        "skills": skills_total(ids),
        "incorrect_experience_claims": sum(len(extra[c]["experience"]["incorrect"]) for c in ids),
        "missed_verified_experience": sum(len(extra[c]["experience"]["missed_verified"]) for c in ids),
        "incomplete_profiles": incomplete,
        "by_group": {g: means(DEFAULT, m) for g, m in groups.items()},
        "by_area": {a: means(DEFAULT, m) for a, m in areas.items()},
        "groups": groups, "areas": areas,
        "missed_requirements": missed_requirements(jobs, details_any),
        "per_candidate": {cid: {"D4": per[DEFAULT][cid], "A": per["A_3e"][cid], **extra[cid]} for cid in ids},
    }


def regression_sets():
    """D4 means on the unchanged sets; the Phase 3G.1 sets also with false matches and missed requirements."""
    from evaluation import phase3g1

    out = {}
    for split, name in (("dev", "phase3g1_dev"), ("heldout", "phase3g1_heldout")):
        block = phase3g1.run(dataset.candidates_phase3g1(split), dataset.jobs_phase3g1(), f"Phase 3G.1 {split}")
        m = block["means"][DEFAULT]
        out[name] = {"ndcg_at_10": m["ndcg_at_10"], "precision_at_5": m["precision_at_5"],
                     "unfilled_top5": m["unfilled_top5"], "strict_violations_in_main": m["strict_violations_in_main"],
                     "false_skill_matches": m["false_skill_matches"],
                     "missed_requirements": block["missed_requirements"]["missed"],
                     "per_candidate_D4": {c: r["D4"]["tie_aware"]["ndcg_at_10"] for c, r in block["per_candidate"].items()},
                     "false_skill_matches_list": {c: r["false_skill_matches"] for c, r in block["per_candidate"].items()
                                                  if r["false_skill_matches"]}}
    for key, row in phase3g1.regression_sets().items():
        out[key] = {"ndcg_at_10": row[DEFAULT]["ndcg_at_10"], "precision_at_5": row[DEFAULT]["precision_at_5"],
                    "unfilled_top5": row[DEFAULT]["unfilled_top5"],
                    "strict_violations_in_main": row[DEFAULT]["strict_violations_in_main"],
                    "per_candidate_D4": row["per_candidate_D4"]}
        if "C2" in row[DEFAULT]:
            out[key]["C2"], out[key]["C9"] = row[DEFAULT]["C2"], row[DEFAULT]["C9"]
    return out


def dev_results():
    return {"phase3g2_dev": run(dataset.candidates_phase3g2("dev"), dataset.jobs_phase3g2(),
                                "Phase 3G.2 dev RC01-RC10 x 40 jobs"),
            "regression": regression_sets()}


def compare(new, base):
    a, b = new["phase3g2_dev"], base["phase3g2_dev"]

    def d(x, y):
        return _r(x - y) if x is not None and y is not None else None

    per_candidate = {c: d(a["per_candidate"][c]["D4"]["tie_aware"]["ndcg_at_10"],
                          b["per_candidate"][c]["D4"]["tie_aware"]["ndcg_at_10"]) for c in a["candidates"]}
    regression = {k: d(new["regression"][k]["ndcg_at_10"], base["regression"][k]["ndcg_at_10"]) for k in base["regression"]}
    c_same = all(new["regression"]["set3a"][c] == base["regression"]["set3a"][c] for c in ("C2", "C9"))
    return {
        "ndcg_at_10": d(a["means"][DEFAULT]["ndcg_at_10"], b["means"][DEFAULT]["ndcg_at_10"]),
        "precision_at_5": d(a["means"][DEFAULT]["precision_at_5"], b["means"][DEFAULT]["precision_at_5"]),
        "incorrect_experience_claims": [b["incorrect_experience_claims"], a["incorrect_experience_claims"]],
        "missed_verified_experience": [b["missed_verified_experience"], a["missed_verified_experience"]],
        "false_skill_matches": [b["false_skill_matches"], a["false_skill_matches"]],
        "skill_precision": [b["skills"]["precision"], a["skills"]["precision"]],
        "skill_recall": [b["skills"]["recall"], a["skills"]["recall"]],
        "missed_requirements": [b["missed_requirements"]["missed"], a["missed_requirements"]["missed"]],
        "unfilled_top5": [b["means"][DEFAULT]["unfilled_top5"], a["means"][DEFAULT]["unfilled_top5"]],
        "strict_violations_in_main": a["means"][DEFAULT]["strict_violations_in_main"],
        "incomplete_profiles": [b["incomplete_profiles"], a["incomplete_profiles"]],
        "per_candidate": per_candidate,
        "regression": regression,
        "regression_3g1_false_matches": {k: [base["regression"][k]["false_skill_matches"], new["regression"][k]["false_skill_matches"]]
                                         for k in ("phase3g1_dev", "phase3g1_heldout")},
        "regression_3g1_missed_requirements": {k: [base["regression"][k]["missed_requirements"], new["regression"][k]["missed_requirements"]]
                                               for k in ("phase3g1_dev", "phase3g1_heldout")},
        "C2_C9_unchanged": c_same,
    }


def _not_higher_and_lower_if_any(pair):
    before, after = pair
    return after <= before and (before == 0 or after < before)


def decide(new, base):
    c = compare(new, base)
    inc_before, inc_after = c["incomplete_profiles"]
    drops = [v for v in c["per_candidate"].values() if v is not None]
    checks = {
        "1_incorrect_experience_claims": {"value": c["incorrect_experience_claims"],
                                          "pass": _not_higher_and_lower_if_any(c["incorrect_experience_claims"])},
        "2_false_skill_matches": {"value": c["false_skill_matches"],
                                  "pass": _not_higher_and_lower_if_any(c["false_skill_matches"])},
        "3_skill_recall_and_precision": {"value": {"precision": c["skill_precision"], "recall": c["skill_recall"]},
                                         "pass": c["skill_recall"][1] >= c["skill_recall"][0] - MAX_RECALL_LOSS
                                         and c["skill_precision"][1] >= c["skill_precision"][0]},
        "4_ndcg_not_lower_by_over_0.010": {"value": c["ndcg_at_10"], "pass": c["ndcg_at_10"] >= -MAX_NDCG_LOSS},
        "5_no_candidate_drop_over_0.100": {"value": min(drops), "pass": min(drops) >= -MAX_CANDIDATE_DROP},
        "6_strict_zero_and_empty_slots_not_more": {"value": {"strict": c["strict_violations_in_main"], "empty_top5": c["unfilled_top5"]},
                                                   "pass": c["strict_violations_in_main"] == 0
                                                   and c["unfilled_top5"][1] <= c["unfilled_top5"][0]},
        "7_incomplete_profiles": {"value": {"strong_labels": inc_after["strong_labels"],
                                            "relevant_in_main": [inc_before["relevant_in_main"], inc_after["relevant_in_main"]],
                                            "relevant_jobs_without_hints": inc_after["relevant_jobs_without_hints"]},
                                  "pass": inc_after["strong_labels"] == 0
                                  and inc_after["relevant_in_main"] >= inc_before["relevant_in_main"]
                                  and not inc_after["relevant_jobs_without_hints"]},
        "8_regression_sets": {"value": {**c["regression"], "C2_C9_unchanged": c["C2_C9_unchanged"],
                                        "false_matches_3g1": c["regression_3g1_false_matches"],
                                        "missed_requirements_3g1": c["regression_3g1_missed_requirements"]},
                              "pass": all(v >= -MAX_REGRESSION_DROP for v in c["regression"].values())
                              and c["C2_C9_unchanged"]
                              and all(a <= b for b, a in c["regression_3g1_false_matches"].values())
                              and all(a <= b for b, a in c["regression_3g1_missed_requirements"].values())},
    }
    kept = all(v["pass"] for v in checks.values())
    return {"rule": "evaluation/ground_truth/phase3g2_decision_rule.md (committed before any change)",
            "engines": {"before": base["phase3g2_dev"]["engine"], "after": new["phase3g2_dev"]["engine"]},
            "checks": checks, "kept": kept,
            "decision": "Keep the Phase 3G.2 engine" if kept else "The Phase 3G.2 engine fails the rule",
            "ranking_policy": "D4 stays the default (its keys are not changed)",
            "note": "Decided on development data only, before the held-out run."}


def _write(path, data):
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def _print(block):
    m = block["means"][DEFAULT]
    print(f"== {block['label']} ({block['engine']['matching_rules']})")
    print(f"  D4 nDCG@10 {m['ndcg_at_10']} P@5 {m['precision_at_5']} (ceiling {m['precision_ceiling']}) MRR {m['mrr']} "
          f"R@10 {m['recall_at_10']} | empty top5 {m['unfilled_top5']} strict {m['strict_violations_in_main']}")
    s = block["skills"]
    print(f"  false matches {block['false_skill_matches']} | skill precision {s['precision']} recall {s['recall']} "
          f"(tp {s['tp']} fp {s['fp']} fn {s['fn']}) | missed requirements {block['missed_requirements']['missed']}/"
          f"{block['missed_requirements']['required_groups']}")
    print(f"  incorrect experience claims {block['incorrect_experience_claims']} | missed verified experience "
          f"{block['missed_verified_experience']} | incomplete profiles {json.dumps(block['incomplete_profiles'])}")
    print("  D4 per candidate:", {c: r["D4"]["tie_aware"]["ndcg_at_10"] for c, r in block["per_candidate"].items()})


def heldout_rows():
    return run(dataset.candidates_phase3g2("heldout"), dataset.jobs_phase3g2(), "Phase 3G.2 held-out RC11-RC18 x 40 jobs")


def main(argv):
    from evaluation.run_baseline import _make_safe

    _make_safe()
    if "--heldout-only" in argv:
        path = argv[argv.index("--heldout-only") + 1]
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(heldout_rows(), handle, indent=1, ensure_ascii=False)
        print(f"wrote {path}")
        return 0
    if "--heldout-first-run" in argv:
        if HELDOUT_FIRST_PATH.exists():
            print("The first held-out run is already recorded; it is never rewritten.")
            return 1
        if not DECISION_PATH.exists():
            print("Record the decision on the development data first (--decide).")
            return 1
        with open(argv[argv.index("--heldout-first-run") + 1], encoding="utf-8") as handle:
            engine_3g1 = json.load(handle)
        current = heldout_rows()
        decision = json.loads(DECISION_PATH.read_text())
        per = {c: (_r(current["per_candidate"][c]["D4"]["tie_aware"]["ndcg_at_10"] -
                      engine_3g1["per_candidate"][c]["D4"]["tie_aware"]["ndcg_at_10"])
                   if current["per_candidate"][c]["D4"]["tie_aware"]["ndcg_at_10"] is not None else None)
               for c in current["candidates"]}
        out = {"decision_before_heldout": decision["decision"], "engine_3g1": engine_3g1, "engine_3g2": current,
               "change_D4_ndcg_at_10": _r(current["means"][DEFAULT]["ndcg_at_10"] - engine_3g1["means"][DEFAULT]["ndcg_at_10"]),
               "change_per_candidate": per}
        _write(HELDOUT_FIRST_PATH, out)
        print(f"wrote {HELDOUT_FIRST_PATH.name}")
        _print(engine_3g1)
        _print(current)
        return 0
    dev = dev_results()
    if "--baseline-3g1" in argv:
        if BASELINE_PATH.exists():
            print("The Phase 3G.1 engine baseline is already recorded; it is never rewritten.")
            return 1
        _write(BASELINE_PATH, dev)
        _print(dev["phase3g2_dev"])
        return 0
    if "--check" in argv:
        same = json.loads(RESULTS_PATH.read_text()) == json.loads(json.dumps(dev))
        print("phase3g2 results reproduced exactly" if same else "phase3g2 results CHANGED")
        return 0 if same else 1
    base = json.loads(BASELINE_PATH.read_text())
    if "--decide" in argv:
        if DECISION_PATH.exists():
            print("The decision is already recorded; it is never rewritten.")
            return 1
        _write(RESULTS_PATH, dev)
        result = decide(dev, base)
        _write(DECISION_PATH, result)
        print(json.dumps(result, indent=1))
        return 0
    if "--print" not in argv:
        _write(RESULTS_PATH, dev)
    _print(base["phase3g2_dev"])
    _print(dev["phase3g2_dev"])
    print(json.dumps({k: v for k, v in compare(dev, base).items() if k != "incomplete_profiles"}, indent=1)[:5000])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

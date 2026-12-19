"""
Phase 3G.1 offline comparison of two engines on identical inputs: the
Phase 3G engine (matching rules 3g.1, commit 248a5f9) and the Phase 3G.1
engine, under the decision rule written and committed with the data
before any Phase 3G.1 matching change
(evaluation/ground_truth/phase3g1_decision_rule.md).

Data
  Phase 3G.1 (fresh, frozen in f0e8a98): 30 candidates x 100 jobs in 13
  career areas, split by candidate - dev HC01-HC18, held-out HC19-HC30.
  Hand requirement labels per job (missed requirements) and hand skill
  labels per candidate (false skill matches).
  Regression sets (unchanged grades): Phase 3G dev, Phase 3F dev, Phase
  3E dev, Phase 3A (with the C2 and C9 checks).

Ranking policy D4 (the default) for every engine; A (3E) for reference.
Same tie-aware metric code as Phase 3E/3F/3G.

    venv/bin/python -m evaluation.phase3g1 --baseline-3g        once, before any change: results/phase3g1_dev_engine_3g.json
    venv/bin/python -m evaluation.phase3g1                      the current engine on dev; writes results/phase3g1_dev.json
    venv/bin/python -m evaluation.phase3g1 --check              reproduced exactly
    venv/bin/python -m evaluation.phase3g1 --decide             applies the rule; writes results/phase3g1_decision.json once
    venv/bin/python -m evaluation.phase3g1 --heldout-only PATH  held-out rows for whatever engine runs it (used in a worktree of 248a5f9)
    venv/bin/python -m evaluation.phase3g1 --heldout-first-run PATH   once, after the decision; PATH = the 3G engine's held-out rows
"""

import json
import sys

from evaluation import dataset
from evaluation.metrics import mean
from evaluation.phase3e import REFERENCE_DATE, _r
from evaluation.phase3f import METRICS, candidate_row, profile_for, rank_all

RESULTS = dataset.HERE / "results"
BASELINE_PATH = RESULTS / "phase3g1_dev_engine_3g.json"
RESULTS_PATH = RESULTS / "phase3g1_dev.json"
DECISION_PATH = RESULTS / "phase3g1_decision.json"
HELDOUT_FIRST_PATH = RESULTS / "phase3g1_heldout_first_run.json"
POLICIES = {"D4_flexible_steps": "flexible_steps", "A_3e": "3e"}
DEFAULT = "D4_flexible_steps"
# The limits of the decision rule, as written before any change.
MIN_GAIN, MAX_LOSS_WITH_COVERAGE, MIN_MISSED_CUT = 0.010, 0.005, 0.10
MAX_CANDIDATE_DROP, MAX_GROUP_DROP, MAX_REGRESSION_DROP = 0.100, 0.030, 0.010


def _key(name):
    """
    One spelling per skill, so hand labels and the engine's names compare:
    the catalogue's own name when it knows the label ("Microsoft Excel" is
    read as Excel), otherwise the label itself. This resolves spelling only;
    a label still counts as found only when the engine read it in the posting.
    """
    from services.skill_catalog import canonical_skill, detect_skills, skill_key

    if not name:
        return ""
    found = detect_skills(name)
    if len(found) == 1:
        return skill_key(canonical_skill(found[0]))
    return skill_key(canonical_skill(name))


def _engine_versions():
    from services import job_matching, skill_catalog

    return {"matching_rules": job_matching.MATCHING_RULES_VERSION,
            "catalog": getattr(skill_catalog, "CATALOG_VERSION", None)}


def _unit_names(unit):
    """The skills one requirement unit names (a single-skill unit's text is its skill)."""
    return [o.get("skill") for o in unit.get("options") or [] if o.get("skill")] or [unit.get("text")]


def _reading(detail):
    """The engine's reading of one posting: required and preferred skill keys."""
    required = {_key(n) for u in detail.get("requirements") or [] for n in _unit_names(u)}
    preferred = {_key(n) for u in detail.get("preferred_requirements") or [] for n in _unit_names(u)}
    return required, preferred


def missed_requirements(jobs, details):
    """Hand-labelled required groups the engine does not find at all (or finds only as preferred)."""
    labels = dataset.relevance_phase3g1_document()["job_labels"]
    rows, missed, as_preferred, total, years_missed, prose_missed, prose_total = {}, 0, 0, 0, 0, 0, 0
    for job in jobs:
        jid = job["id"]
        required, preferred = _reading(details[jid])
        label = labels[jid]
        lost, soft = [], []
        for group in label["required"]:
            keys = {_key(n) for n in group}
            total += 1
            prose_total += label["wording"] == "prose"
            if keys & required:
                continue
            if keys & preferred:
                soft.append(" or ".join(group))
                as_preferred += 1
                continue
            lost.append(" or ".join(group))
            missed += 1
            prose_missed += label["wording"] == "prose"
        years = (details[jid].get("experience") or {}).get("min_years")
        years_lost = label["years"] is not None and years is None
        years_missed += years_lost
        if lost or soft or years_lost:
            rows[jid] = {"missed": lost, "found_only_as_preferred": soft, "years_not_read": years_lost}
    return {"required_groups": total, "missed": missed, "found_only_as_preferred": as_preferred,
            "missed_share": _r(missed / total) if total else None,
            "prose_required_groups": prose_total, "prose_missed": prose_missed,
            "years_stated": sum(1 for l in labels.values() if l["years"] is not None), "years_not_read": years_missed,
            "per_job": rows}


def false_matches(candidate, details):
    """Requirements reported as met through a skill the candidate does not show or list (hand labels)."""
    has = {_key(n) for n in dataset.relevance_phase3g1_document()["candidate_labels"][candidate["id"]]["has_skills"]}
    from services.job_matching import COVERED

    found = []
    for jid, detail in details.items():
        for unit in (detail.get("requirements") or []) + (detail.get("preferred_requirements") or []):
            used = list(unit.get("matched") or [])
            if unit.get("outcome") == "related" and unit.get("via"):
                used = [unit["via"]]  # the candidate's own related skill
            elif unit.get("outcome") not in COVERED + ("partially",):
                continue
            for name in used:
                if _key(name) not in has:
                    found.append(f"{jid}: {name}")
    return found


def run(candidates, jobs, label):
    from services import job_matching

    grades = dataset.relevance_phase3g1()
    document = dataset.relevance_phase3g1_document()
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
            "labels_of_relevant_jobs": {j: results[j]["technical_label"] for j in relevant},
            "experience_of_relevant_jobs": {j: details[j]["experience_status"] for j in relevant},
            "career_of_relevant_jobs": {j: (results[j]["career"] or {}).get("status") for j in relevant},
        }
    ids = [c["id"] for c in candidates]

    def means(name, members):
        rows = [per[name][c] for c in members]
        out = {k: _r(mean(r["tie_aware"][k] for r in rows if r["tie_aware"][k] is not None)) for k in METRICS}
        out["precision_ceiling"] = _r(mean(r["precision_ceiling"] for r in rows))
        for key in ("unfilled_top5", "strict_violations_in_main", "irrelevant_in_top5", "relevant_in_main", "relevant_total"):
            out[key] = sum(r[key] for r in rows)
        return out

    summary = {name: means(name, ids) for name in POLICIES}
    for name in POLICIES:
        summary[name]["false_skill_matches"] = sum(len(extra[c]["false_skill_matches"]) for c in ids)
    return {
        "label": label, "engine": _engine_versions(), "reference_date": REFERENCE_DATE,
        "candidates": ids, "jobs": len(jobs), "means": summary,
        "by_group": {g: {name: means(name, m) for name in POLICIES} for g, m in groups.items()},
        "by_area": {a: {name: means(name, m) for name in POLICIES} for a, m in areas.items()},
        "groups": groups, "areas": areas,
        "missed_requirements": missed_requirements(jobs, details_any),
        "per_candidate": {cid: {"D4": per[DEFAULT][cid], "A": per["A_3e"][cid], **extra[cid]} for cid in ids},
    }


def regression_sets():
    """D4 and A means on the unchanged sets (Phase 3G dev, 3F dev, 3E dev, 3A with C2/C9)."""
    from evaluation import phase3g

    data = phase3g.dev_results()
    blocks = {"phase3g_dev": data["phase3g_dev"]["final"], **data["regression"]}
    out = {}
    for key, block in blocks.items():
        row = {}
        for name in POLICIES:
            m = block["means"][name]
            row[name] = {"ndcg_at_10": m["tie_aware"]["ndcg_at_10"], "precision_at_5": m["tie_aware"]["precision_at_5"],
                         "unfilled_top5": m["unfilled_top5"], "strict_violations_in_main": m["strict_violations_in_main"]}
            if "C2" in m:
                row[name]["C2"], row[name]["C9"] = m["C2"], m["C9"]
        row["per_candidate_D4"] = {c: v["tie_aware"]["ndcg_at_10"] for c, v in block["per_candidate"][DEFAULT].items()}
        out[key] = row
    return out


def dev_results():
    return {"phase3g1_dev": run(dataset.candidates_phase3g1("dev"), dataset.jobs_phase3g1(),
                                "Phase 3G.1 dev HC01-HC18 x 100 jobs"),
            "regression": regression_sets()}


def compare(new, base):
    """The current engine against the Phase 3G engine on dev (D4)."""
    a, b = new["phase3g1_dev"], base["phase3g1_dev"]

    def d(x, y):
        return _r(x - y)

    per_candidate = {c: d(a["per_candidate"][c]["D4"]["tie_aware"]["ndcg_at_10"],
                          b["per_candidate"][c]["D4"]["tie_aware"]["ndcg_at_10"]) for c in a["candidates"]}
    groups = {g: d(a["by_group"][g][DEFAULT]["ndcg_at_10"], b["by_group"][g][DEFAULT]["ndcg_at_10"]) for g in a["by_group"]}
    areas = {g: d(a["by_area"][g][DEFAULT]["ndcg_at_10"], b["by_area"][g][DEFAULT]["ndcg_at_10"]) for g in a["by_area"]}
    regression = {k: d(new["regression"][k][DEFAULT]["ndcg_at_10"], base["regression"][k][DEFAULT]["ndcg_at_10"])
                  for k in base["regression"]}
    c_same = all(new["regression"]["set3a"][DEFAULT][c] == base["regression"]["set3a"][DEFAULT][c] for c in ("C2", "C9"))
    return {"ndcg_at_10": d(a["means"][DEFAULT]["ndcg_at_10"], b["means"][DEFAULT]["ndcg_at_10"]),
            "precision_at_5": d(a["means"][DEFAULT]["precision_at_5"], b["means"][DEFAULT]["precision_at_5"]),
            "missed_requirements": [b["missed_requirements"]["missed"], a["missed_requirements"]["missed"]],
            "false_skill_matches": [b["means"][DEFAULT]["false_skill_matches"], a["means"][DEFAULT]["false_skill_matches"]],
            "unfilled_top5": [b["means"][DEFAULT]["unfilled_top5"], a["means"][DEFAULT]["unfilled_top5"]],
            "strict_violations_in_main": a["means"][DEFAULT]["strict_violations_in_main"],
            "per_candidate": per_candidate, "by_group": groups, "by_area": areas, "regression": regression,
            "C2_C9_unchanged": c_same}


def decide(new, base):
    c = compare(new, base)
    before, after = c["missed_requirements"]
    cut = (before - after) / before if before else 0.0
    checks = {
        "1_quality": {"value": {"ndcg_at_10_change": c["ndcg_at_10"], "missed_requirements": c["missed_requirements"],
                                "missed_cut": _r(cut)},
                      "pass": c["ndcg_at_10"] >= MIN_GAIN or (c["ndcg_at_10"] >= -MAX_LOSS_WITH_COVERAGE and cut >= MIN_MISSED_CUT)},
        "2_no_candidate_drop_over_0.100": {"value": min(c["per_candidate"].values()),
                                           "pass": min(c["per_candidate"].values()) >= -MAX_CANDIDATE_DROP},
        "3_no_group_or_area_drop_over_0.030": {"value": {"groups": c["by_group"], "areas": c["by_area"]},
                                               "pass": all(v >= -MAX_GROUP_DROP for v in
                                                           list(c["by_group"].values()) + list(c["by_area"].values()))},
        "4_strict_zero_and_empty_slots_not_more": {"value": {"strict": c["strict_violations_in_main"], "empty_top5": c["unfilled_top5"]},
                                                   "pass": c["strict_violations_in_main"] == 0 and c["unfilled_top5"][1] <= c["unfilled_top5"][0]},
        "5_false_skill_matches_not_higher": {"value": c["false_skill_matches"],
                                             "pass": c["false_skill_matches"][1] <= c["false_skill_matches"][0]},
        "6_regression_sets_and_c2_c9": {"value": {**c["regression"], "C2_C9_unchanged": c["C2_C9_unchanged"]},
                                        "pass": all(v >= -MAX_REGRESSION_DROP for v in c["regression"].values()) and c["C2_C9_unchanged"]},
    }
    kept = all(v["pass"] for v in checks.values())
    return {"rule": "evaluation/ground_truth/phase3g1_decision_rule.md (committed in f0e8a98, before any change)",
            "engines": {"before": base["phase3g1_dev"]["engine"], "after": new["phase3g1_dev"]["engine"]},
            "checks": checks, "kept": kept,
            "decision": ("Keep the Phase 3G.1 engine" if kept else "The Phase 3G.1 engine fails the rule"),
            "ranking_policy": "D4 stays the default (not reconsidered in this phase)",
            "note": "Decided on development data only, before the held-out run."}


def _write(path, data):
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def _print(block):
    m = block["means"]
    print(f"== {block['label']} ({block['engine']['matching_rules']})")
    for name, v in m.items():
        print(f"  {name:20} nDCG@10 {v['ndcg_at_10']} P@5 {v['precision_at_5']} (ceiling {v['precision_ceiling']}) "
              f"MRR {v['mrr']} R@10 {v['recall_at_10']} | empty top5 {v['unfilled_top5']} strict {v['strict_violations_in_main']} "
              f"false matches {v['false_skill_matches']}")
    mr = block["missed_requirements"]
    print(f"  missed requirements {mr['missed']}/{mr['required_groups']} (prose {mr['prose_missed']}/{mr['prose_required_groups']}), "
          f"only as preferred {mr['found_only_as_preferred']}, years not read {mr['years_not_read']}/{mr['years_stated']}")
    print("  D4 per candidate:", {c: r["D4"]["tie_aware"]["ndcg_at_10"] for c, r in block["per_candidate"].items()})


def heldout_rows():
    return run(dataset.candidates_phase3g1("heldout"), dataset.jobs_phase3g1(), "Phase 3G.1 held-out HC19-HC30 x 100 jobs")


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
            engine_3g = json.load(handle)
        current = heldout_rows()
        decision = json.loads(DECISION_PATH.read_text())
        per = {c: _r(current["per_candidate"][c]["D4"]["tie_aware"]["ndcg_at_10"] -
                     engine_3g["per_candidate"][c]["D4"]["tie_aware"]["ndcg_at_10"]) for c in current["candidates"]}
        out = {"decision_before_heldout": decision["decision"], "engine_3g": engine_3g, "engine_3g1": current,
               "change_D4_ndcg_at_10": _r(current["means"][DEFAULT]["ndcg_at_10"] - engine_3g["means"][DEFAULT]["ndcg_at_10"]),
               "change_per_candidate": per}
        _write(HELDOUT_FIRST_PATH, out)
        print(f"wrote {HELDOUT_FIRST_PATH.name}")
        _print(engine_3g)
        _print(current)
        return 0
    dev = dev_results()
    if "--baseline-3g" in argv:
        if BASELINE_PATH.exists():
            print("The Phase 3G engine baseline is already recorded; it is never rewritten.")
            return 1
        _write(BASELINE_PATH, dev)
        _print(dev["phase3g1_dev"])
        return 0
    if "--check" in argv:
        same = json.loads(RESULTS_PATH.read_text()) == json.loads(json.dumps(dev))
        print("phase3g1 results reproduced exactly" if same else "phase3g1 results CHANGED")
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
    _print(base["phase3g1_dev"])
    _print(dev["phase3g1_dev"])
    print(json.dumps(compare(dev, base), indent=1)[:4000])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

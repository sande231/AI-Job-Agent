"""
Phase 3E offline ranking comparison: five ways of ordering the same jobs
for the same synthetic candidates, measured against the hand-written
grades (written before any Phase 3E rule; same author - not an
independent judgment).

  A  legacy keyword    services/job_matcher.analyze_job: share of the
                       candidate's skills the description names
  B  basic coverage    share of the job's catalog skills the candidate
                       lists (the Phase 3A probe)
  C  requirements      Phase 3E requirement units (groups count once,
                       required before preferred), every skill the
                       candidate lists counted the same way
  D  evidence          C with Phase 3D evidence: skills only in a keyword
                       list need review and do not count; verified
                       evidence breaks ties
  E  full              D plus career area, level, experience, education,
                       all nine preferences and the labels, ordered by
                       services/job_ranking.py (policy "default"); the two
                       alternative policies are reported next to it

Data
  Phase 3E: 20 candidates x 80 jobs (dev CE01-CE14, held-out CE15-CE20;
  the held-out evaluation ranks each held-out candidate against all 80
  jobs). Phase 3A: 9 candidates x 44 jobs, C9 kept in every mean.

Handling of ties, zeros and empty slots
  - Fixed order: each system's own stable order (A/B: dataset order among
    equal scores; C/D/E: their last keys, then the job id).
  - Tie-aware: jobs a system cannot tell apart (equal on every ranking
    key) are treated as a random order; expected values are exact.
  - A job with a zero score (A/B), no matched requirement (C/D) or the
    label "Limited" or worse (E) is not a recommendation. Top-5 slots
    that only non-recommendations can fill are "unfilled".

Run: venv/bin/python -m evaluation.phase3e [--check] [--heldout-first-run]
"""

import json
import math
import sys

from evaluation import dataset
from evaluation.metrics import dcg, mean

RESULTS_PATH = dataset.HERE / "results" / "phase3e_dev.json"
SET3A_PATH = dataset.HERE / "results" / "phase3e_set3a.json"
HELDOUT_FIRST_PATH = dataset.HERE / "results" / "phase3e_heldout_first_run.json"
REFERENCE_DATE = "2026-12-01"
SYSTEMS = ("A_legacy_keyword", "B_basic_coverage", "C_requirements", "D_evidence", "E_full")
# The Phase 3E policies; "3e" was the app's order in Phase 3E (Phase 3F keeps
# these results reproducible with the Phase 3E label and keyword rule).
E_POLICIES = ("3e", "career_first", "preferences_last")
RECOMMENDED_LABELS = ("strong", "good", "review")


def _r(value, digits=3):
    return None if value is None else round(value, digits)


def profile_for(candidate):
    from services.candidate_profile import normalize_profile

    profile = normalize_profile(candidate["profile"])
    profile["resume_text"] = candidate["resume_text"]
    profile["evidence_review"] = {}
    profile["skill_sources"] = {}
    for key in ("experience_level", "career_areas", "preferred_technologies", "excluded_keywords"):
        profile[key] = candidate["profile"].get(key)
    return profile


# ---------------------------------------------------------------- systems

def _blocks_from_keys(keyed):
    """[(job_id, tie_key)] in order -> [[job ids equal on the tie key]]."""
    blocks = []
    last = object()
    for job_id, key in keyed:
        if blocks and key == last:
            blocks[-1].append(job_id)
        else:
            blocks.append([job_id])
        last = key
    return blocks


def run_systems(candidate, jobs):
    """{system: {"order": [ids], "blocks": [[ids]], "recommended": set, ...}}"""
    from services import job_matching, job_ranking
    from services.job_matcher import analyze_job
    from services.skill_catalog import canonical_skill, detect_skills

    out = {}
    skills = candidate["profile"]["skills"]
    mine = {canonical_skill(s) for s in skills}
    order = [job["id"] for job in jobs]

    # A and B: scores, dataset order among equals.
    for name in ("A_legacy_keyword", "B_basic_coverage"):
        scores = {}
        for job in jobs:
            if name == "A_legacy_keyword":
                scores[job["id"]] = analyze_job(job["description"], skills)["match_percentage"]
            else:
                found = set(detect_skills(job["description"]))
                scores[job["id"]] = len(found & mine) / len(found) if found else -1
        ranked = sorted(order, key=lambda j: (-scores[j], order.index(j)))
        out[name] = {"order": ranked, "blocks": _blocks_from_keys([(j, scores[j]) for j in ranked]),
                     "recommended": {j for j in order if scores[j] > 0},
                     "shown": {j: f"{scores[j]:.2f}" if name == "B_basic_coverage" else f"{scores[j]:g}" for j in order}}

    profile = profile_for(candidate)
    built = job_matching.build_candidate(profile, REFERENCE_DATE)
    readings = {job["id"]: job_matching.build_job(job) for job in jobs}
    posted = {job["id"]: (job.get("search_details") or {}).get("created") for job in jobs}

    # C and D: requirement units only.
    for name, components in (("C_requirements", ()), ("D_evidence", ("evidence",))):
        results = {j: job_matching.match(built, readings[j], components=components) for j in order}

        def key(j, with_verified=name == "D_evidence"):
            o = results[j]["_order"]
            none = results[j]["coverage"]["required"]["total"] == 0 or results[j]["insufficient"]
            return (int(none), o["missing"], -o["covered"]) + ((-o["verified"],) if with_verified else ()) + \
                (-o["preferred_covered"],)
        ranked = sorted(order, key=lambda j: key(j) + (j,))
        out[name] = {"order": ranked, "blocks": _blocks_from_keys([(j, key(j)) for j in ranked]),
                     "recommended": {j for j in order if results[j]["coverage"]["required"]["covered"] >= 1},
                     "shown": {j: results[j]["coverage"]["text"] for j in order},
                     "results": results}

    # E: everything, with the app's policy and the two alternatives.
    results = {j: job_matching.match(built, readings[j]) for j in order}
    for policy in E_POLICIES:
        name = "E_full" if policy == "3e" else f"E_alt_{policy}"
        items = [(j, posted[j], dict(results[j])) for j in order]
        ranked = job_ranking.rank(items, policy)
        keys = {j: job_ranking.tie_key(results[j], policy) for j in order}
        out[name] = {"order": ranked, "blocks": _blocks_from_keys([(j, keys[j]) for j in ranked]),
                     "recommended": {j for j in order if results[j]["label_3e"] in RECOMMENDED_LABELS
                                     and not results[j]["_order"]["keyword"]},
                     "shown": {j: job_matching.LABELS[results[j]["label_3e"]] for j in order},
                     "results": results}
    return out, built


# ---------------------------------------------------------------- metrics

def _expected(blocks, grades, k_p=5, k_n=(5, 10), k_r=10, relevant_from=2):
    """Exact expected P@k, nDCG@k, MRR and Recall@k with each block in random order."""
    position, hits, rec_hits = 0, 0.0, 0.0
    gains = {k: 0.0 for k in k_n}
    rr = None
    relevant_total = sum(1 for g in grades.values() if g >= relevant_from)
    for block in blocks:
        size = len(block)
        relevant = sum(1 for j in block if grades.get(j, 0) >= relevant_from)
        mean_gain = sum(2 ** grades.get(j, 0) - 1 for j in block) / size
        for offset in range(size):
            spot = position + offset
            if spot < k_p:
                hits += relevant / size
            if spot < k_r:
                rec_hits += relevant / size
            for k in k_n:
                if spot < k:
                    gains[k] += mean_gain / math.log2(spot + 2)
        if rr is None and relevant:
            total = math.comb(size, relevant)
            rr = sum(math.comb(size - 1 - j, relevant - 1) / total / (position + j + 1)
                     for j in range(size - relevant + 1))
        position += size
    ideal = {k: dcg(sorted(grades.values(), reverse=True)[:k]) for k in k_n}
    return {
        "precision_at_5": hits / k_p,
        "ndcg_at_5": None if ideal[5] == 0 else gains[5] / ideal[5],
        "ndcg_at_10": None if ideal[10] == 0 else gains[10] / ideal[10],
        "mrr": rr if rr is not None else 0.0,
        "recall_at_10": None if relevant_total == 0 else rec_hits / relevant_total,
    }


def _fixed(order, grades):
    return _expected([[j] for j in order], grades)


METRICS = ("precision_at_5", "ndcg_at_5", "ndcg_at_10", "mrr", "recall_at_10")


def candidate_metrics(system, grades, results=None, hard=None):
    order = system["order"]
    top5 = order[:5]
    recommended = system["recommended"]
    fixed = _fixed(order, grades)
    tie = _expected(system["blocks"], grades)
    relevant = [j for j, g in grades.items() if g >= 2]
    row = {
        "fixed": {k: _r(v) for k, v in fixed.items()},
        "tie_aware": {k: _r(v) for k, v in tie.items()},
        "top5": [f"{j} ({system['shown'][j]}, grade {grades[j]})" for j in top5],
        "irrelevant_in_top5": sum(1 for j in top5 if grades[j] == 0),
        "unfilled_top5": sum(1 for j in top5 if j not in recommended),
        "irrelevant_recommendations": sum(1 for j in recommended if grades[j] == 0),
        "recommended": len(recommended),
        "relevant_recommended": sum(1 for j in relevant if j in recommended),
        "relevant_total": len(relevant),
        "missed_relevant": sorted(j for j in relevant if j not in order[:10]),
        "largest_tie_in_top5": max((len(b) for b in system["blocks"] if set(b) & set(top5)), default=1),
    }
    if hard is not None:
        row["preference_conflicts_in_top5"] = sum(1 for j in top5 if hard[j])
    return row


def _means(rows, ids):
    rows = [rows[c] for c in ids if c in rows]
    out = {}
    for kind in ("fixed", "tie_aware"):
        out[kind] = {k: _r(mean(r[kind][k] for r in rows)) for k in METRICS}
    for key in ("irrelevant_in_top5", "unfilled_top5", "irrelevant_recommendations", "preference_conflicts_in_top5"):
        if rows and key in rows[0]:
            out[key] = sum(r[key] for r in rows)
    relevant = sum(r["relevant_total"] for r in rows)
    out["recommendation_coverage"] = _r(sum(r["relevant_recommended"] for r in rows) / relevant) if relevant else None
    return out


def _unsupported(candidate, jobs_by_id, systems):
    from services import job_matching
    from services.skill_catalog import canonical_skill, skill_key

    profile = profile_for(candidate)
    real = job_matching.build_candidate(profile, REFERENCE_DATE)
    keyword_only = {k for k, v in real["skills"].items() if v["strength"] == "keyword"}
    counts = {}
    for name in ("A_legacy_keyword", "B_basic_coverage", "C_requirements", "D_evidence", "E_full"):
        count = 0
        for j in systems[name]["order"][:5]:
            reading = job_matching.build_job(jobs_by_id[j])
            units = [u for u in reading["units"] if u["class"] == "required"] or reading["mentioned"]
            for unit in units:
                if all(skill_key(canonical_skill(n)) in keyword_only for n in unit["names"]):
                    count += 1
        counts[name] = count
    return counts


# ---------------------------------------------------------------- runs

def evaluate(candidates, jobs, grades, label):
    jobs_by_id = {j["id"]: j for j in jobs}
    per = {name: {} for name in SYSTEMS + tuple(f"E_alt_{p}" for p in E_POLICIES if p != "3e")}
    labels, unsupported, explain = {}, {}, {}
    for candidate in candidates:
        cid = candidate["id"]
        systems, built = run_systems(candidate, jobs)
        hard = {j: bool(r["preference_conflicts"]) for j, r in systems["E_full"]["results"].items()}
        for name in per:
            per[name][cid] = candidate_metrics(systems[name], grades[cid], hard=hard)
        results = systems["E_full"]["results"]
        labels[cid] = {lab: sorted(j for j, r in results.items() if r["label_3e"] == lab)
                       for lab in ("strong", "good", "review", "preference_conflict", "limited", "insufficient")}
        labels[cid]["excluded"] = sorted(j for j, r in results.items() if r["_order"]["keyword"])
        unsupported[cid] = _unsupported(candidate, jobs_by_id, systems)
        explain[cid] = {j: {"label": results[j]["label_3e"], "career": results[j]["career"]["status"],
                            "coverage": results[j]["coverage"]["text"], "gaps": results[j]["gaps"],
                            "conflicts": results[j]["preference_conflicts"], "grade": grades[cid][j]}
                        for j in systems["E_full"]["order"][:10]}
    groups = {}
    for candidate in candidates:
        groups.setdefault(candidate.get("group") or "set3a", []).append(candidate["id"])
    ids = [c["id"] for c in candidates]
    summary = {name: _means(rows, ids) for name, rows in per.items()}
    by_group = {g: {name: _means(per[name], members)["tie_aware"] for name in per} for g, members in groups.items()}
    return {
        "label": label,
        "candidates": ids,
        "jobs": len(jobs),
        "means": summary,
        "by_group": by_group,
        "groups": groups,
        "unsupported_skill_claims_top5": {name: sum(u[name] for u in unsupported.values()) for name in SYSTEMS},
        "per_candidate": per,
        "labels": labels,
        "e_top10": explain,
    }


def preference_accuracy(candidates_by_id, jobs_by_id):
    """The engine's preference results against the hand-written expectations (clear cases only) for these candidates."""
    from services import job_matching

    field_map = {"location": "preferred_locations", "work_arrangement": "work_arrangements",
                 "employment_type": "employment_types", "excluded_keyword": "excluded_keywords",
                 "remote_restriction": "preferred_locations"}
    status_map = {"aligned": {"aligned"}, "conflict": {"conflict"}, "uncertain": {"unknown", "partial"}}
    agree, rows = 0, []
    cache = {}
    expectations = [e for e in dataset.preference_expectations_phase3e() if e["candidate"] in candidates_by_id]
    for item in expectations:
        cid = item["candidate"]
        if cid not in cache:
            cache[cid] = job_matching.build_candidate(profile_for(candidates_by_id[cid]), REFERENCE_DATE)
        result = job_matching.match(cache[cid], job_matching.build_job(jobs_by_id[item["job"]]), detail=True)
        if item["field"] == "remote_restriction":
            # Shown whatever the preferences: a visible note, never a match or a conflict.
            got = "unknown" if result["location_note"] else "missing"
        else:
            got = result["preference_detail"][field_map[item["field"]]]["status"]
        ok = got in status_map[item["expected"]]
        agree += ok
        if not ok:
            rows.append({**item, "engine": got, "text": result["preference_detail"][field_map[item["field"]]]["text"]
                         if item["field"] != "remote_restriction" else result["location_note"]})
    total = len(expectations)
    return {"agree": agree, "total": total, "disagreements": rows}


def run(split="dev"):
    all_jobs = dataset.jobs_phase3e("dev") + dataset.jobs_phase3e("heldout")
    grades = dataset.relevance_phase3e()
    candidates = dataset.candidates_phase3e(split)
    return evaluate(candidates, all_jobs, grades, f"Phase 3E {split} candidates x 80 jobs")


def run_set3a():
    candidates = dataset.candidates()
    for c in candidates:
        c.setdefault("group", None)
    jobs = dataset.jobs()
    grades = dataset.relevance()
    out = evaluate(candidates, jobs, grades, "Phase 3A set: 9 candidates x 44 jobs (C9 kept)")
    for name, rows in out["per_candidate"].items():
        out["means"][name]["without_C9"] = _means(rows, [c["id"] for c in candidates if c["id"] != "C9"])["tie_aware"]
        out["means"][name]["C2"] = rows["C2"]["tie_aware"]
        out["means"][name]["C9"] = rows["C9"]["tie_aware"]
    return out


def _write(path, data):
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def dev_results():
    """What evaluation/results/phase3e_dev.json holds: the dev run and the preference expectations."""
    dev = run("dev")
    jobs = dataset.jobs_phase3e("dev") + dataset.jobs_phase3e("heldout")
    dev["preference_expectations"] = preference_accuracy({c["id"]: c for c in dataset.candidates_phase3e("dev")},
                                                         {j["id"]: j for j in jobs})
    return dev


def main(argv):
    from evaluation.run_baseline import _make_safe

    _make_safe()
    if "--heldout-first-run" in argv:
        if HELDOUT_FIRST_PATH.exists():
            print("The first held-out run is already recorded; it is never rewritten.")
            return 1
        held = run("heldout")
        jobs = dataset.jobs_phase3e("dev") + dataset.jobs_phase3e("heldout")
        held["preference_expectations"] = preference_accuracy(
            {c["id"]: c for c in dataset.candidates_phase3e("heldout")}, {j["id"]: j for j in jobs})
        _write(HELDOUT_FIRST_PATH, held)
        print(f"wrote {HELDOUT_FIRST_PATH.name}")
        return 0
    dev = dev_results()
    set3a = run_set3a()
    if "--check" in argv:
        same = json.loads(RESULTS_PATH.read_text()) == json.loads(json.dumps(dev)) and \
            json.loads(SET3A_PATH.read_text()) == json.loads(json.dumps(set3a))
        print("phase3e results reproduced exactly" if same else "phase3e results CHANGED")
        return 0 if same else 1
    _write(RESULTS_PATH, dev)
    _write(SET3A_PATH, set3a)
    for name, data in (("dev", dev), ("3A set", set3a)):
        print(f"== {name}")
        for system, m in data["means"].items():
            t, f = m["tie_aware"], m["fixed"]
            print(f"  {system:28} tie P@5 {t['precision_at_5']} nDCG@5 {t['ndcg_at_5']} nDCG@10 {t['ndcg_at_10']} "
                  f"MRR {t['mrr']} R@10 {t['recall_at_10']} | fixed nDCG@10 {f['ndcg_at_10']} | irr {m['irrelevant_in_top5']} "
                  f"unfilled {m['unfilled_top5']} irrRec {m['irrelevant_recommendations']} cov {m['recommendation_coverage']} "
                  f"prefConf {m.get('preference_conflicts_in_top5')}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

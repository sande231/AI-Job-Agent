"""
Phase 4D.2: what the experience attribution changes do to matching and
ranking. Every ranking set the project has is run with the D4 order
(policy "flexible_steps", unchanged), and each candidate's order, labels,
preference conflicts, level and experience findings are recorded:

- the Phase 3A set, the Phase 3E dev and held-out sets, Phase 3F, 3G,
  3G.1 and 3G.2 (dev and held-out), with their own frozen grades;
- the Phase 4D.2 ranking set (8 candidates x 36 postings; grades from the
  written rule in ground_truth/phase4d2_experience_policy.md, section 8).

    cd <an empty temporary folder>
    JOB_AGENT_TESTING=1 PYTHONPATH=<repo>/backend <repo>/backend/venv/bin/python -m evaluation.phase4d2_ranking --record before|after
    ... -m evaluation.phase4d2_ranking --compare     # results/phase4d2_ranking_comparison.json
    ... -m evaluation.phase4d2_ranking --check       # the file for the running reader is reproduced exactly

"before" is recorded with the reader as it was before Phase 4D.2 (run from
that version's code), "after" with the current reader. Nothing is fetched;
no AI; no database.
"""

import argparse
import json
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
HERE = BACKEND / "evaluation"
OUT = {"before": HERE / "results" / "phase4d2_ranking_before.json",
       "after": HERE / "results" / "phase4d2_ranking_after.json"}
COMPARISON = HERE / "results" / "phase4d2_ranking_comparison.json"
D4 = "flexible_steps"
BIG_DROP = 0.100


def _r(value):
    return None if value is None else round(value, 4)


def _sets():
    from evaluation import dataset
    out = {"phase3a": (dataset.candidates(), dataset.jobs(), dataset.relevance())}
    for split in ("dev", "heldout"):
        out[f"phase3e_{split}"] = (dataset.candidates_phase3e(split), dataset.jobs_phase3e(split), dataset.relevance_phase3e())
    for name in ("phase3f", "phase3g", "phase3g1", "phase3g2"):
        jobs = getattr(dataset, f"jobs_{name}")()
        grades = getattr(dataset, f"relevance_{name}")()
        for split in ("dev", "heldout"):
            out[f"{name}_{split}"] = (getattr(dataset, f"candidates_{name}")(split), jobs, grades)
    data = json.loads((HERE / "dataset" / "jobs_phase4d2_ranking.json").read_text(encoding="utf-8"))
    jobs = []
    for job in data["jobs"]:
        job = dict(job)
        job["description"] = dataset.job_description(job)
        jobs.append(job)
    candidates = []
    for cand in json.loads((HERE / "dataset" / "candidates_phase4d2.json").read_text(encoding="utf-8"))["candidates"]:
        cand = dict(cand)
        cand["resume_text"] = dataset.resume_text(cand) if cand["resume_sections"] else ""
        candidates.append(cand)
    grades = json.loads((HERE / "ground_truth" / "relevance_phase4d2.json").read_text(encoding="utf-8"))["grades"]
    out["phase4d2_ranking"] = (candidates, jobs, grades)
    return out


def _versions():
    from services import job_matching, job_ranking, job_understanding
    return {"reader_rules": job_understanding.RULES_VERSION, "matching_rules": job_matching.MATCHING_RULES_VERSION,
            "ranking_policy": job_ranking.POLICY_VERSION}


def run_set(candidates, jobs, grades):
    from services import job_matching, job_ranking
    from evaluation.metrics import ndcg_at_k, reciprocal_rank
    from evaluation.phase3e import REFERENCE_DATE
    from evaluation.phase3f import profile_for

    built_jobs = {job["id"]: job_matching.build_job(job) for job in jobs}
    posted = {job["id"]: (job.get("search_details") or {}).get("created") for job in jobs}
    out = {}
    for cand in candidates:
        cid = cand["id"]
        if cid not in grades:
            continue
        built = job_matching.build_candidate(profile_for(cand), REFERENCE_DATE)
        results = {jid: job_matching.match(built, job) for jid, job in built_jobs.items()}
        order = job_ranking.rank([(jid, posted[jid], dict(results[jid])) for jid in built_jobs], D4)
        g = {jid: grades[cid].get(jid, 0) for jid in built_jobs}
        per_job = {}
        for jid in built_jobs:
            detail = job_matching.match(built, built_jobs[jid], detail=True)
            level = detail.get("level_detail") or {}
            exp = detail.get("experience") or {}
            per_job[jid] = {
                "label": results[jid]["technical_label"],
                "conflicts": sorted(str(c) for c in (results[jid].get("preference_conflicts") or [])
                                    + (results[jid].get("flexible_conflicts") or [])),
                "gaps": results[jid]["gaps"],
                "job_level": built_jobs[jid]["level"], "job_level_source": built_jobs[jid]["level_source"],
                "level_status": level.get("status"), "level_text": level.get("text"),
                "experience_status": exp.get("status"), "experience_text": exp.get("text"),
                "min_years": built_jobs[jid]["reading"]["experience"].get("min_years"),
            }
        out[cid] = {
            "order": order,
            "ndcg_at_10": _r(ndcg_at_k(order, g, 10)),
            "mrr": _r(reciprocal_rank(order, g)),
            "top5": order[:5], "top10": order[:10],
            "jobs": per_job,
        }
    return out


def record():
    report = {"versions": _versions(), "sets": {}}
    for name, (candidates, jobs, grades) in _sets().items():
        report["sets"][name] = run_set(candidates, jobs, grades)
    return report


def dump(report):
    return json.dumps(report, indent=1, ensure_ascii=False) + "\n"


def compare(before, after):
    out = {"before": before["versions"], "after": after["versions"], "sets": {}, "totals": {}}
    totals = {k: 0 for k in ("candidates", "orders_changed", "top5_changed", "top10_changed", "label_changes",
                             "conflict_changes", "job_level_changes", "level_text_changes", "experience_text_changes",
                             "big_ndcg_drops")}
    for name, rows in before["sets"].items():
        new_rows = after["sets"][name]
        changed_jobs = set()
        per = {}
        nb, na, mb, ma = [], [], [], []
        for cid, b in rows.items():
            a = new_rows[cid]
            totals["candidates"] += 1
            jobs = {}
            for jid, jb in b["jobs"].items():
                ja = a["jobs"][jid]
                diff = {k: [jb[k], ja[k]] for k in jb if jb[k] != ja[k]}
                if diff:
                    jobs[jid] = diff
                    changed_jobs.add(jid)
                    totals["label_changes"] += "label" in diff
                    totals["conflict_changes"] += "conflicts" in diff
                    totals["level_text_changes"] += "level_text" in diff
                    totals["experience_text_changes"] += "experience_text" in diff
            moves = {jid: [b["order"].index(jid) + 1, a["order"].index(jid) + 1] for jid in b["order"]
                     if b["order"].index(jid) != a["order"].index(jid)}
            delta = None if b["ndcg_at_10"] is None or a["ndcg_at_10"] is None else _r(a["ndcg_at_10"] - b["ndcg_at_10"])
            if b["ndcg_at_10"] is not None:
                nb.append(b["ndcg_at_10"]); na.append(a["ndcg_at_10"])
            if b["mrr"] is not None:
                mb.append(b["mrr"]); ma.append(a["mrr"])
            row = {"ndcg_at_10": [b["ndcg_at_10"], a["ndcg_at_10"], delta], "mrr": [b["mrr"], a["mrr"]],
                   "top5_changed": b["top5"] != a["top5"], "top10_changed": b["top10"] != a["top10"],
                   "top5": [b["top5"], a["top5"]] if b["top5"] != a["top5"] else None,
                   "positions_moved": moves, "job_changes": jobs}
            totals["orders_changed"] += b["order"] != a["order"]
            totals["top5_changed"] += row["top5_changed"]
            totals["top10_changed"] += row["top10_changed"]
            if delta is not None and delta < -BIG_DROP:
                totals["big_ndcg_drops"] += 1
                row["investigate"] = True
            if jobs or moves:
                per[cid] = row
        job_levels = {}
        any_cand = next(iter(rows))
        for jid in rows[any_cand]["jobs"]:
            lb, la = rows[any_cand]["jobs"][jid], new_rows[any_cand]["jobs"][jid]
            if (lb["job_level"], lb["job_level_source"]) != (la["job_level"], la["job_level_source"]):
                job_levels[jid] = [[lb["job_level"], lb["job_level_source"]], [la["job_level"], la["job_level_source"]]]
        totals["job_level_changes"] += len(job_levels)

        def mean(values):
            return _r(sum(values) / len(values)) if values else None
        out["sets"][name] = {"candidates": len(rows), "mean_ndcg_at_10": [mean(nb), mean(na)], "mean_mrr": [mean(mb), mean(ma)],
                             "job_level_changes": job_levels, "jobs_with_any_change": sorted(changed_jobs),
                             "candidates_changed": per}
    out["totals"] = totals
    return out


def main(argv=None):
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--record", choices=sorted(OUT))
    group.add_argument("--compare", action="store_true")
    group.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    if Path.cwd().resolve() == BACKEND.resolve():
        sys.exit("Run from an empty temporary folder, not from backend/.")
    sys.path.insert(0, str(BACKEND))
    import logging
    logging.disable(logging.WARNING)
    if args.record:
        path = OUT[args.record]
        if args.record == "before" and path.exists():
            sys.exit("The before-results are recorded once, with the reader as it was before Phase 4D.2.")
        report = record()
        path.write_text(dump(report), encoding="utf-8")
        print(f"{path.name}: {sum(len(s) for s in report['sets'].values())} candidates, versions {report['versions']}")
        return 0
    if args.compare:
        before = json.loads(OUT["before"].read_text(encoding="utf-8"))
        after = json.loads(OUT["after"].read_text(encoding="utf-8"))
        result = compare(before, after)
        COMPARISON.write_text(dump(result), encoding="utf-8")
        print(json.dumps(result["totals"]))
        for name, s in result["sets"].items():
            print(f"  {name}: nDCG@10 {s['mean_ndcg_at_10']} MRR {s['mean_mrr']} job levels changed {len(s['job_level_changes'])}"
                  f" candidates changed {len(s['candidates_changed'])}")
        return 0
    ok = True
    current = record()
    for kind, path in OUT.items():
        if not path.exists():
            continue
        saved = json.loads(path.read_text(encoding="utf-8"))
        if saved["versions"] != current["versions"]:
            print(f"{path.name}: made with {saved['versions']}; reproduce it with that version")
            continue
        same = dump(current) == path.read_text(encoding="utf-8")
        print(f"{path.name}: " + ("same" if same else "DIFFERENT"))
        ok = ok and same
    if COMPARISON.exists() and all(p.exists() for p in OUT.values()):
        result = compare(json.loads(OUT["before"].read_text(encoding="utf-8")),
                         json.loads(OUT["after"].read_text(encoding="utf-8")))
        same = dump(result) == COMPARISON.read_text(encoding="utf-8")
        print(f"{COMPARISON.name}: " + ("same" if same else "DIFFERENT"))
        ok = ok and same
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())

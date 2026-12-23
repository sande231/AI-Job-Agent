"""
Phase 4D.2.1: what the qualification changes do to matching and ranking.
Every ranking set (the same as evaluation/phase4d2_ranking.py: 3A, 3E, 3F, 3G,
3G.1 and 3G.2 dev and held-out, and the 4D.2 ranking set) is run with the D4
order (policy "flexible_steps", unchanged).

Per candidate it records the order, nDCG@10, MRR and top-5/10. Per job it
records the label, preference conflicts, gaps, level, experience status and
text, plus the education findings (status and text) and the alternative
qualification the posting reader found.

    cd <an empty temporary folder>
    JOB_AGENT_TESTING=1 PYTHONPATH=<repo>/backend <repo>/backend/venv/bin/python -m evaluation.phase4d21_ranking --record before|after
    ... --compare     # results/phase4d21_ranking_comparison.json
    ... --check       # the file for the running code is reproduced exactly

"before" is recorded with the Phase 4D.2 code (a199e85), first. "after" is
recorded with the Phase 4D.2.1 code. Nothing is fetched; no AI; no database.
"""

import argparse
import json
import sys

from evaluation import phase4d2_ranking as base

HERE = base.HERE
OUT = {"before": HERE / "results" / "phase4d21_ranking_before.json",
       "after": HERE / "results" / "phase4d21_ranking_after.json"}
COMPARISON = HERE / "results" / "phase4d21_ranking_comparison.json"
WATCH = ("K01", "K02", "K08", "RC07", "HC15", "CE20", "RC15", "HC08", "RC11")


def run_set(candidates, jobs, grades):
    from services import job_matching
    from evaluation.phase3e import REFERENCE_DATE
    from evaluation.phase3f import profile_for

    out = base.run_set(candidates, jobs, grades)
    built_jobs = {job["id"]: job_matching.build_job(job) for job in jobs}
    for cand in candidates:
        cid = cand["id"]
        if cid not in out:
            continue
        built = job_matching.build_candidate(profile_for(cand), REFERENCE_DATE)
        for jid, job in built_jobs.items():
            detail = job_matching.match(built, job, detail=True)
            row = out[cid]["jobs"][jid]
            row["education"] = [[i.get("topic"), i.get("status"), i.get("text")] for i in detail.get("education") or []]
            row["alternatives"] = [g.get("options") for g in job["reading"]["groups"] if g.get("type") == "alternative"]
    return out


def record():
    report = {"versions": base._versions(), "sets": {}}
    for name, (candidates, jobs, grades) in base._sets().items():
        report["sets"][name] = run_set(candidates, jobs, grades)
    return report


def compare(before, after):
    out = base.compare(before, after)
    totals = {"education_status_changes": 0, "education_text_changes": 0, "gap_changes": 0, "alternative_changes": 0}
    for name, rows in before["sets"].items():
        changes = []
        for cid, b in rows.items():
            a = after["sets"][name][cid]
            for jid, jb in b["jobs"].items():
                ja = a["jobs"][jid]
                status_b = [e[:2] for e in jb["education"]]
                status_a = [e[:2] for e in ja["education"]]
                diff = {}
                if status_b != status_a:
                    totals["education_status_changes"] += 1
                    diff["education_status"] = [status_b, status_a]
                if jb["education"] != ja["education"]:
                    totals["education_text_changes"] += 1
                    diff["education"] = [jb["education"], ja["education"]]
                if jb["gaps"] != ja["gaps"]:
                    totals["gap_changes"] += 1
                    diff["gaps"] = [jb["gaps"], ja["gaps"]]
                if jb["alternatives"] != ja["alternatives"]:
                    totals["alternative_changes"] += 1
                    diff["alternatives"] = [jb["alternatives"], ja["alternatives"]]
                if diff:
                    changes.append({"candidate": cid, "job": jid, **diff})
        out["sets"][name]["qualification_changes"] = changes
    out["totals"].update(totals)
    out["watched"] = {}
    for name, rows in before["sets"].items():
        for cid in WATCH:
            if cid in rows:
                a = after["sets"][name][cid]
                out["watched"][cid] = {"set": name, "ndcg_at_10": [rows[cid]["ndcg_at_10"], a["ndcg_at_10"]],
                                       "mrr": [rows[cid]["mrr"], a["mrr"]], "order_same": rows[cid]["order"] == a["order"]}
    return out


def main(argv=None):
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--record", choices=sorted(OUT))
    group.add_argument("--compare", action="store_true")
    group.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    if base.Path.cwd().resolve() == base.BACKEND.resolve():
        sys.exit("Run from an empty temporary folder, not from backend/.")
    import logging
    logging.disable(logging.WARNING)
    if args.record:
        if args.record == "before" and OUT["before"].exists():
            sys.exit("The before-results are recorded once, with the Phase 4D.2 code.")
        report = record()
        OUT[args.record].write_text(base.dump(report), encoding="utf-8")
        print(f"{OUT[args.record].name}: {sum(len(s) for s in report['sets'].values())} candidates, versions {report['versions']}")
        return 0
    if args.compare:
        before, after = (json.loads(OUT[k].read_text(encoding="utf-8")) for k in ("before", "after"))
        result = compare(before, after)
        COMPARISON.write_text(base.dump(result), encoding="utf-8")
        print(json.dumps(result["totals"]))
        return 0
    same = True
    for key, path in OUT.items():
        if not path.exists():
            continue
        saved = json.loads(path.read_text(encoding="utf-8"))
        if saved["versions"] != base._versions():
            print(f"{path.name}: made with {saved['versions']}; reproduce it with that version")
            continue
        ok = base.dump(record()) == path.read_text(encoding="utf-8")
        same &= ok
        print(f"{path.name}: {'same' if ok else 'DIFFERENT'}")
    if COMPARISON.exists() and all(p.exists() for p in OUT.values()):
        before, after = (json.loads(OUT[k].read_text(encoding="utf-8")) for k in ("before", "after"))
        ok = base.dump(compare(before, after)) == COMPARISON.read_text(encoding="utf-8")
        same &= ok
        print(f"{COMPARISON.name}: {'same' if ok else 'DIFFERENT'}")
    return 0 if same else 1


if __name__ == "__main__":
    sys.exit(main())

"""
Phase 4D.2.3: what the qualification accuracy finalization (rules 4d21.3) does
to matching and ranking. Every ranking set of evaluation/phase4d21_ranking.py
(3A, 3E, 3F, 3G, 3G.1 and 3G.2 dev and held-out, and the 4D.2 ranking set) is
run with the D4 order (policy "flexible_steps", unchanged), recording the
same things per candidate and per job.

"before" is the Phase 4D.2.2 after-record (results/phase4d22_ranking_after.json,
rules 4d21.2, made by commit af499b9 and kept byte for byte); "after" is
recorded with the Phase 4D.2.3 code. The comparison lists every order, label,
gap, education and experience-text change, every nDCG@10 drop over 0.100
("investigate"), and the candidates named in the briefs (K01, K02, K08, RC07,
HC15, CE20, RC15, HC08, RC11, and CE17).

    cd <an empty temporary folder>
    JOB_AGENT_TESTING=1 PYTHONPATH=<repo>/backend <repo>/backend/venv/bin/python -m evaluation.phase4d23_ranking --record
    ... --compare     # results/phase4d23_ranking_comparison.json
    ... --check       # the after-record is reproduced exactly

Nothing is fetched; no AI; no database.
"""

import argparse
import json
import sys

from evaluation import phase4d2_ranking as base
from evaluation import phase4d21_ranking as previous

HERE = base.HERE
BEFORE = HERE / "results" / "phase4d22_ranking_after.json"
AFTER = HERE / "results" / "phase4d23_ranking_after.json"
COMPARISON = HERE / "results" / "phase4d23_ranking_comparison.json"
WATCH = previous.WATCH + ("CE17",)


def compare(before, after):
    previous_watch = previous.WATCH
    try:
        previous.WATCH = WATCH
        out = previous.compare(before, after)
    finally:
        previous.WATCH = previous_watch
    out["investigate"] = [
        {"set": name, "candidate": cid, "ndcg_at_10": row["ndcg_at_10"]}
        for name, block in out["sets"].items()
        for cid, row in (block.get("candidates_changed") or {}).items()
        if isinstance(row, dict) and row.get("investigate")
    ]
    return out


def main(argv=None):
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--record", action="store_true")
    group.add_argument("--compare", action="store_true")
    group.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    if base.Path.cwd().resolve() == base.BACKEND.resolve():
        sys.exit("Run from an empty temporary folder, not from backend/.")
    import logging
    logging.disable(logging.WARNING)
    if args.record:
        report = previous.record()
        AFTER.write_text(base.dump(report), encoding="utf-8")
        print(f"{AFTER.name}: {sum(len(s) for s in report['sets'].values())} candidates, versions {report['versions']}")
        return 0
    before = json.loads(BEFORE.read_text(encoding="utf-8"))
    if args.compare:
        result = compare(before, json.loads(AFTER.read_text(encoding="utf-8")))
        COMPARISON.write_text(base.dump(result), encoding="utf-8")
        print(json.dumps(result["totals"]))
        print("investigate:", json.dumps(result["investigate"]))
        return 0
    ok_after = base.dump(previous.record()) == AFTER.read_text(encoding="utf-8")
    ok_comparison = base.dump(compare(before, json.loads(AFTER.read_text(encoding="utf-8")))) == \
        COMPARISON.read_text(encoding="utf-8")
    print(f"{AFTER.name}: {'same' if ok_after else 'DIFFERENT'}")
    print(f"{COMPARISON.name}: {'same' if ok_comparison else 'DIFFERENT'}")
    return 0 if ok_after and ok_comparison else 1


if __name__ == "__main__":
    sys.exit(main())

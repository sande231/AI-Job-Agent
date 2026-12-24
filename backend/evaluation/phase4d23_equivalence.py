"""
Phase 4D.2.3: the performance changes give exactly the same output.

The optimised posting reader (pre-checks that skip clauses with no degree word or no
"year"/"yr"/"month", a per-posting memo of the years read in a clause, clause spans kept
per text and thread, one union search before the first-pass relation cues) is compared
with the same rules without them (commit 617653a, the "rules" commit). For every
posting text of every dataset (the fresh Phase 4D.2.3 held-out sets excluded before the
freeze), the reading (understand_posting), the requirements (extract_requirements) and a
detailed match against one synthetic candidate are serialised and hashed; the two
versions must agree on every posting.

    cd <an empty temporary folder>
    git -C <repo> archive 617653a backend | tar -x -C <dir>
    JOB_AGENT_TESTING=1 PYTHONPATH=<repo>/backend <repo>/backend/venv/bin/python -m evaluation.phase4d23_equivalence \
        --base <dir>/backend [--record]

Nothing is fetched; no AI; no database.
"""

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
DATASET = BACKEND / "evaluation" / "dataset"
RECORD = BACKEND / "evaluation" / "results" / "phase4d23_equivalence.json"

_HASHER = r'''
import glob, hashlib, json, logging, os, sys
from datetime import date
logging.disable(logging.WARNING)
from services import job_matching as jm, job_understanding as ju
from services.job_requirements import extract_requirements
texts = []
for f in sorted(glob.glob(os.path.join(sys.argv[1], "*.json"))):
    if "phase4d23" in f and "heldout" in f and sys.argv[2] != "all":
        continue
    try:
        d = json.load(open(f, encoding="utf-8"))
    except Exception:
        continue
    items = []
    if isinstance(d, dict):
        for k in ("cases", "jobs", "postings"):
            if isinstance(d.get(k), list):
                items += d[k]
    elif isinstance(d, list):
        items = d
    for it in items:
        if not isinstance(it, dict):
            continue
        job = it.get("job") if isinstance(it.get("job"), dict) else it
        desc = job.get("description")
        if desc is None and isinstance(job.get("description_lines"), list):
            desc = "\n".join(map(str, job["description_lines"]))
        if isinstance(desc, str) and desc.strip():
            texts.append((os.path.basename(f), str(it.get("id")), str(job.get("title") or ""), desc))
cand = jm.build_candidate({"resume_text": "Synthetic\nEducation\nB.S. Information Technology, Example University, 2016 - 2020\n"
                                          "Experience\nIT Support Specialist, Example Works, Jan 2019 - Dec 2024\n- Resolved tickets\n"
                                          "Skills\nPython, SQL, Excel", "skills": ["Python", "SQL", "Excel"]}, date(2026, 12, 1))
out = {}
for name, cid, title, desc in texts:
    r = ju.understand_posting(title, desc)
    e = extract_requirements(title, desc)
    m = jm.match(cand, jm.build_job({"title": title, "description": desc}), detail=True)
    out[f"{name}:{cid}"] = hashlib.sha256(json.dumps([r, e, m], sort_keys=True, default=str).encode()).hexdigest()
print(json.dumps({"rules": ju.RULES_VERSION, "hashes": out}))
'''


def hashes(backend, which):
    env = dict(os.environ, JOB_AGENT_TESTING="1", PYTHONPATH=str(backend))
    done = subprocess.run([sys.executable, "-c", _HASHER, str(DATASET), which], env=env, capture_output=True, text=True,
                          check=True, cwd=os.getcwd())
    return json.loads(done.stdout.strip().splitlines()[-1])


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", required=True)
    parser.add_argument("--record", action="store_true")
    parser.add_argument("--all", action="store_true", help="include the Phase 4D.2.3 held-out sets (after the held-out run)")
    args = parser.parse_args(argv)
    if Path.cwd().resolve() == BACKEND.resolve():
        sys.exit("Run from an empty temporary folder, not from backend/.")
    which = "all" if args.all else "dev"
    base, current = hashes(Path(args.base).resolve(), which), hashes(BACKEND, which)
    different = sorted(k for k in base["hashes"] if base["hashes"][k] != current["hashes"].get(k))
    report = {
        "compared": "the rules without the performance changes (commit 617653a) and the optimised reader",
        "rules": [base["rules"], current["rules"]],
        "postings": len(base["hashes"]),
        "same_postings": base["hashes"].keys() == current["hashes"].keys(),
        "different": different,
        "digest": hashlib.sha256(json.dumps(current["hashes"], sort_keys=True).encode()).hexdigest(),
        "heldout_included": args.all,
    }
    print(json.dumps({k: v for k, v in report.items()}, indent=1))
    if args.record:
        RECORD.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    return 0 if not different and report["same_postings"] else 1


if __name__ == "__main__":
    sys.exit(main())

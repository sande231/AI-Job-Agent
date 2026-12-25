"""
Phase 4D.2 benchmark: Phase 4D.1 (the reader and matching before Phase 4D.2,
extracted with git archive) and Phase 4D.2 on the same synthetic inputs (no
network, no real data, no AI).

    cd backend
    JOB_AGENT_TESTING=1 venv/bin/python -m evaluation.benchmark_phase4d2 OUT.json [--backend DIR] [--runs 3]

--backend measures another copy of the backend on this machine with the same
Python and the same inputs.

Per size (100 ... 20,000 saved postings), everything the Phase 4D.1 benchmark
measures (benchmark_phase4d1.one_run: Find & Save, the full-1 and compact-1
lists, details, dashboard, trends, duplicate review, grouping, GET /sources,
hide and restore, the salary of every saved posting, pay-heavy texts), and:
- experience_text_ms: the posting reader on `size` experience-heavy texts
  (the 111 Phase 4D.2 dev postings, repeated), the same texts for both
  versions, the reader's caches cleared first
- experience_match_ms: the job side of matching (job_matching.build_job, which
  reads the level and years) for the same texts, caches cleared first
- experience_levels: how many of those texts got a level (not a speed measure)

Safety: as the Phase 4D.1 benchmark (JOB_AGENT_TESTING=1, a new temporary
folder for every run, no .env, requests.get replaced, no AI).
"""

import argparse
import json
import os
import statistics
import sys
import time
from pathlib import Path

from evaluation import tempdirs  # Phase 4D release preparation: folders removed at exit

SIZES = (100, 1000, 5000, 10000, 20000)
HERE = Path(__file__).resolve().parent
SALARY_DEV = HERE / "dataset" / "salary_phase4d1_dev.json"
EXPERIENCE_DEV = HERE / "dataset" / "experience_phase4d2_dev.json"


def _text(case):
    return case.get("description") or "\n".join(case.get("description_lines") or []) or case.get("text") or ""


def one_run(size, pay_cases, experience_cases):
    from evaluation.benchmark_phase4d1 import clear_reader_caches, one_run as phase4d1_run

    out = phase4d1_run(size, pay_cases)
    from services import job_matching
    from services.job_understanding import understand_posting

    texts = [experience_cases[index % len(experience_cases)] for index in range(size)]
    clear_reader_caches()
    levels = 0
    start = time.perf_counter()
    for case in texts:
        levels += understand_posting(case["title"], _text(case), {})["experience"].get("level") is not None
    out["experience_text_ms"] = round((time.perf_counter() - start) * 1000, 2)
    out["experience_levels"] = levels

    clear_reader_caches()
    job_matching.clear_caches()
    start = time.perf_counter()
    for index, case in enumerate(texts):
        job_matching.build_job({"id": index, "title": case["title"], "description": _text(case)})
    out["experience_match_ms"] = round((time.perf_counter() - start) * 1000, 2)
    return out


def main_cli(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("out")
    parser.add_argument("--backend", default=None)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--sizes", default=",".join(map(str, SIZES)))
    args = parser.parse_args(argv)

    os.environ["JOB_AGENT_TESTING"] = "1"
    import dotenv
    dotenv.load_dotenv = lambda *a, **k: False
    for key in list(os.environ):
        if key.startswith(("OPENAI", "ADZUNA")):
            del os.environ[key]

    pay_cases = [case for case in json.loads(SALARY_DEV.read_text(encoding="utf-8"))["cases"] if "description" in case]
    experience_cases = json.loads(EXPERIENCE_DEV.read_text(encoding="utf-8"))["cases"]
    here = HERE.parent
    backend = Path(args.backend).resolve() if args.backend else here
    out_path = Path(args.out).resolve()
    if args.backend:
        sys.path[:] = [p for p in sys.path if Path(p or ".").resolve() != here]
    sys.path.insert(0, str(backend))
    os.chdir(tempdirs.make("p4d2-bench-"))
    import logging
    logging.disable(logging.CRITICAL)

    from services import job_discovery_service as jds
    assert Path(jds.__file__).resolve().is_relative_to(backend), "measuring the wrong copy"
    from evaluation.benchmark_phase4c import raise_limits
    raise_limits(jds)
    from services import job_matching, job_understanding
    label = f"reader {job_understanding.RULES_VERSION}, matching {job_matching.MATCHING_RULES_VERSION}"

    results = {}
    for size in [int(s) for s in args.sizes.split(",")]:
        count = args.runs if size < 10000 else 1
        runs = [one_run(size, pay_cases, experience_cases) for _ in range(count)]
        merged = {}
        for key in runs[0]:
            values = [run[key] for run in runs]
            merged[key] = round(statistics.median(values), 2) if isinstance(values[0], (int, float)) else values[0]
        merged["runs"] = count
        results[str(size)] = merged
        print(label, size, {k: merged[k] for k in ("save_new_ms", "compact_ms", "salary_saved_ms", "experience_text_ms",
                                                   "experience_match_ms")}, flush=True)
        out_path.write_text(json.dumps({"backend": label, "python": sys.version.split()[0], "runs": args.runs,
                                        "results": results}, indent=1) + "\n")


if __name__ == "__main__":
    main_cli()
